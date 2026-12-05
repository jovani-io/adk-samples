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

"""Ingestion edge: one source per real-time pattern.

* Truck GPS            -> streaming push (stand-in for MQTT / IoT)
* Weather API          -> polling with diffing (source can't push)
* Traffic closures     -> webhook (POST /webhooks/traffic in server.py)
* Depot inventory      -> CDC-style change events (stand-in for Debezium)

Every source only *publishes* to `raw.events`; none of them touch the agent.
"""

from __future__ import annotations

import asyncio
import copy
import logging

from .bus import RAW_EVENTS
from .world import World, edge_key

log = logging.getLogger(__name__)


class FleetSimulator:
    """Moves trucks along their paths and emits a GPS ping per truck per tick."""

    def __init__(
        self,
        world: World,
        bus,
        tick_s: float = 0.5,
        sim_min_per_tick: float = 1.0,
    ):
        self.world, self.bus = world, bus
        self.tick_s, self.sim_min_per_tick = tick_s, sim_min_per_tick

    def step(self) -> None:
        w = self.world
        w.clock_min += self.sim_min_per_tick
        for t in w.trucks.values():
            if t.status == "arrived" or not t.segment:
                continue
            e = w.edges[edge_key(*t.segment)]
            if e.closed:
                t.status = "stopped"
                continue
            t.status = "moving"
            kmh = 90.0 * e.speed_factor
            t.progress_km += kmh * self.sim_min_per_tick / 60
            while (
                t.segment and t.progress_km >= w.edges[edge_key(*t.segment)].km
            ):
                t.progress_km -= w.edges[edge_key(*t.segment)].km
                t.path.pop(0)
                nxt = t.segment
                if nxt and w.edges[edge_key(*nxt)].closed:
                    t.progress_km, t.status = 0.0, "stopped"
                    break
            if not t.segment:
                t.status, t.progress_km = "arrived", 0.0
                for sid in t.shipments:
                    s = w.shipments[sid]
                    s.status = "delivered"
                    s.delivered_min = w.clock_min  # type: ignore[attr-defined]

    async def run(self) -> None:
        while True:
            self.step()
            for t in self.world.trucks.values():
                if t.status == "arrived" and getattr(t, "_arrival_sent", False):
                    continue
                await self.bus.publish(
                    RAW_EVENTS,
                    "gps.ping",
                    {
                        "truck_id": t.id,
                        "pos": self.world.truck_position(t),
                        "status": t.status,
                        "clock_min": self.world.clock_min,
                    },
                )
                if t.status == "arrived":
                    t._arrival_sent = True  # type: ignore[attr-defined]
            await asyncio.sleep(self.tick_s)


class FakeWeatherAPI:
    """Pretend third-party weather API. It has no push, so we must poll it."""

    def __init__(self) -> None:
        self.conditions: dict[
            str, dict
        ] = {}  # "A|B" -> {condition, speed_factor, closed}

    def set(
        self,
        a: str,
        b: str,
        condition: str,
        speed_factor: float,
        closed: bool = False,
    ):
        self.conditions["|".join(edge_key(a, b))] = {
            "condition": condition,
            "speed_factor": speed_factor,
            "closed": closed,
        }

    def clear(self) -> None:
        self.conditions.clear()

    async def fetch(self) -> dict[str, dict]:
        await asyncio.sleep(0)  # network call in real life
        return copy.deepcopy(self.conditions)


class WeatherPoller:
    """Polls on an interval and publishes only what changed (diff-on-poll)."""

    def __init__(self, api: FakeWeatherAPI, bus, interval_s: float = 3.0):
        self.api, self.bus, self.interval_s = api, bus, interval_s
        self._last: dict[str, dict] = {}

    async def poll_once(self) -> int:
        current = await self.api.fetch()
        changed = 0
        for key in set(current) | set(self._last):
            new = current.get(
                key,
                {"condition": "clear", "speed_factor": 1.0, "closed": False},
            )
            if self._last.get(key) != new:
                a, b = key.split("|")
                await self.bus.publish(
                    RAW_EVENTS, "weather.changed", {"a": a, "b": b, **new}
                )
                changed += 1
        self._last = current
        return changed

    async def run(self) -> None:
        while True:
            await self.poll_once()
            await asyncio.sleep(self.interval_s)


async def publish_traffic_webhook(
    bus, a: str, b: str, closed: bool, reason: str = ""
) -> None:
    """What the /webhooks/traffic endpoint does with an inbound POST."""
    await bus.publish(
        RAW_EVENTS,
        "road.status",
        {"a": a, "b": b, "closed": closed, "reason": reason},
    )


async def publish_inventory_cdc(bus, depot_id: str, sku: str, qty: int) -> None:
    """A row-change event, as a CDC connector would emit it."""
    await bus.publish(
        RAW_EVENTS,
        "inventory.changed",
        {"op": "update", "depot_id": depot_id, "sku": sku, "qty": qty},
    )
