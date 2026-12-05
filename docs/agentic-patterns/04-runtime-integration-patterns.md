# 4. Runtime and Integration Patterns

[← 3. Orchestration patterns](03-orchestration-patterns.md) · [Guide index](README.md) · Next: [5. Memory and context →](05-memory-context-patterns.md)

These patterns decide **what starts the agent, how long it lives, and how it
connects** to users, systems and other agents.

### Choosing how updates move

| Mechanism | Direction | Best layer | Notes |
| --- | --- | --- | --- |
| Polling | pull | Ingestion from sources that can't push | Publish only changes; tune the interval to how fast the data really changes |
| Long polling | pull, held open | Clients behind restrictive networks | Simple fallback for push |
| Webhooks | push, HTTP | Ingestion from SaaS and partners | Verify signatures; acknowledge fast, process asynchronously |
| CDC / change streams | push from database | Ingestion from systems of record | Debezium, Datastream, DB-native streams |
| MQTT | pub/sub, lightweight | IoT, vehicles, sensors | Bridge into the main bus |
| Pub/Sub, Kafka, queues | pub/sub | Internal backbone | Fan-out, replay, backpressure, retries |
| SSE | server → client | Streaming tokens and agent progress | Plain HTTP, auto-reconnect |
| WebSocket | two-way | Interactive UIs, approvals, interrupts | Needs connection management |
| WebRTC / live APIs | two-way media | Voice and video agents | Lowest latency |
| Push / SMS / chat apps | server → person | Reaching people where they are | Often the most practical "real-time" UI |

---

## C1. Agent as a service

> **Intent:** expose the agent through a synchronous request–response API (chat
> or task endpoint), like any other microservice.

```mermaid
flowchart LR
    Client([App / channel]) -->|HTTPS| GW[API gateway<br/>auth, quotas]
    GW --> Svc[Agent service<br/>stateless runtime]
    Svc <--> Sess[(Session store)]
    Svc --> Tools[Tools / APIs]
    Svc -->|SSE stream| Client
```

**Use when.** A person or system asks and waits; tasks finish in seconds to a
minute or two.
**Avoid when.** Work takes minutes to days or waits on people (C5); work is
triggered by events (C2).

**Trade-offs.** Simplest to build, secure and scale. Long tasks risk timeouts
and poor user experience.

**Production checklist**
- [ ] Stateless instances; sessions in a managed store; streaming responses via SSE.
- [ ] Authenticate at the gateway; pass the user's identity to tools (F2).
- [ ] Per-user quotas, request timeouts, and a graceful degraded response (G5).

**Examples.** *Business:* support chat API. *Personal:* assistant in a mobile
app. *Societal:* benefits Q&A on a government portal. *Environmental:*
carbon-footprint estimator API for e-commerce checkouts.

**In ADK.** `adk api_server`, `get_fast_api_app`, deployment to Cloud Run or
Vertex AI Agent Engine; `Runner.run_async` with session services.
**In this repo.** Most recipes ([customer-service](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/customer-service)†, [rag-agent-search](../../core/python/rag-agent-search), …).
**Related.** C3, C5, F2.

---

## C2. Event-driven agent

> **Intent:** agents wake up on events from the world, not on user prompts. A
> filter in front of the model decides which events are worth reasoning about.

**Problem.** The value is in reacting quickly to changes (a storm, a failed
payment, a sensor spike), but calling an LLM on every raw event is slow, costly
and noisy.

```mermaid
flowchart LR
    subgraph Ingest
        P[Pollers<br/>diff only] --> RAW
        W[Webhooks] --> RAW
        CDC[CDC] --> RAW
        IOT[MQTT / IoT] --> RAW
    end
    RAW[[raw.events]] --> F[Filter / router<br/>apply, dedupe,<br/>debounce, aggregate]
    F --> WS[(World state)]
    F -->|rare, meaningful| TR[[agent.triggers]]
    TR --> AG[Agent worker]
    AG -->|read live| WS
    AG --> UPD[[agent.updates]] -->|SSE / WS| UI([People])
    AG --> ACT[[agent.actions]] --> Ex[Executor with approval]
```

**How it works**
1. **Ingest** each source with the mechanism it supports (see the table above).
2. **Filter before the LLM.** Apply events to state, detect *meaningful
   transitions* (on time → at risk), deduplicate, debounce and aggregate
   (one storm = one trigger).
3. **Agent workers** subscribe to triggers. Their first step re-reads live
   state (D3), because events may be stale, duplicated or out of order.
4. **Outputs** are events too: updates stream to people, actions go to an
   approval/executor service (E1).

**Use when.** Data changes continuously; latency from change to action
matters; many sources and consumers.
**Avoid when.** Changes are rare and a daily batch is fine (C4 is simpler).

**Trade-offs.** Responsive, decoupled and scalable. The costs are
distributed-systems complexity (ordering, duplicates, replay) and harder end-to-end
debugging.

**Production checklist**
- [ ] Track the ratio of raw events to LLM triggers as a cost KPI.
- [ ] Idempotent consumers (event IDs); a dead-letter queue for failed events.
- [ ] Re-validate against live state before and at execution time.
- [ ] Back-pressure: bounded queues; drop or merge stale triggers.
- [ ] Replay a recorded event stream in staging to test new agent versions (G6).

**Examples.** *Business:* logistics disruption agent; fraud-alert triage.
*Personal:* flight-change assistant that rebooks proactively. *Societal:* flood
early-warning agent notifying vulnerable residents. *Environmental:* methane-leak
detection from satellite and sensor feeds, dispatching inspection crews.

**In ADK.** Agents are invoked by your consumer code (`Runner.run_async`) on each
trigger; Pub/Sub push to Cloud Run; Eventarc for cloud events.
**In this repo.** [realtime-logistics](../../contrib/python/realtime-logistics) (complete implementation), [ambient-expense-agent](../../core/python/ambient-expense-agent) (Pub/Sub-triggered ADK 2.0 workflow).
**Related.** D3, E1, C4, F7, B7.

---

## C3. Live streaming agent

> **Intent:** a persistent, two-way, low-latency session (audio, video, text)
> where the user can interrupt and the agent can speak while tools run.

```mermaid
sequenceDiagram
    participant U as User (mic/cam)
    participant A as Live agent
    participant T as Tools
    U->>A: audio stream
    A-->>U: streamed speech
    U->>A: interrupts ("no, the other one")
    A->>A: stop, re-plan
    A->>T: tool call (async)
    A-->>U: "checking that now…"
    T-->>A: result
    A-->>U: answer
```

**Use when.** Voice-first or hands-busy settings, accessibility, coaching, field
work, live translation.
**Avoid when.** Text is acceptable and the extra infrastructure isn't justified.

**Trade-offs.** Most natural interaction, but strict latency budgets, more costly
sessions, and safety filtering on streams is harder.

**Production checklist**
- [ ] Latency budget per turn (for example, under 800 ms to first audio); measure p95.
- [ ] Barge-in handling; tool calls that don't block speech.
- [ ] Session time limits and reconnect/resume.
- [ ] Transcripts stored for audit and evaluation, with consent (F6).

**Examples.** *Business:* voice agent for field technicians. *Personal:*
language tutor. *Societal:* live interpretation for patients at a clinic; an
assistant for visually impaired users. *Environmental:* hands-free wildlife-survey
assistant logging sightings by voice.

**In ADK.** `Runner.run_live` with `LiveRequestQueue` and `RunConfig` (Gemini Live
API).
**In this repo.** [adk-voice-agent](../../core/python/adk-voice-agent).
**Related.** C1, A2, E3.

---

## C4. Ambient (scheduled) agent

> **Intent:** the agent runs on a schedule or when a watched condition becomes
> true, does background work, and only involves people when needed.

```mermaid
flowchart LR
    S[Scheduler / watch condition] --> A[Agent run]
    A --> Q{Anything that<br/>needs attention?}
    Q -- no --> Log[(Log only)]
    Q -- yes --> N[Notify / propose<br/>digest, ticket, draft]
    N --> H([Person])
```

**Use when.** Monitoring, digests, reconciliation, maintenance and compliance
sweeps: work nobody asks for but everyone needs.
**Avoid when.** Latency from change to action must be seconds (use C2).

**Trade-offs.** Simple and cheap (one run per schedule), but too many alerts lead
to people ignoring them.

**Production checklist**
- [ ] Notification policy: severity thresholds, batching, quiet hours.
- [ ] Each run is idempotent; it records where it stopped so it doesn't repeat work.
- [ ] Track the "no action needed" rate; a high rate means the schedule or filter needs adjusting.

**Examples.** *Business:* nightly reconciliation of payments against invoices.
*Personal:* weekly subscription-and-bill review. *Societal:* monitoring public
procurement data for anomalies. *Environmental:* daily biodiversity digest
from camera traps and acoustic sensors.

**In ADK.** Cloud Scheduler → Cloud Run job or Agent Engine invoking the
agent; results to email, chat or a ticketing system.
**In this repo.** [ambient-quality-agent](../../core/python/ambient-quality-agent) (runs beside a production agent on a schedule or after each deployment, and tracks recurring defects as insights), [long-horizon-harness](../../core/python/long-horizon-harness) (scheduled routines that run as persisted chats).
**Related.** C2, E2, F7.

---

## C5. Durable long-running agent

> **Intent:** an agent task that lasts minutes to weeks and survives restarts,
> deploys and waits (for people, partners or events), resuming exactly where it
> stopped.

```mermaid
stateDiagram-v2
    [*] --> Planning
    Planning --> Executing
    Executing --> WaitingForApproval: needs sign-off
    WaitingForApproval --> Executing: approved
    WaitingForApproval --> Cancelled: rejected / timeout
    Executing --> WaitingForEvent: waits on partner / data
    WaitingForEvent --> Executing: event arrives
    Executing --> Done
    Done --> [*]
```

**How it works.** Persist the task's state and progress after every step
(checkpointing). Waiting is a state, not a blocked thread. Timeouts and
reminders are scheduled events. Steps with side effects are idempotent so
resuming is safe.

**Use when.** Onboarding, claims, procurement, research projects, anything
involving people or external parties.
**Avoid when.** Tasks finish within one request.

**Trade-offs.** Robust and auditable, but needs a workflow engine or careful
state management; changing agent versions mid-task needs a plan.

**Production checklist**
- [ ] A durable store for state and step history; resumable runs.
- [ ] Versioning: in-flight tasks continue on the version they started with, or migrate explicitly.
- [ ] SLA timers, reminders and escalation for stalled waits (E3).

**Examples.** *Business:* supplier onboarding over two weeks. *Personal:*
home-move assistant coordinating utilities, address changes and deliveries.
*Societal:* disability-benefit application tracking documents and
appointments. *Environmental:* carbon-credit verification waiting on field
measurements and auditor sign-off.

**In ADK.** `LongRunningFunctionTool` for operations that complete later;
persistent session services (database, Vertex AI); `App(resumability_config=...)`
for resumable invocations. For complex flows, use an ADK 2.x graph `Workflow`
(a node can pause for a person with `RequestInput`) or an external engine
(Cloud Workflows, Temporal).
**In this repo.** [ambient-expense-agent](../../core/python/ambient-expense-agent) (workflow pauses with `RequestInput` until a reviewer decides), [long-horizon-harness](../../core/python/long-horizon-harness) (resumable sessions, history compaction, background sub-agents).
**Related.** E1, A3, D1, F6.

---

## C6. Tool gateway (MCP)

> **Intent:** expose tools and data through a standard protocol (Model Context
> Protocol), so many agents can reuse them and access can be governed in one
> place.

```mermaid
flowchart LR
    A1[Agent A] --> GW
    A2[Agent B] --> GW
    GW[MCP gateway<br/>authN/Z, allow-lists,<br/>rate limits, audit] --> S1[MCP server: CRM]
    GW --> S2[MCP server: Files]
    GW --> S3[MCP server: Ticketing]
```

**Use when.** Many agents need the same systems; platform teams want one
governed integration layer; you want to use third-party MCP servers.
**Avoid when.** One agent and one simple API: a plain function tool is simpler.

**Trade-offs.** Reuse, standardisation and central control, at the cost of one
more network hop and the risk of exposing too many tools to an agent.

**Production checklist**
- [ ] Each agent gets an allow-list of tools, not "everything the server offers" (F2).
- [ ] Tool descriptions from third-party servers are reviewed, since they reach the model's context (F3).
- [ ] The user's identity is passed through; audit at the gateway (F6).

**Examples.** *Business:* enterprise systems (ERP, CRM, HR) behind MCP for all
internal agents. *Personal:* personal agent connecting to email, calendar and
notes. *Societal:* shared MCP servers for open government data. *Environmental:*
MCP servers wrapping climate datasets and model outputs.

**In ADK.** `MCPToolset` (consume MCP servers, with `tool_filter` to limit
tools); ADK tools can also be served as an MCP server.
**In this repo.** [software-bug-assistant](https://github.com/google/adk-recipes/tree/3ec2724c2a42cf77d8605a2dec456c15c39d8f67/python/agents/software-bug-assistant)†, [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)†.
**Related.** F2, F3, C7.

---

## C7. Agent-to-agent interop (A2A)

> **Intent:** agents owned by different teams, vendors or organisations work
> together as services, exchanging tasks, status and artifacts through a
> standard protocol, without sharing internals.

```mermaid
flowchart LR
    subgraph Org_A["Retailer"]
        RA[Procurement agent]
    end
    subgraph Org_B["Supplier"]
        SB[Order agent]
    end
    subgraph Org_C["Carrier"]
        CC[Shipping agent]
    end
    RA -- "A2A task: quote 500 units" --> SB
    SB -- "A2A task: book pickup" --> CC
    CC -- "status updates (stream / push)" --> SB
    SB -- "artifact: confirmed order" --> RA
```

**How it works.** Each agent publishes an **agent card** (skills, endpoint,
auth). Clients send tasks; long tasks stream status or send push
notifications. Each side keeps its own models, data and policies.

**Use when.** Crossing team or organisation boundaries; building marketplaces or
networks of agents.
**Avoid when.** Everything belongs to one team; in-process sub-agents (B3) are
simpler and faster.

**Trade-offs.** Independent ownership and scaling, but network failures, trust
and contracts between parties, and harder end-to-end debugging.

**Production checklist**
- [ ] Mutual authentication; scoped credentials per partner (F2).
- [ ] Contracts: input/output schemas, SLAs and versioning for each skill.
- [ ] Treat partner outputs as untrusted (F3); validate before acting (F5).
- [ ] Trace IDs passed across the boundary (G2).

**Examples.** *Business:* supply-chain partner agents negotiating orders.
*Personal:* your travel agent querying airline and hotel agents. *Societal:*
inter-agency referral between health and housing services. *Environmental:*
grid operator and home-battery aggregator agents coordinating demand response.

**In ADK.** `RemoteA2aAgent` (consume a remote agent as a sub-agent) and `to_a2a`
(expose an ADK agent), installed with the `a2a` extra.
**In this repo.** [long-horizon-harness](../../core/python/long-horizon-harness) (other agents and scripts drive it over A2A).
**Related.** B3, C6, F2, F3.

---

## C8. Computer-use agent

> **Intent:** the agent operates software through its user interface (browser
> or desktop) when no API exists.

```mermaid
flowchart LR
    A[Agent] -->|action: click / type| S[Sandboxed browser / VM]
    S -->|screenshot + DOM| A
    A -->|risky step| H{Human confirm}
    H --> A
```

**Use when.** Legacy systems, partner portals, one-off back-office tasks with no
API.
**Avoid when.** An API exists. UI automation is slower, more fragile and harder
to secure.

**Trade-offs.** Unlocks systems that otherwise couldn't be integrated, but it is
slow, breaks when the UI changes, and every page it sees is untrusted input.

**Production checklist**
- [ ] Always run in a disposable sandbox with an allow-list of domains (F4).
- [ ] Confirmation before submitting, paying or deleting (E1).
- [ ] Screen recordings or step logs kept for audit (F6).

**Examples.** *Business:* entering orders into a supplier portal. *Personal:*
filling in forms on several websites. *Societal:* helping caseworkers gather
records from legacy portals. *Environmental:* collecting data from regional
monitoring sites that have no API.

**In ADK.** `ComputerUseToolset` with a `BaseComputer` implementation that drives
a sandboxed browser (for example, Playwright in a container).
**In this repo.** [brand-search-optimization](../../contrib/python/brand-search-optimization) (Gemini Computer Use reads retail search results), [personalized-shopping](https://github.com/google/adk-recipes/tree/b1910c646c3b12d6ad02ab2b0b506af31dc89ab4/python/agents/personalized-shopping)† (web-environment navigation).
**Related.** F3, F4, E1.
