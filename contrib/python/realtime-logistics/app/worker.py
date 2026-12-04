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

"""Agent worker: subscribes to `agent.triggers`, runs the agent, streams
its tool calls and text to `agent.updates`.

Two modes:
* `llm`   - the ADK agent in agent.py (needs Gemini / Vertex AI credentials)
* `rules` - a deterministic planner that calls the same tools, so the demo
            and tests run offline. Auto-selected when no credentials are set.
"""

from __future__ import annotations

import json
import logging
import os
from typing import TYPE_CHECKING

from . import tools
from .bus import AGENT_TRIGGERS, AGENT_UPDATES, Message
from .runtime import Runtime

if TYPE_CHECKING:
    from google.adk.runners import InMemoryRunner

log = logging.getLogger(__name__)
APP_NAME = "realtime_logistics"


def detect_mode() -> str:
    mode = os.getenv("AGENT_MODE", "auto")
    if mode != "auto":
        return mode
    has_creds = os.getenv("GOOGLE_API_KEY") or os.getenv(
        "GOOGLE_GENAI_USE_VERTEXAI", ""
    ).lower() in ("1", "true")
    return "llm" if has_creds and os.getenv("MODEL_NAME") else "rules"


def describe_trigger(msg: Message) -> str:
    if msg.type == "user.question":
        return f"Dispatcher asks: {msg.data['text']}"
    return (
        f"EVENT {msg.type} (trigger {msg.id}) at clock_min {msg.data.get('clock_min')}:\n"
        + json.dumps(msg.data, indent=1)
    )


class AgentWorker:
    def __init__(self, rt: Runtime, mode: str | None = None) -> None:
        self.rt = rt
        self.mode = mode or detect_mode()
        self._runner: InMemoryRunner | None = None
        self._session_id: str | None = None

    async def emit(self, kind: str, **data) -> None:
        await self.rt.bus.publish(
            AGENT_UPDATES,
            kind,
            {"trigger_id": self.rt.current_trigger_id, **data},
        )

    async def handle(self, msg: Message) -> None:
        self.rt.current_trigger_id = msg.id
        self.rt.stats.agent_runs += 1
        await self.emit(
            "run.started",
            trigger_type=msg.type,
            summary=describe_trigger(msg)[:400],
            mode=self.mode,
        )
        try:
            if self.mode == "llm":
                await self._run_llm(msg)
            else:
                await self._run_rules(msg)
        except Exception as e:  # surface failures in the UI instead of dying
            log.exception("agent run failed")
            await self.emit("run.error", error=str(e))
        await self.emit("run.finished")

    # ---- ADK / Gemini path -----------------------------------------------

    async def _run_llm(self, msg: Message) -> None:
        from google.adk.runners import InMemoryRunner
        from google.genai import types

        from .agent import root_agent

        if not os.getenv("MODEL_NAME"):
            raise RuntimeError(
                "LLM mode needs MODEL_NAME set in .env (see .env.example)."
            )
        runner = self._runner
        if runner is None:
            runner = InMemoryRunner(agent=root_agent, app_name=APP_NAME)
            self._runner = runner
            session = await runner.session_service.create_session(
                app_name=APP_NAME, user_id="dispatcher"
            )
            self._session_id = session.id
        content = types.Content(
            role="user", parts=[types.Part(text=describe_trigger(msg))]
        )
        async for event in runner.run_async(
            user_id="dispatcher",
            session_id=self._session_id,
            new_message=content,
        ):
            for call in event.get_function_calls() or []:
                await self.emit(
                    "tool.call", name=call.name, args=dict(call.args or {})
                )
            for resp in event.get_function_responses() or []:
                await self.emit(
                    "tool.result",
                    name=resp.name,
                    result=json.dumps(resp.response, default=str)[:600],
                )
            if (
                event.content
                and event.content.parts
                and not event.get_function_calls()
            ):
                text = "".join(
                    p.text or ""
                    for p in event.content.parts
                    if not getattr(p, "thought", False)
                )
                if text.strip():
                    await self.emit("agent.text", text=text)

    # ---- Offline deterministic path ----------------------------------------

    async def _call(self, fn, **kwargs):
        await self.emit("tool.call", name=fn.__name__, args=kwargs)
        result = fn(**kwargs)
        if hasattr(result, "__await__"):
            result = await result
        await self.emit(
            "tool.result",
            name=fn.__name__,
            result=json.dumps(result, default=str)[:600],
        )
        return result

    async def _run_rules(self, msg: Message) -> None:
        sit = await self._call(tools.get_situation)
        if msg.type == "user.question":
            await self.emit(
                "agent.text",
                text=(
                    f"(rules mode, no LLM) {len(sit['at_risk_shipments'])} shipments at risk, "
                    f"{len(sit['road_conditions'])} abnormal road segments, "
                    f"{len(sit['pending_proposals'])} proposals awaiting approval. "
                    "Set GOOGLE_API_KEY to get free-form answers."
                ),
            )
            return
        lines = []
        at_risk = sorted(
            sit["at_risk_shipments"], key=lambda s: -s["penalty_usd_if_late"]
        )
        for s in at_risk:
            fixed = False
            opts = await self._call(
                tools.find_reroute_options, truck_id=s["truck_id"]
            )
            best = (opts.get("options") or [None])[0]
            cur = opts.get("current_eta_min")
            if best and (
                best["meets_all_slas"]
                or cur is None
                or best["eta_min"] < cur - 10
            ):
                a = await self._call(
                    tools.propose_reroute,
                    truck_id=s["truck_id"],
                    path=best["path"],
                    reason=f"{s['shipment_id']} at risk; reroute via {', '.join(best['via_roads'])} "
                    f"(ETA {best['eta_min']} vs SLA {s['sla_deadline_min']})",
                )
                lines.append(
                    f"{a['action_id']}: reroute {s['truck_id']} via {', '.join(best['via_roads'])}"
                )
                fixed = best["meets_all_slas"]
            if not fixed:
                stock = await self._call(
                    tools.check_depot_stock,
                    sku=s["sku"],
                    qty=s["qty"],
                    destination=s["destination"],
                )
                cands = [
                    d
                    for d in stock["depots"]
                    if d["has_enough"]
                    and d["eta_min_if_dispatched_now"] is not None
                    and d["eta_min_if_dispatched_now"] <= s["sla_deadline_min"]
                ]
                if cands:
                    d = min(cands, key=lambda d: d["eta_min_if_dispatched_now"])
                    a = await self._call(
                        tools.propose_dispatch,
                        shipment_id=s["shipment_id"],
                        depot_id=d["depot_id"],
                        reason=f"Fresh truck from {d['city']} arrives by {d['eta_min_if_dispatched_now']}, "
                        f"inside SLA {s['sla_deadline_min']}",
                    )
                    lines.append(
                        f"{a['action_id']}: dispatch {s['shipment_id']} from {d['depot_id']}"
                    )
                    fixed = True
            if not fixed:
                a = await self._call(
                    tools.propose_customer_message,
                    shipment_id=s["shipment_id"],
                    message=(
                        f"Hi {s['customer']}, your {s['sku']} delivery is delayed by road "
                        "conditions. We're rerouting and will send a new ETA shortly. Sorry!"
                    ),
                )
                lines.append(f"{a['action_id']}: notify {s['customer']}")
        summary = (
            "No shipments still at risk."
            if not at_risk
            else f"{len(at_risk)} shipment(s) at risk "
            f"(${sum(s['penalty_usd_if_late'] for s in at_risk)} penalties exposed). Proposed:\n- "
            + "\n- ".join(lines or ["nothing feasible"])
        )
        await self.emit("agent.text", text=f"(rules mode) {summary}")

    async def run(self) -> None:
        async for msg in self.rt.bus.subscribe(AGENT_TRIGGERS):
            await self.handle(msg)  # one at a time: shared session, ordered
