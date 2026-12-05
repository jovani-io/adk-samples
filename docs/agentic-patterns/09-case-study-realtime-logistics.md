# 9. Case Study: Real-time Logistics Disruption Agent

[← 8. Domain playbooks](08-domain-playbooks.md) · [Guide index](README.md) · Next: [10. Design review →](10-design-review.md)

This chapter traces the patterns through a **runnable** system:
[`contrib/python/realtime-logistics`](../../contrib/python/realtime-logistics).
Run it locally (no cloud account needed) and watch each pattern work. All
file names below are in its `app/` package.

## 9.1 The problem

A regional delivery fleet must keep delivery promises (SLAs) when weather,
closures and stock-outs strike. Dispatchers can't watch every truck, and
customers find out about delays too late.

**Job story.** When a disruption puts a delivery at risk, find the best
recovery option, explain it, and let a dispatcher approve it with one click,
then tell the customer.

## 9.2 Forces (chapter 1.1)

| Force | Rating | Consequence |
| --- | --- | --- |
| Task variability | High (depends on where trucks and closures are) | A1 tool-using agent |
| Consequence of error | Medium–high (SLA penalties, customer trust) | E1, F5 |
| Reversibility | Partial (a reroute can be reverted; an SMS can't) | E1 for all actions |
| Data freshness | Seconds | C2, D3 |
| Initiative | Agent starts work itself | C2 |
| Adversarial exposure | Low in the demo (internal feeds) | F1 light; F3 if partner feeds are added |

## 9.3 Architecture and pattern map

```mermaid
flowchart LR
    subgraph Ingestion["Ingestion: sources.py"]
        GPS[Fleet simulator<br/>streamed GPS]
        WX[Weather poller<br/>diff-on-poll]
        WH[Traffic webhook<br/>POST /webhooks/traffic]
        CDC[Inventory CDC]
    end
    GPS & WX & WH & CDC --> RAW[[raw.events<br/>bus.py]]
    RAW --> RT[EventRouter<br/>router.py]
    RT --> W[(World state<br/>world.py)]
    RT -->|SLA flip, aggregated| TR[[agent.triggers]]
    TR --> AG[AgentWorker<br/>worker.py + agent.py]
    AG -->|read tools| W
    AG -->|propose_* tools| AS[ActionStore<br/>actions.py]
    AS --> ACT[[agent.actions]]
    AG --> UPD[[agent.updates]]
    UPD -->|SSE| UI[Dashboard<br/>static/index.html]
    ACT -->|WebSocket| UI
    UI -->|approve / reject| AS
    AS -->|re-validate + execute| W
```

| Pattern | Where in the code | What to look for |
| --- | --- | --- |
| **C2** Event-driven | `sources.py`, `bus.py`, `router.py` | Four ingestion styles on one bus; the agent never polls |
| Filter before the LLM | `router.py` `_check_slas`, `_schedule_flush` | Triggers only on on-time → at-risk *transitions*, aggregated over 1.5 s |
| **D3** World state | `world.py`, `tools.get_situation` | The agent's first call re-reads live state; event payloads are hints |
| **A1** Tool-using agent | `agent.py`, `tools.py` | Small, typed tools with docstrings written as contracts |
| **E1** Propose–approve | `tools.propose_*`, `actions.py` | Tools queue proposals; only `approve()` executes |
| **F5** Policy gate / re-validation | `ActionStore._execute` | Reroute fails if the truck moved on or the road closed; dispatch fails if stock is gone |
| Idempotency | `ActionStore.propose` | Duplicate proposals merged; newer ones supersede; approving twice is a no-op |
| Re-planning | `router.py` (`plan.invalidated`) | A stock-out that invalidates a pending dispatch triggers the agent again |
| **G5** Deterministic fallback | `worker._run_rules` | The same tools, driven by rules, when no model is available |
| **D1** Session state | `worker._run_llm` | One ADK session per worker, so the agent has continuity across events |
| **G2** Observability | `agent.updates` stream, header counters | Every tool call is visible; raw events vs triggers vs runs vs actions |
| Delivery layer | `fast_api_app.py` | SSE for reasoning (one-way), WebSocket for map and commands (two-way) |

## 9.4 Key design decisions (as ADRs)

**ADR-1: Use a filter before the LLM instead of calling it on every event.**
*Context:* about 10 GPS pings per second. *Decision:* the router detects SLA
transitions and aggregates them. *Consequence:* in the smoke test, about 2,000
raw events led to 1 agent run; the cost no longer grows with telemetry volume.

**ADR-2: Tools propose, a person approves, code executes.**
*Context:* reroutes and customer messages affect revenue and trust.
*Decision:* no write tool changes the world directly. *Consequence:* the model
can be wrong without causing harm; the approval UI is now a product surface
that deserves design work.

**ADR-3: Re-validate on approval, not just on proposal.**
*Context:* trucks keep moving while a dispatcher decides. *Decision:* the
executor checks preconditions against live state, and accepts a truck that
has progressed *along* the proposed route. *Consequence:* stale approvals fail
safely with a clear reason, and the agent can re-plan.

**ADR-4: Keep a deterministic fallback planner.**
*Context:* demos and outages without model access. *Decision:* a rules
planner calls the same tools. *Consequence:* the system works offline, tests
are deterministic, and there is a baseline to measure the LLM against.

## 9.5 From demo to production

| Concern | Demo | Production change | Pattern |
| --- | --- | --- | --- |
| Bus | In-process | Pub/Sub topics; separate services per stage | C2 |
| State | In-memory | Firestore or Memorystore with versions; rebuildable from the event log | D3, F6 |
| Approvals | In-memory store | Durable workflow with expiry, reminders, approver identity | C5, E1 |
| Policy | Hard-coded checks | Versioned policy service (limits per customer tier) | F5 |
| Guardrails | None | Input filtering for partner feeds; output check on customer SMS | F1, F3 |
| Limits | None | Proposals per hour, SMS rate limits, kill switch | F7 |
| Evaluation | Unit and pipeline tests | Replay recorded disruption days; compare LLM vs rules vs dispatcher decisions | G1, G6 |
| Autonomy | Everything needs approval | Auto-approve low-risk reroutes after evidence | E4 |

## 9.6 Exercises

1. Add a **B6 ensemble**: two planners propose independently; send
   disagreements to the dispatcher with both options.
2. Add a **D2 memory** of dispatcher rejections ("never route hazmat via
   US-50") and recall it in the agent's instructions.
3. Add **F7 budgets**: at most N proposals per trigger and an automatic pause if
   more than 30% of proposals are rejected in an hour.
4. Expose the carrier as a separate **C7 A2A** agent that accepts or declines
   reroutes.
