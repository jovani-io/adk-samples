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

"""Human-in-the-loop action store and executor.

The agent only *proposes* actions. A dispatcher approves them in the UI and
the executor applies them. Proposals are keyed for idempotency, and each
one is re-validated against the live world before it runs.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import asdict, dataclass, field
from itertools import pairwise
from typing import Any

from .bus import AGENT_ACTIONS
from .world import Shipment, Truck, World, edge_key


@dataclass
class Action:
    id: str
    kind: str  # reroute | dispatch | notify
    target: str
    params: dict[str, Any]
    reason: str
    idempotency_key: str
    trigger_id: str | None
    status: str = (
        "proposed"  # proposed | executed | rejected | failed | superseded
    )
    result: str = ""
    created: float = field(default_factory=time.time)


class ActionStore:
    def __init__(self, world: World, bus) -> None:
        self.world = world
        self.bus = bus
        self.actions: dict[str, Action] = {}
        self._by_key: dict[str, str] = {}
        self._seq = itertools.count(1)

    def pending(self) -> list[Action]:
        return [a for a in self.actions.values() if a.status == "proposed"]

    async def propose(
        self,
        kind: str,
        target: str,
        params: dict[str, Any],
        reason: str,
        trigger_id: str | None,
    ) -> Action:
        key = f"{kind}:{target}:{sorted(params.items())}"
        if key in self._by_key:
            existing = self.actions[self._by_key[key]]
            if existing.status in ("proposed", "executed"):
                return existing  # duplicate proposal -> no-op
        # A newer proposal of the same kind for the same target supersedes.
        for a in self.pending():
            if a.kind == kind and a.target == target:
                a.status = "superseded"
                await self._emit("action.updated", a)
        action = Action(
            id=f"ACT-{next(self._seq):03d}",
            kind=kind,
            target=target,
            params=params,
            reason=reason,
            idempotency_key=key,
            trigger_id=trigger_id,
        )
        self.actions[action.id] = action
        self._by_key[key] = action.id
        await self._emit("action.proposed", action)
        return action

    async def reject(self, action_id: str) -> Action:
        a = self.actions[action_id]
        if a.status == "proposed":
            a.status = "rejected"
            await self._emit("action.updated", a)
        return a

    async def approve(self, action_id: str) -> Action:
        a = self.actions[action_id]
        if a.status != "proposed":
            return a  # idempotent: approving twice does nothing
        try:
            a.result = self._execute(a)
            a.status = "executed"
        except ValueError as e:
            a.status, a.result = "failed", str(e)
        await self._emit("action.updated", a)
        return a

    # ---- executors -------------------------------------------------------

    def _execute(self, a: Action) -> str:
        w = self.world
        if a.kind == "reroute":
            t = w.trucks[a.target]
            path: list[str] = a.params["path"]
            # Re-validate against the live world: the event was the trigger,
            # the world is the truth.
            if t.segment is None:
                raise ValueError(f"{t.id} has already arrived")
            a_, b_ = t.segment
            pairs = list(pairwise(path))
            if (a_, b_) in pairs:  # truck may have advanced along the plan
                path = path[pairs.index((a_, b_)) :]
                progress = t.progress_km
            elif t.progress_km == 0 and a_ in path[:-1]:  # waiting at a node
                path = path[path.index(a_) :]
                progress = 0.0
            elif path[:2] == [b_, a_]:  # U-turn on the current segment
                progress = w.edges[edge_key(a_, b_)].km - t.progress_km
            else:
                raise ValueError(f"{t.id} has moved on since this was proposed")
            for x, y in pairwise(path[1:]):
                if w.edges[edge_key(x, y)].closed:
                    raise ValueError(f"route now blocked at {x}-{y}")
            t.path, t.progress_km, t.status = path, progress, "moving"
            return f"{t.id} now routed via {' -> '.join(path)}"
        if a.kind == "dispatch":
            s = w.shipments[a.target]
            depot = w.depots[a.params["depot_id"]]
            if depot.stock.get(s.sku, 0) < s.qty:
                raise ValueError(f"{depot.id} no longer has {s.qty}x {s.sku}")
            route = w.shortest_path(depot.city, s.destination)
            if route is None:
                raise ValueError(f"no open route from {depot.city}")
            depot.stock[s.sku] -= s.qty
            if s.truck_id and s.id in w.trucks[s.truck_id].shipments:
                w.trucks[s.truck_id].shipments.remove(s.id)
            new_id = f"TRK-{len(w.trucks) + 1:02d}"
            w.trucks[new_id] = Truck(new_id, route[0], shipments=[s.id])
            s.truck_id, s.status = new_id, "in_transit"
            return (
                f"{new_id} dispatched from {depot.city} with {s.qty}x {s.sku}"
            )
        if a.kind == "notify":
            s: Shipment = w.shipments[a.target]
            return f"SMS to {s.customer} ({s.phone}) sent (simulated)"
        raise ValueError(f"unknown action kind {a.kind}")

    async def _emit(self, type: str, a: Action) -> None:
        await self.bus.publish(AGENT_ACTIONS, type, asdict(a))
