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

"""Event filter / router: the layer that keeps the LLM bill sane.

Consumes every raw event, applies it to the world snapshot, and publishes
to `agent.triggers` only when something needs judgement:

* an SLA *transition* (on-time -> at-risk), not every late GPS ping
* aggregated over a short window, so one storm = one agent run
* a pending proposal invalidated by new data (e.g. a depot stock-out)
"""

from __future__ import annotations

import asyncio
import logging
import math

from .bus import AGENT_TRIGGERS, RAW_EVENTS, WORLD_UPDATES, Message
from .runtime import Runtime, stats_payload
from .world import edge_key

log = logging.getLogger(__name__)


class EventRouter:
    def __init__(self, rt: Runtime, window_s: float = 1.5) -> None:
        self.rt = rt
        self.window_s = window_s
        self._at_risk: dict[str, dict] = {}  # shipment_id -> breach details
        self._context: list[
            dict
        ] = []  # recent non-trigger events for the agent
        self._flush_handle: asyncio.TimerHandle | None = None

    # ---- apply raw events to the world ---------------------------------

    async def handle(self, msg: Message) -> None:
        rt, w, d = self.rt, self.rt.world, msg.data
        rt.stats.raw_events += 1

        if msg.type == "weather.changed":
            e = w.edges[edge_key(d["a"], d["b"])]
            e.condition, e.speed_factor, e.closed = (
                d["condition"],
                d["speed_factor"],
                d["closed"],
            )
            self._note(
                f"Weather on {e.road} {e.a}-{e.b}: {e.condition}"
                f"{' (CLOSED)' if e.closed else ''}"
            )
        elif msg.type == "road.status":
            e = w.edges[edge_key(d["a"], d["b"])]
            e.closed = d["closed"]
            e.condition = d.get("reason") or ("closed" if e.closed else "clear")
            self._note(
                f"Traffic webhook: {e.road} {e.a}-{e.b} "
                f"{'CLOSED' if e.closed else 'reopened'} {d.get('reason', '')}"
            )
        elif msg.type == "inventory.changed":
            w.depots[d["depot_id"]].stock[d["sku"]] = d["qty"]
            self._note(
                f"Inventory CDC: {d['depot_id']} {d['sku']} -> {d['qty']}"
            )
            stale = [
                a
                for a in rt.actions.pending()
                if a.kind == "dispatch"
                and a.params.get("depot_id") == d["depot_id"]
            ]
            if stale:
                await self._trigger(
                    "plan.invalidated",
                    {
                        "reason": f"{d['depot_id']} stock changed; pending dispatch "
                        f"proposals {[a.id for a in stale]} may be infeasible",
                    },
                )
                return
        elif msg.type != "gps.ping":
            return

        self._check_slas()

    def _note(self, text: str) -> None:
        entry = {"clock_min": self.rt.world.clock_min, "event": text}
        self._context = [*self._context, entry][-10:]

    def _check_slas(self) -> None:
        w = self.rt.world
        new_breaches = False
        for s in w.shipments.values():
            if s.status in ("delivered",) or not s.truck_id:
                continue
            eta = w.truck_eta_min(w.trucks[s.truck_id])
            late = eta > s.sla_deadline_min
            if late and s.status != "at_risk":
                s.status = "at_risk"
                self._at_risk[s.id] = {
                    "shipment_id": s.id,
                    "truck_id": s.truck_id,
                    "customer": s.customer,
                    "eta_min": None if math.isinf(eta) else round(eta),
                    "sla_deadline_min": round(s.sla_deadline_min),
                    "penalty_usd": s.penalty_usd,
                }
                new_breaches = True
            elif not late and s.status == "at_risk":
                s.status = "in_transit"  # recovered (e.g. after a reroute)
                self._at_risk.pop(s.id, None)
        if new_breaches:
            self._schedule_flush()

    def _schedule_flush(self) -> None:
        if self._flush_handle is None:  # debounce: collect for window_s
            loop = asyncio.get_running_loop()
            self._flush_handle = loop.call_later(
                self.window_s, lambda: asyncio.ensure_future(self._flush())
            )

    async def _flush(self) -> None:
        self._flush_handle = None
        batch = [
            b
            for b in self._at_risk.values()
            if self.rt.world.shipments[b["shipment_id"]].status == "at_risk"
        ]
        self._at_risk.clear()
        if batch:
            await self._trigger("sla.breach_risk", {"shipments": batch})

    async def _trigger(self, type: str, data: dict) -> None:
        self.rt.stats.triggers += 1
        data = {
            **data,
            "recent_events": list(self._context),
            "clock_min": round(self.rt.world.clock_min),
        }
        await self.rt.bus.publish(AGENT_TRIGGERS, type, data)

    async def run(self) -> None:
        async for msg in self.rt.bus.subscribe(RAW_EVENTS):
            try:
                await self.handle(msg)
            except Exception:  # never let one bad event kill the pipeline
                log.exception("router failed on %s", msg.type)


async def broadcast_world(rt: Runtime, interval_s: float = 0.5) -> None:
    """Periodic snapshot for the map (UI layer, not the agent)."""
    while True:
        await rt.bus.publish(
            WORLD_UPDATES,
            "world.snapshot",
            {**rt.world.snapshot(), "stats": stats_payload(rt)},
        )
        await asyncio.sleep(interval_s)
