# 5. Memory, Knowledge and Context Patterns

[← 4. Runtime and integration](04-runtime-integration-patterns.md) · [Guide index](README.md) · Next: [6. Human–AI collaboration →](06-human-collaboration-patterns.md)

An agent only knows what is in its context window right now. These patterns
decide **what is stored, where, for how long, and what gets loaded into
context**.

```mermaid
flowchart TB
    subgraph Context["Context window (per model call)"]
        I[Instructions]
        Q[Current request]
        H[Recent turns / summary]
        R[Retrieved knowledge]
        ST[Relevant state]
        TL[Tool definitions]
    end
    SS[(D1 Session state<br/>minutes–hours)] --> ST
    LT[(D2 Long-term memory<br/>months–years)] --> H
    WS[(D3 World state<br/>live)] --> ST
    KB[(Knowledge base<br/>A5)] --> R
```

| Store | Scope | Lifetime | Example contents |
| --- | --- | --- | --- |
| Session state (D1) | One conversation or task | Minutes to days | Draft plan, extracted fields, step results |
| Long-term memory (D2) | One user or organisation | Months to years | Preferences, past cases, learned procedures |
| World state (D3) | The domain | Live | Inventory, fleet positions, account balances |
| Knowledge base (A5) | Everyone with access | Versioned | Policies, manuals, research |

---

## D1. Structured session state

> **Intent:** pass data between steps and agents as named, typed state, not by
> having each agent re-read the chat transcript.

**Problem.** In multi-step systems, later agents re-interpret earlier prose,
lose details and use tokens re-reading history.

```mermaid
flowchart LR
    A[Extractor] -->|state.claim| S[(Session state)]
    S -->|"{claim}"| B[Assessor]
    B -->|state.assessment| S
    S -->|"{claim} {assessment}"| C[Letter writer]
```

**How it works.** Each step writes a defined key (ideally a schema-validated
object). Instructions pull in only the keys they need. Key prefixes separate
scopes (for example, user-level versus session-level versus temporary).

**Use when.** Always in multi-step systems.

**Production checklist**
- [ ] A schema for each state key; validate when writing.
- [ ] No secrets or unnecessary personal data in state; state is often logged.
- [ ] Clean up temporary keys between steps to keep context small.

**Examples.** *Business:* loan-application fields shared from intake to
underwriting to the letter. *Personal:* trip constraints (budget, dates) shared
by all travel sub-agents. *Societal:* case facts shared across eligibility
checks. *Environmental:* site parameters shared across hazard, ecology and
permitting agents.

**In ADK.** `session.state`; `output_key` on agents; `{key}` templating in
instructions; `tool_context.state` in tools; prefixes `user:`, `app:`,
`temp:` for scope.
**In this repo.** [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)†, [deep-search](../../core/python/deep-search).
**Related.** B1, B3, D4.

---

## D2. Long-term memory

> **Intent:** remember useful information across sessions (who the user is,
> what happened before, what worked) and recall it when relevant.

**Three kinds of memory**

| Kind | What it stores | Example | Typical implementation |
| --- | --- | --- | --- |
| **Semantic** | Facts and preferences | "Prefers aisle seats; vegetarian" | Profile store, extracted facts |
| **Episodic** | Past interactions and outcomes | "Last month's refund was approved after 2 days" | Session summaries in a searchable store |
| **Procedural** | How to do things well | "For this client, always attach the SLA table" | Curated playbooks, improved instructions, examples |

```mermaid
flowchart LR
    S[Finished session] --> X[Memory extraction<br/>what is worth keeping?]
    X --> P{Policy:<br/>consent, PII, retention}
    P --> M[(Memory store)]
    Q([New session]) --> R[Recall:<br/>search by relevance]
    M --> R --> A[Agent context]
```

**Use when.** Personalisation, continuity across sessions, or learning from past
cases improves outcomes.
**Avoid when.** Interactions are anonymous or one-off, or the regulatory cost of
storing personal data outweighs the benefit.

**Trade-offs.** Better experience and efficiency. Risks: privacy, stale or wrong
memories, and memory poisoning (malicious content stored and later trusted).

**Production checklist**
- [ ] Explicit consent; users can view, correct and delete what is remembered.
- [ ] Retention periods; sensitive categories excluded or encrypted.
- [ ] Memories stored with their source and date; older or unverified memories carry less weight.
- [ ] Memory writes treated as untrusted (F3); no instructions stored as "facts".

**Examples.** *Business:* account-manager agent remembering client history.
*Personal:* health-routine coach remembering goals and progress. *Societal:*
tutoring agent remembering a learner's misconceptions. *Environmental:*
farm advisor remembering each field's history.

**In ADK.** `MemoryService` (`InMemoryMemoryService` for development,
`VertexAiMemoryBankService` for managed memory); `load_memory` and
`preload_memory` tools; save sessions to memory when they end.
**In this repo.** [cross-session-memory](../../core/python/cross-session-memory) (Memory Bank, saved by an `after_agent_callback`).
**Related.** D4, F3, F2.

---

## D3. World-state snapshot

> **Intent:** keep an authoritative, current model of the domain that agents
> read through tools. Events tell agents *that* something changed; the snapshot
> tells them *what is true now*.

**Problem.** Agents acting directly on event payloads use stale, duplicated or
out-of-order information. Agents that query every source system live are slow
and overload those systems.

```mermaid
flowchart LR
    E[[Events]] --> U[State updater]
    U --> W[(World state<br/>versioned)]
    A[Agent] -->|read tools| W
    A -->|propose| X[Executor]
    X -->|re-validate against current version| W
    X -->|commit effect| Sys[Systems of record]
```

**How it works.** A single updater applies events to the state. Agents read
through tools. The executor checks the version or conditions again before
committing anything (optimistic concurrency).

**Use when.** Operational agents in fast-changing domains (fleets, inventory,
grids, markets, incidents).

**Production checklist**
- [ ] Each piece of state has a version or timestamp; read tools return it.
- [ ] The executor's conditions are explicit, for example "truck still on segment X", "stock ≥ qty".
- [ ] State can be rebuilt from the event log (F6).

**Examples.** *Business:* fleet and inventory twin for dispatch.
*Personal:* household budget snapshot for a finance agent. *Societal:* hospital
bed and staffing status for patient-flow agents. *Environmental:* river-basin
water levels and reservoir releases for a flood agent.

**In ADK.** Tools reading from Firestore, Memorystore, Spanner or a database;
a runtime handle shared by the tools.
**In this repo.** [realtime-logistics](../../contrib/python/realtime-logistics) (`world.py`, `actions.py`).
**Related.** C2, B7, E1, F5.

---

## D4. Context engineering

> **Intent:** deliberately decide what enters each model call (instructions,
> examples, history, retrieved facts, tools) and keep it relevant, small and
> ordered.

**Problem.** Long contexts lower quality ("lost in the middle"), raise cost and
latency, and spread untrusted content. Long-running agents eventually exceed
the window.

**Techniques**

| Technique | What it does | When |
| --- | --- | --- |
| **Just-in-time retrieval** | Load facts through tools when needed, not all up front | Large knowledge, uncertain needs |
| **History compaction** | Summarise older turns; keep recent turns verbatim | Long conversations |
| **Scoped sub-agent context** | Sub-agents get only their task and inputs | Multi-agent systems (B3 via `AgentTool`) |
| **Tool pruning** | Expose only the tools relevant to this step or route | Many tools; reduces wrong tool calls |
| **Stable prefix + caching** | Keep fixed instructions first and cache them | High volume (G4) |
| **Structured over prose** | Pass JSON state instead of narrative | Data handed between steps |
| **Explicit provenance** | Label each block of content: trusted instructions vs untrusted data | Always (F3) |

**Production checklist**
- [ ] Measure tokens per call and per task; set budgets (F7).
- [ ] Order context consistently: instructions → state → retrieved data → request.
- [ ] Test quality as context grows; stress-test with long sessions (G1).

**Examples.** *Business:* support agent loading only the current customer's
open orders. *Personal:* email agent summarising long threads before drafting.
*Societal:* a case agent loading only the policy sections relevant to the case.
*Environmental:* a climate analyst loading only the regions and years asked about.

**In ADK.** `include_contents="none"` for stateless sub-agents; `AgentTool` for
isolated context; `before_model_callback` to edit requests; App-level
`events_compaction_config` and `context_cache_config` (check your ADK version).
**Related.** D1, D2, A5, G4, F3.
