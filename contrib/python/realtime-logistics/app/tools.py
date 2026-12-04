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

"""Agent tools. Read tools query the *live* world; propose tools never act
directly, they queue an action for human approval."""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any

from .runtime import get_runtime
from .world import edge_key


def _fmt(x: float) -> float | None:
    return None if math.isinf(x) else round(x)


def _shipment_view(sid: str) -> dict:
    w = get_runtime().world
    s = w.shipments[sid]
    t = w.trucks.get(s.truck_id) if s.truck_id else None
    eta = w.truck_eta_min(t) if t else math.inf
    return {
        "shipment_id": s.id,
        "customer": s.customer,
        "sku": s.sku,
        "qty": s.qty,
        "destination": s.destination,
        "truck_id": s.truck_id,
        "truck_status": t.status if t else None,
        "current_route": t.path if t else None,
        "roads_ahead": sorted(
            {w.edges[edge_key(a, b)].road for a, b in pairwise(t.path)}
        )
        if t
        else [],
        "eta_min": _fmt(eta),
        "sla_deadline_min": round(s.sla_deadline_min),
        "minutes_late": None
        if math.isinf(eta)
        else round(max(eta - s.sla_deadline_min, 0)),
        "stuck_behind_closure": math.isinf(eta),
        "status": s.status,
        "penalty_usd_if_late": s.penalty_usd,
    }


def get_situation() -> dict:
    """Returns the current sim clock, at-risk shipments and abnormal road conditions.

    Call this first on every trigger: trigger payloads can be stale, this is live.
    """
    w = get_runtime().world
    return {
        "clock_min": round(w.clock_min),
        "at_risk_shipments": [
            _shipment_view(s.id)
            for s in w.shipments.values()
            if s.status == "at_risk"
        ],
        "road_conditions": [
            {
                "road": e.road,
                "segment": f"{e.a}-{e.b}",
                "condition": e.condition,
                "closed": e.closed,
                "speed_factor": e.speed_factor,
            }
            for e in w.edges.values()
            if e.closed or e.speed_factor < 1.0
        ],
        "pending_proposals": [
            {"id": a.id, "kind": a.kind, "target": a.target, "params": a.params}
            for a in get_runtime().actions.pending()
        ],
    }


def get_shipment(shipment_id: str) -> dict:
    """Returns live details for one shipment (route, ETA vs SLA, penalty)."""
    return _shipment_view(shipment_id)


def find_reroute_options(truck_id: str) -> dict:
    """Computes alternative routes for a truck from its current position.

    Returns options with ETA and whether every shipment on board would meet its
    SLA. If the truck is on a closed segment, options start with a U-turn.

    Args:
        truck_id: e.g. "TRK-01".
    """
    w = get_runtime().world
    t = w.trucks[truck_id]
    if not t.segment:
        return {"truck_id": truck_id, "error": "truck has already arrived"}
    a, b = t.segment
    seg = w.edges[edge_key(a, b)]
    dest = t.path[-1]
    speed = 90 * max(seg.speed_factor, 0.05)
    # Candidate starts: continue to `b`, or turn around to `a` (forced if closed).
    starts = [(a, [b, a], t.progress_km / speed * 60, True)]
    if not seg.closed:
        starts.insert(
            0, (b, [a, b], (seg.km - t.progress_km) / speed * 60, False)
        )
    deadlines = [w.shipments[s].sla_deadline_min for s in t.shipments]

    options: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    current_roads = {
        w.edges[edge_key(x, y)].road for x, y in pairwise(t.path[1:])
    }
    for start, prefix, lead, u_turn in starts:
        avoid_sets: list[set[str]] = [
            set(),
            *({r} for r in sorted(current_roads)),
        ]
        for avoid in avoid_sets:
            route = w.shortest_path(start, dest, avoid_roads=avoid)
            if not route:
                continue
            nodes, minutes = route
            path = prefix + nodes[1:]
            if tuple(path) in seen or path == t.path:
                continue
            seen.add(tuple(path))
            eta = w.clock_min + lead + minutes
            options.append(
                {
                    "path": path,
                    "via_roads": sorted(
                        {
                            w.edges[edge_key(x, y)].road
                            for x, y in pairwise(path[1:])
                        }
                    ),
                    "eta_min": round(eta),
                    "meets_all_slas": all(eta <= d for d in deadlines),
                    "u_turn": u_turn,
                }
            )
    options.sort(key=lambda o: o["eta_min"])
    return {
        "truck_id": truck_id,
        "current_eta_min": _fmt(w.truck_eta_min(t)),
        "sla_deadlines_min": [round(d) for d in deadlines],
        "options": options[:3],
    }


def check_depot_stock(sku: str, qty: int, destination: str) -> dict:
    """Lists depots holding `qty` of `sku`, with ETA if a fresh truck left now.

    Args:
        sku: product code, e.g. "PUMP-200".
        qty: units needed.
        destination: city name of the customer.
    """
    w = get_runtime().world
    out = []
    for d in w.depots.values():
        route = w.shortest_path(d.city, destination)
        out.append(
            {
                "depot_id": d.id,
                "city": d.city,
                "in_stock": d.stock.get(sku, 0),
                "has_enough": d.stock.get(sku, 0) >= qty,
                "eta_min_if_dispatched_now": round(w.clock_min + route[1])
                if route
                else None,
            }
        )
    return {"sku": sku, "qty": qty, "destination": destination, "depots": out}


async def propose_reroute(truck_id: str, path: list[str], reason: str) -> dict:
    """Queues a reroute for dispatcher approval. Use a path from find_reroute_options.

    Args:
        truck_id: truck to reroute.
        path: full node list exactly as returned in an option's "path".
        reason: one sentence the dispatcher will read.
    """
    rt = get_runtime()
    a = await rt.actions.propose(
        "reroute", truck_id, {"path": path}, reason, rt.current_trigger_id
    )
    return {"action_id": a.id, "status": a.status}


async def propose_dispatch(
    shipment_id: str, depot_id: str, reason: str
) -> dict:
    """Queues dispatching a replacement from a depot (fresh truck) for approval.

    Args:
        shipment_id: shipment to fulfil from the depot instead.
        depot_id: depot from check_depot_stock with has_enough=true.
        reason: one sentence the dispatcher will read.
    """
    rt = get_runtime()
    a = await rt.actions.propose(
        "dispatch",
        shipment_id,
        {"depot_id": depot_id},
        reason,
        rt.current_trigger_id,
    )
    return {"action_id": a.id, "status": a.status}


async def propose_customer_message(shipment_id: str, message: str) -> dict:
    """Queues an SMS to the shipment's customer for approval. Keep it under 300 chars,
    honest about the delay, with the new ETA as a clock-free estimate (e.g. "about 40 min late").

    Args:
        shipment_id: shipment whose customer to notify.
        message: SMS body.
    """
    rt = get_runtime()
    a = await rt.actions.propose(
        "notify",
        shipment_id,
        {"message": message},
        "customer update",
        rt.current_trigger_id,
    )
    return {"action_id": a.id, "status": a.status}


READ_TOOLS = [
    get_situation,
    get_shipment,
    find_reroute_options,
    check_depot_stock,
]
PROPOSE_TOOLS = [propose_reroute, propose_dispatch, propose_customer_message]
