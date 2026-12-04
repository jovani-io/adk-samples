# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Event bus abstraction (the pub/sub backbone).

`InMemoryBus` runs everything in one process so the demo has zero infra.
`PubSubBus` shows the same interface on Google Cloud Pub/Sub; swap it in
with `BUS=pubsub` to split producers and agent workers into separate
services.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass, field
from typing import Any

log = logging.getLogger(__name__)

# Topic names used across the system.
RAW_EVENTS = "raw.events"  # gps pings, weather changes, traffic webhooks, CDC
AGENT_TRIGGERS = "agent.triggers"  # filtered + aggregated, worth an LLM call
AGENT_UPDATES = "agent.updates"  # agent reasoning / tool calls, for the UI
AGENT_ACTIONS = "agent.actions"  # proposed / approved / executed actions
WORLD_UPDATES = "world.updates"  # periodic snapshots for the map


@dataclass
class Message:
    topic: str
    type: str
    data: dict[str, Any]
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    ts: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=str)


class InMemoryBus:
    """Fan-out pub/sub on asyncio queues. Each subscriber gets every message."""

    def __init__(self, max_queue: int = 1000) -> None:
        self._subs: dict[str, list[asyncio.Queue[Message]]] = defaultdict(list)
        self._max_queue = max_queue

    async def publish(
        self, topic: str, type: str, data: dict[str, Any]
    ) -> Message:
        msg = Message(topic=topic, type=type, data=data)
        for q in list(self._subs[topic]):
            if q.full():  # backpressure: drop oldest for slow consumers
                q.get_nowait()
            q.put_nowait(msg)
        return msg

    async def subscribe(self, *topics: str) -> AsyncIterator[Message]:
        q: asyncio.Queue[Message] = asyncio.Queue(self._max_queue)
        for t in topics:
            self._subs[t].append(q)
        try:
            while True:
                yield await q.get()
        finally:
            for t in topics:
                self._subs[t].remove(q)


class PubSubBus:
    """Google Cloud Pub/Sub adapter with the same interface.

    Expects topics named `<prefix>-<topic with dots replaced>` and, per
    consumer, a subscription `<topic id>-<consumer>`. Not used by the local
    demo or tests; provided as the production swap point.
    """

    def __init__(
        self, project: str, prefix: str = "logistics", consumer: str = "app"
    ):
        from google.cloud import pubsub_v1  # optional dependency

        self._pub = pubsub_v1.PublisherClient()
        self._sub = pubsub_v1.SubscriberClient()
        self._project, self._prefix, self._consumer = project, prefix, consumer

    def _topic_id(self, topic: str) -> str:
        return f"{self._prefix}-{topic.replace('.', '-')}"

    async def publish(
        self, topic: str, type: str, data: dict[str, Any]
    ) -> Message:
        msg = Message(topic=topic, type=type, data=data)
        path = self._pub.topic_path(self._project, self._topic_id(topic))
        future = self._pub.publish(path, msg.to_json().encode(), type=type)
        await asyncio.wrap_future(future)  # type: ignore[arg-type]
        return msg

    async def subscribe(self, *topics: str) -> AsyncIterator[Message]:
        q: asyncio.Queue[Message] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _cb(m):
            q_msg = Message(**json.loads(m.data))
            loop.call_soon_threadsafe(q.put_nowait, q_msg)
            m.ack()

        futures = [
            self._sub.subscribe(
                self._sub.subscription_path(
                    self._project, f"{self._topic_id(t)}-{self._consumer}"
                ),
                callback=_cb,
            )
            for t in topics
        ]
        try:
            while True:
                yield await q.get()
        finally:
            for f in futures:
                f.cancel()


def make_bus():
    if os.getenv("BUS", "memory") == "pubsub":
        return PubSubBus(project=os.environ["GOOGLE_CLOUD_PROJECT"])
    return InMemoryBus()
