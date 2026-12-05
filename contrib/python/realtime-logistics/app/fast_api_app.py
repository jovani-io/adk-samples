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

"""FastAPI app: wires sources -> router -> agent worker, and serves the UI.

Delivery layer:
* WebSocket `/ws`        map snapshots + action updates out, commands in
* SSE       `/sse/agent` agent reasoning stream (one-way, plain HTTP)
* Webhook   `/webhooks/traffic` inbound closures from a "traffic provider"

Run:  uv run python -m app.fast_api_app   then open http://localhost:8080
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from .actions import ActionStore
from .bus import (
    AGENT_ACTIONS,
    AGENT_TRIGGERS,
    AGENT_UPDATES,
    WORLD_UPDATES,
    make_bus,
)
from .router import EventRouter, broadcast_world
from .runtime import Runtime, set_runtime
from .sources import (
    FakeWeatherAPI,
    FleetSimulator,
    WeatherPoller,
    publish_inventory_cdc,
    publish_traffic_webhook,
)
from .worker import AgentWorker
from .world import build_demo_world

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"


class System:
    """Everything that runs in-process for the local demo."""

    def __init__(self) -> None:
        self.tasks: list[asyncio.Task] = []
        self.build()

    def build(self) -> None:
        bus = getattr(self, "bus", None) or make_bus()
        world = build_demo_world()
        self.rt = Runtime(world=world, bus=bus, actions=ActionStore(world, bus))
        set_runtime(self.rt)
        self.weather = FakeWeatherAPI()
        self.sim = FleetSimulator(
            world, bus, tick_s=float(os.getenv("SIM_TICK_S", "0.5"))
        )
        self.poller = WeatherPoller(
            self.weather,
            bus,
            interval_s=float(os.getenv("WEATHER_POLL_S", "3")),
        )
        self.router = EventRouter(self.rt)
        self.worker = AgentWorker(self.rt)
        self.bus = bus

    async def start(self) -> None:
        for coro in (
            self.sim.run(),
            self.poller.run(),
            self.router.run(),
            self.worker.run(),
            broadcast_world(self.rt),
        ):
            self.tasks.append(asyncio.create_task(coro))

    async def stop(self) -> None:
        for t in self.tasks:
            t.cancel()
        for t in self.tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await t
        self.tasks.clear()

    async def reset(self) -> None:
        await self.stop()
        self.build()
        await self.start()


system = System()


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    await system.start()
    log.info("agent mode: %s", system.worker.mode)
    yield
    await system.stop()


app = FastAPI(title="Real-time Logistics Agent", lifespan=lifespan)


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
async def state():
    rt = system.rt
    return {
        "world": rt.world.snapshot(),
        "mode": system.worker.mode,
        "actions": [asdict(a) for a in rt.actions.actions.values()],
    }


# ---- ingestion endpoints ----------------------------------------------------


class TrafficEvent(BaseModel):
    a: str
    b: str
    closed: bool
    reason: str = ""


@app.post("/webhooks/traffic")
async def traffic_webhook(ev: TrafficEvent):
    await publish_traffic_webhook(system.bus, ev.a, ev.b, ev.closed, ev.reason)
    return {"ok": True}


SCENARIOS = {
    "storm": "Snowstorm on I-80 over Donner Pass (picked up by the weather poller)",
    "closure": "CA-99 closed Modesto-Merced after a crash (traffic webhook)",
    "stockout": "Depot B (Sacramento) PUMP-200 drops to 0 (inventory CDC)",
    "clear": "Weather clears and roads reopen",
    "reset": "Restart the whole simulation",
}


@app.get("/api/scenarios")
async def scenarios():
    return SCENARIOS


@app.post("/api/inject/{name}")
async def inject(name: str):
    if name == "storm":
        system.weather.set(
            "Auburn", "Truckee", "blizzard, chain control", 0.1, closed=True
        )
        system.weather.set("Truckee", "Reno", "heavy snow", 0.35)
    elif name == "closure":
        await publish_traffic_webhook(
            system.bus, "Modesto", "Merced", True, "multi-vehicle crash"
        )
    elif name == "stockout":
        await publish_inventory_cdc(system.bus, "DEPOT-B", "PUMP-200", 0)
    elif name == "clear":
        system.weather.clear()
        await publish_traffic_webhook(
            system.bus, "Modesto", "Merced", False, "cleared"
        )
    elif name == "reset":
        await system.reset()
    else:
        raise HTTPException(404, f"unknown scenario {name}")
    return {"ok": True, "scenario": SCENARIOS[name]}


# ---- human-in-the-loop --------------------------------------------------------


@app.post("/api/actions/{action_id}/{verb}")
async def act(action_id: str, verb: str):
    store = system.rt.actions
    if action_id not in store.actions or verb not in ("approve", "reject"):
        raise HTTPException(404)
    a = await (
        store.approve(action_id)
        if verb == "approve"
        else store.reject(action_id)
    )
    return asdict(a)


class Chat(BaseModel):
    text: str


@app.post("/api/chat")
async def chat(msg: Chat):
    await system.bus.publish(
        AGENT_TRIGGERS, "user.question", {"text": msg.text}
    )
    return {"ok": True}


# ---- delivery: SSE + WebSocket ------------------------------------------------


@app.get("/sse/agent")
async def sse_agent():
    async def stream():
        yield "retry: 2000\n\n"
        async for m in system.bus.subscribe(AGENT_UPDATES):
            yield f"event: {m.type}\ndata: {m.to_json()}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    rt = system.rt

    async def pump():
        async for m in system.bus.subscribe(WORLD_UPDATES, AGENT_ACTIONS):
            await socket.send_text(m.to_json())

    sender = asyncio.create_task(pump())
    try:
        await socket.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "data": {
                        "mode": system.worker.mode,
                        "actions": [
                            asdict(a) for a in rt.actions.actions.values()
                        ],
                    },
                }
            )
        )
        while True:  # commands from the dashboard
            cmd = json.loads(await socket.receive_text())
            if cmd.get("type") in ("approve", "reject"):
                await act(cmd["id"], cmd["type"])
            elif cmd.get("type") == "chat":
                await chat(Chat(text=cmd["text"]))
            elif cmd.get("type") == "inject":
                await inject(cmd["name"])
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8080")),
    )


if __name__ == "__main__":
    main()
