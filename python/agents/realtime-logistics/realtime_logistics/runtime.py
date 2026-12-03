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

"""Shared runtime handles (world, bus, action store) used by agent tools.

ADK tools are plain functions, so they reach shared state through this
module rather than through arguments the model would have to supply.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .actions import ActionStore
    from .bus import InMemoryBus
    from .world import World


@dataclass
class Stats:
    raw_events: int = 0
    triggers: int = 0
    agent_runs: int = 0

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def stats_payload(rt: "Runtime") -> dict:
    acts = list(rt.actions.actions.values())
    return {
        **rt.stats.as_dict(),
        "actions_proposed": len(acts),
        "actions_executed": sum(a.status == "executed" for a in acts),
    }


@dataclass
class Runtime:
    world: "World"
    bus: "InMemoryBus"
    actions: "ActionStore"
    stats: Stats = field(default_factory=Stats)
    current_trigger_id: str | None = None


_RUNTIME: Runtime | None = None


def set_runtime(rt: Runtime) -> None:
    global _RUNTIME
    _RUNTIME = rt


def get_runtime() -> Runtime:
    if _RUNTIME is None:
        raise RuntimeError(
            "Logistics runtime not started. Run `python -m realtime_logistics.server`."
        )
    return _RUNTIME
