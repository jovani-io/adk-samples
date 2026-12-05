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

"""In-memory world model: road graph, depots, trucks and shipments.

This is the "world-state snapshot" from the architecture. Events tell the
agent *that* something changed; tools read the current truth from here.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from itertools import pairwise

# --- Road network (Northern California / Nevada) ---------------------------

NODES: dict[str, tuple[float, float]] = {
    "San Francisco": (37.7749, -122.4194),
    "Oakland": (37.8044, -122.2712),
    "San Jose": (37.3382, -121.8863),
    "Stockton": (37.9577, -121.2908),
    "Sacramento": (38.5816, -121.4944),
    "Modesto": (37.6391, -120.9969),
    "Merced": (37.3022, -120.4830),
    "Fresno": (36.7378, -119.7871),
    "Auburn": (38.8966, -121.0769),
    "Truckee": (39.3280, -120.1833),
    "Reno": (39.5296, -119.8138),
    "Placerville": (38.7296, -120.7985),
    "South Lake Tahoe": (38.9399, -119.9772),
    "Carson City": (39.1638, -119.7674),
}

# (a, b, road name)
EDGES: list[tuple[str, str, str]] = [
    ("San Francisco", "Oakland", "I-80"),
    ("San Francisco", "San Jose", "US-101"),
    ("Oakland", "San Jose", "I-880"),
    ("Oakland", "Sacramento", "I-80"),
    ("Oakland", "Stockton", "I-580"),
    ("Stockton", "Sacramento", "I-5"),
    ("Stockton", "Modesto", "CA-99"),
    ("Modesto", "Merced", "CA-99"),
    ("Merced", "Fresno", "CA-99"),
    ("San Jose", "Merced", "CA-152"),
    ("Sacramento", "Auburn", "I-80"),
    ("Auburn", "Truckee", "I-80"),
    ("Truckee", "Reno", "I-80"),
    ("Sacramento", "Placerville", "US-50"),
    ("Placerville", "South Lake Tahoe", "US-50"),
    ("South Lake Tahoe", "Carson City", "US-50"),
    ("Carson City", "Reno", "I-580"),
]

BASE_SPEED_KMH = 90.0


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371 * 2 * math.asin(math.sqrt(h))


def edge_key(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


@dataclass
class Edge:
    a: str
    b: str
    road: str
    km: float
    speed_factor: float = 1.0  # 1.0 = free flow, 0.3 = heavy snow
    closed: bool = False
    condition: str = "clear"


@dataclass
class Depot:
    id: str
    city: str
    stock: dict[str, int]


@dataclass
class Shipment:
    id: str
    customer: str
    phone: str
    sku: str
    qty: int
    destination: str
    sla_deadline_min: float  # sim minutes since start
    truck_id: str | None
    status: str = "in_transit"  # in_transit | at_risk | delivered | reassigned
    penalty_usd: int = 0


@dataclass
class Truck:
    id: str
    path: list[str]  # remaining nodes, path[0] is the node we last left
    progress_km: float = 0.0  # distance travelled on current segment
    shipments: list[str] = field(default_factory=list)
    status: str = "moving"  # moving | stopped | arrived

    @property
    def segment(self) -> tuple[str, str] | None:
        return (self.path[0], self.path[1]) if len(self.path) > 1 else None


class World:
    """Mutable world state shared by the simulator, router, tools and UI."""

    def __init__(self) -> None:
        self.clock_min: float = 0.0
        self.edges: dict[tuple[str, str], Edge] = {}
        for a, b, road in EDGES:
            self.edges[edge_key(a, b)] = Edge(
                a, b, road, haversine_km(NODES[a], NODES[b]) * 1.2
            )
        self.depots: dict[str, Depot] = {}
        self.trucks: dict[str, Truck] = {}
        self.shipments: dict[str, Shipment] = {}

    # ---- graph helpers ---------------------------------------------------

    def neighbors(self, node: str):
        for (a, b), e in self.edges.items():
            if node in (a, b):
                yield (b if node == a else a), e

    def edge_minutes(self, e: Edge) -> float:
        return e.km / (BASE_SPEED_KMH * max(e.speed_factor, 0.05)) * 60

    def shortest_path(
        self, src: str, dst: str, avoid_roads: set[str] | None = None
    ) -> tuple[list[str], float] | None:
        """Dijkstra on travel time; skips closed edges and avoided roads."""
        avoid_roads = avoid_roads or set()
        dist = {src: 0.0}
        prev: dict[str, str] = {}
        pq = [(0.0, src)]
        while pq:
            d, n = heapq.heappop(pq)
            if n == dst:
                path = [n]
                while n in prev:
                    n = prev[n]
                    path.append(n)
                return path[::-1], d
            if d > dist.get(n, math.inf):
                continue
            for m, e in self.neighbors(n):
                if e.closed or e.road in avoid_roads:
                    continue
                nd = d + self.edge_minutes(e)
                if nd < dist.get(m, math.inf):
                    dist[m], prev[m] = nd, n
                    heapq.heappush(pq, (nd, m))
        return None

    def path_minutes(self, path: list[str]) -> float:
        total = 0.0
        for a, b in pairwise(path):
            e = self.edges[edge_key(a, b)]
            if e.closed:
                return math.inf
            total += self.edge_minutes(e)
        return total

    # ---- truck helpers ---------------------------------------------------

    def truck_position(self, t: Truck) -> tuple[float, float]:
        if not t.segment:
            return NODES[t.path[0]]
        a, b = t.segment
        e = self.edges[edge_key(a, b)]
        f = min(t.progress_km / e.km, 1.0)
        (la, oa), (lb, ob) = NODES[a], NODES[b]
        return (la + (lb - la) * f, oa + (ob - oa) * f)

    def truck_eta_min(self, t: Truck) -> float:
        """Absolute sim-minute ETA at the end of the truck's path."""
        if not t.segment:
            return self.clock_min
        a, b = t.segment
        e = self.edges[edge_key(a, b)]
        remaining_seg = (
            max(e.km - t.progress_km, 0)
            / (BASE_SPEED_KMH * max(e.speed_factor, 0.05))
            * 60
        )
        if e.closed:
            # Already on a closed segment: stuck until it reopens.
            return math.inf
        return self.clock_min + remaining_seg + self.path_minutes(t.path[1:])

    # ---- serialisation for UI / tools -------------------------------------

    def snapshot(self) -> dict:
        return {
            "clock_min": round(self.clock_min, 1),
            "trucks": [
                {
                    "id": t.id,
                    "pos": self.truck_position(t),
                    "path": t.path,
                    "status": t.status,
                    "eta_min": _num(self.truck_eta_min(t)),
                    "shipments": t.shipments,
                }
                for t in self.trucks.values()
            ],
            "shipments": [s.__dict__ for s in self.shipments.values()],
            "depots": [d.__dict__ for d in self.depots.values()],
            "edges": [
                {
                    "a": e.a,
                    "b": e.b,
                    "road": e.road,
                    "closed": e.closed,
                    "speed_factor": e.speed_factor,
                    "condition": e.condition,
                    "coords": [NODES[e.a], NODES[e.b]],
                }
                for e in self.edges.values()
            ],
            "nodes": NODES,
        }


def _num(x: float) -> float | None:
    return None if math.isinf(x) else round(x, 1)


def build_demo_world() -> World:
    """Seed a fleet of trucks, depots and shipments with SLAs."""
    w = World()
    w.depots = {
        "DEPOT-A": Depot(
            "DEPOT-A", "Oakland", {"PUMP-200": 40, "VALVE-7": 120}
        ),
        "DEPOT-B": Depot(
            "DEPOT-B", "Sacramento", {"PUMP-200": 12, "VALVE-7": 30}
        ),
        "DEPOT-C": Depot("DEPOT-C", "Fresno", {"PUMP-200": 5, "VALVE-7": 60}),
    }
    routes = [
        ("TRK-01", "Oakland", "Reno", "Sierra Ski Supply"),
        ("TRK-02", "Sacramento", "Reno", "Washoe Hospital"),
        ("TRK-03", "Oakland", "Truckee", "Truckee Hardware"),
        ("TRK-04", "San Francisco", "Fresno", "Valley Farms Co-op"),
        ("TRK-05", "San Jose", "Sacramento", "Capitol Grocers"),
        ("TRK-06", "Stockton", "Reno", "Reno Data Center"),
        ("TRK-07", "Oakland", "South Lake Tahoe", "Tahoe Lodge"),
        ("TRK-08", "Fresno", "Oakland", "Port Logistics"),
        ("TRK-09", "Sacramento", "Carson City", "Carson Water Dept"),
        ("TRK-10", "San Jose", "Merced", "Merced Clinic"),
    ]
    skus = ["PUMP-200", "VALVE-7"]
    for i, (tid, src, dst, customer) in enumerate(routes):
        route = w.shortest_path(src, dst)
        if route is None:
            raise RuntimeError(f"no seed route {src} -> {dst}")
        path, minutes = route
        t = Truck(tid, path)
        sid = f"SHP-{1001 + i}"
        slack = 25 + (i * 7) % 40  # some SLAs are tight, some are relaxed
        w.shipments[sid] = Shipment(
            id=sid,
            customer=customer,
            phone=f"+1-555-01{i:02d}",
            sku=skus[i % 2],
            qty=2 + i % 4,
            destination=dst,
            sla_deadline_min=minutes + slack,
            truck_id=tid,
            penalty_usd=[0, 500, 1500][i % 3],
        )
        t.shipments.append(sid)
        w.trucks[tid] = t
    return w
