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

"""Offline tests for the event pipeline (no LLM or cloud needed)."""

import asyncio
from itertools import pairwise

import pytest

from app.actions import ActionStore
from app.bus import (
    AGENT_ACTIONS,
    AGENT_TRIGGERS,
    RAW_EVENTS,
    InMemoryBus,
    Message,
)
from app.router import EventRouter
from app.runtime import Runtime, set_runtime
from app.sources import FakeWeatherAPI, FleetSimulator, WeatherPoller
from app.worker import AgentWorker
from app.world import build_demo_world, edge_key


def make_rt() -> Runtime:
    bus = InMemoryBus()
    world = build_demo_world()
    rt = Runtime(world=world, bus=bus, actions=ActionStore(world, bus))
    set_runtime(rt)
    return rt


class Collector:
    """Subscribes to topics in the background and records messages."""

    def __init__(self, bus, *topics):
        self.items: list[Message] = []
        self._task = asyncio.create_task(self._run(bus, topics))

    async def _run(self, bus, topics):
        async for m in bus.subscribe(*topics):
            self.items.append(m)

    def stop(self):
        self._task.cancel()


def storm(rt: Runtime):
    return [
        Message(
            RAW_EVENTS,
            "weather.changed",
            {
                "a": "Auburn",
                "b": "Truckee",
                "condition": "blizzard",
                "speed_factor": 0.1,
                "closed": True,
            },
        ),
        Message(
            RAW_EVENTS,
            "weather.changed",
            {
                "a": "Truckee",
                "b": "Reno",
                "condition": "heavy snow",
                "speed_factor": 0.35,
                "closed": False,
            },
        ),
    ]


def test_closure_reroutes_shortest_path_via_us50():
    w = build_demo_world()
    before, _ = w.shortest_path("Oakland", "Reno")
    assert "Truckee" in before
    w.edges[edge_key("Auburn", "Truckee")].closed = True
    after, _ = w.shortest_path("Oakland", "Reno")
    assert "Placerville" in after and "Truckee" not in after


@pytest.mark.asyncio
async def test_weather_poller_publishes_only_changes():
    bus, api = InMemoryBus(), FakeWeatherAPI()
    poller = WeatherPoller(api, bus)
    col = Collector(bus, RAW_EVENTS)
    await asyncio.sleep(0)
    assert await poller.poll_once() == 0
    api.set("Auburn", "Truckee", "snow", 0.5)
    assert await poller.poll_once() == 1
    assert await poller.poll_once() == 0  # unchanged -> nothing published
    api.clear()
    assert await poller.poll_once() == 1  # clearing is a change too
    await asyncio.sleep(0)
    assert [m.data["condition"] for m in col.items] == ["snow", "clear"]
    col.stop()


@pytest.mark.asyncio
async def test_router_turns_many_raw_events_into_one_trigger():
    rt = make_rt()
    router = EventRouter(rt, window_s=0.05)
    sim = FleetSimulator(rt.world, rt.bus)
    triggers = Collector(rt.bus, AGENT_TRIGGERS)
    await asyncio.sleep(0)

    for _ in range(30):  # normal driving: lots of pings, no triggers
        sim.step()
        for t in rt.world.trucks.values():
            await router.handle(
                Message(RAW_EVENTS, "gps.ping", {"truck_id": t.id})
            )
    for m in storm(rt):
        await router.handle(m)
    for _ in range(5):
        for t in rt.world.trucks.values():
            await router.handle(
                Message(RAW_EVENTS, "gps.ping", {"truck_id": t.id})
            )
    await asyncio.sleep(0.15)

    assert rt.stats.raw_events > 300
    assert len(triggers.items) == 1
    trig = triggers.items[0]
    assert trig.type == "sla.breach_risk"
    affected = {s["truck_id"] for s in trig.data["shipments"]}
    assert {"TRK-01", "TRK-02", "TRK-06"} <= affected
    triggers.stop()


@pytest.mark.asyncio
async def test_rules_agent_proposes_and_approval_executes():
    rt = make_rt()
    router = EventRouter(rt, window_s=0.01)
    worker = AgentWorker(rt, mode="rules")
    triggers = Collector(rt.bus, AGENT_TRIGGERS)
    await asyncio.sleep(0)
    for m in storm(rt):
        await router.handle(m)
    await router.handle(Message(RAW_EVENTS, "gps.ping", {}))
    await asyncio.sleep(0.05)
    await worker.handle(triggers.items[0])

    pending = rt.actions.pending()
    reroutes = [a for a in pending if a.kind == "reroute"]
    assert reroutes, "expected at least one reroute proposal"
    # Nothing changes until a human approves.
    trk = rt.world.trucks[reroutes[0].target]
    old_path = list(trk.path)
    assert all(a.status == "proposed" for a in pending)

    done = await rt.actions.approve(reroutes[0].id)
    assert done.status == "executed", done.result
    assert trk.path != old_path
    assert not any(
        rt.world.edges[edge_key(x, y)].closed for x, y in pairwise(trk.path[1:])
    )
    # Idempotent: approving again is a no-op.
    path_after = list(trk.path)
    again = await rt.actions.approve(reroutes[0].id)
    assert again.status == "executed" and trk.path == path_after
    triggers.stop()


@pytest.mark.asyncio
async def test_duplicate_proposals_are_deduplicated_and_stale_ones_fail():
    rt = make_rt()
    a1 = await rt.actions.propose(
        "dispatch", "SHP-1002", {"depot_id": "DEPOT-B"}, "r", None
    )
    a2 = await rt.actions.propose(
        "dispatch", "SHP-1002", {"depot_id": "DEPOT-B"}, "r", None
    )
    assert a1.id == a2.id
    rt.world.depots["DEPOT-B"].stock["VALVE-7"] = (
        0  # stock vanished after proposal
    )
    result = await rt.actions.approve(a1.id)
    assert result.status == "failed" and "no longer has" in result.result


@pytest.mark.asyncio
async def test_stockout_invalidates_pending_dispatch():
    rt = make_rt()
    router = EventRouter(rt)
    triggers = Collector(rt.bus, AGENT_TRIGGERS)
    await asyncio.sleep(0)
    await rt.actions.propose(
        "dispatch", "SHP-1001", {"depot_id": "DEPOT-B"}, "r", None
    )
    await router.handle(
        Message(
            RAW_EVENTS,
            "inventory.changed",
            {"depot_id": "DEPOT-B", "sku": "PUMP-200", "qty": 0},
        )
    )
    await asyncio.sleep(0)
    assert [m.type for m in triggers.items] == ["plan.invalidated"]
    triggers.stop()


def test_adk_agent_is_wired():
    from app.agent import root_agent

    names = {t.__name__ for t in root_agent.tools}
    assert {
        "get_situation",
        "find_reroute_options",
        "propose_reroute",
        "propose_dispatch",
        "propose_customer_message",
    } <= names


@pytest.mark.asyncio
async def test_action_events_are_published_for_the_ui():
    rt = make_rt()
    col = Collector(rt.bus, AGENT_ACTIONS)
    await asyncio.sleep(0)
    a = await rt.actions.propose(
        "notify", "SHP-1001", {"message": "hi"}, "r", None
    )
    await rt.actions.approve(a.id)
    await asyncio.sleep(0)
    assert [m.type for m in col.items] == ["action.proposed", "action.updated"]
    assert col.items[-1].data["status"] == "executed"
    col.stop()
