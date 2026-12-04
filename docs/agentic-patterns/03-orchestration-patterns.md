# 3. Multi-Agent Orchestration Patterns

[← 2. Reasoning patterns](02-reasoning-patterns.md) · [Guide index](README.md) · Next: [4. Runtime and integration →](04-runtime-integration-patterns.md)

Orchestration patterns decide **who controls the flow between agents**: code
(B1, B2, B5), a lead agent (B3), the agents themselves (B4), or shared data
(B7).

> **Before going multi-agent:** each extra agent should bring something a
> single agent can't, such as a different tool set, a separate context window,
> a different model, different permissions, or parallelism. Otherwise it adds
> latency and failure points without benefit.

### Two ways to call a sub-agent

| | **Agent as tool** | **Transfer (hand-off)** |
| --- | --- | --- |
| Control | The caller keeps control and gets a result back | The sub-agent takes over the conversation |
| Context | The sub-agent sees only what it is given | The sub-agent sees the conversation |
| Good for | Focused tasks: "summarise this", "price this route" | Changing who serves the user: "you're now talking to billing" |
| ADK | `AgentTool(agent=...)` | `sub_agents=[...]` + LLM-driven `transfer_to_agent` |

---

## B1. Sequential pipeline

> **Intent:** a fixed chain of steps, each consuming the previous step's output.

**Problem.** The work has a known order (extract → validate → enrich →
summarise), but some steps need an LLM.

```mermaid
flowchart LR
    In([Input]) --> S1[Extract] --> S2[Validate<br/>code] --> S3[Enrich<br/>tools] --> S4[Summarise] --> Out([Output])
```

**How it works.** Each step writes a named result to state; the next step reads
it. Non-LLM steps (validation, formatting) are plain code. A failed check can
end the run early.

**Use when.** The order is stable, the steps are testable on their own, and you
need predictability and easy debugging.
**Avoid when.** The next step really depends on the content (use A1 or B3).

**Trade-offs.** Most predictable and cheapest multi-step design. It is rigid,
and errors carry forward unless steps validate their inputs.

**Production checklist**
- [ ] Each step has an input/output schema and a unit or eval test.
- [ ] There are validation gates between steps (schema checks, F5 rules).
- [ ] Each step's output is saved, so a run can resume or be replayed.

**Examples.** *Business:* invoice capture → three-way match → posting to the
ledger. *Personal:* receipt photo → expense entry. *Societal:* permit
application intake → completeness check → caseworker summary. *Environmental:*
satellite image → land-cover classification → deforestation alert.

**In ADK.** ADK 2.x graph `Workflow` with `edges=[...]`: plain functions as code
steps and `Agent` nodes only where judgement is needed. In 1.x style:
`SequentialAgent(sub_agents=[...])` with `output_key` on each step and `{key}`
templating in the next step's instruction.
**In this repo.** [llm-auditor](../../contrib/python/llm-auditor), [google-trends-agent](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/google-trends-agent)†.
**Related.** B2, D1, F5.

---

## B2. Parallel fan-out / gather

> **Intent:** run independent sub-tasks at the same time, then merge them.

**Problem.** A task breaks into independent parts (analyse 30 documents, check
5 data sources, generate 4 variants), and doing them one by one is too slow.

```mermaid
flowchart LR
    In([Task]) --> Split[Split]
    Split --> W1[Worker 1]
    Split --> W2[Worker 2]
    Split --> W3[Worker N]
    W1 & W2 & W3 --> Merge[Gather / reduce<br/>vote, rank, synthesise]
    Merge --> Out([Result])
```

**How it works.** Workers run concurrently with their own context and write to
separate state keys. A gather step merges, deduplicates, votes or synthesises.
Variants: **map-reduce** (same worker, different data), **specialist
panel** (different workers, same data), **voting** (same task several times
for reliability).

**Use when.** Sub-tasks don't depend on each other, latency matters, or you
want diverse perspectives.
**Avoid when.** Sub-tasks depend on each other's results, or rate limits make
parallelism pointless.

**Trade-offs.** Much lower wall-clock time, but higher peak cost and load on
rate limits. Merging is often the hardest step to get right.

**Production checklist**
- [ ] Limit concurrency to stay inside model and API quotas.
- [ ] Decide what happens when some workers fail (drop, retry, or fail the run).
- [ ] Workers write to separate state keys, so they never overwrite each other.

**Examples.** *Business:* vendor risk review checking sanctions, financials and
news in parallel. *Personal:* comparing flights, hotels and trains at once.
*Societal:* screening thousands of public consultation responses in parallel.
*Environmental:* parallel analysis of air-quality data from many sensor sites.

**In ADK.** `ParallelAgent(sub_agents=[...])`, usually inside a
`SequentialAgent` followed by a merger agent. ADK 2.x: graph `Workflow` with
`JoinNode`.
**In this repo.** [machine-learning-engineering](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/machine-learning-engineering)†.
**Related.** B6, B1, G3, F7.

---

## B3. Coordinator (supervisor)

> **Intent:** a lead agent breaks the goal down, delegates to specialist agents,
> and assembles the result.

**Problem.** The task needs several distinct skills in an order that depends on
the request (research, then analysis; or analysis first if data is supplied).

```mermaid
flowchart TB
    U([User goal]) --> C[Coordinator<br/>plans, delegates, assembles]
    C -->|AgentTool| R[Research agent<br/>search tools]
    C -->|AgentTool| D[Data agent<br/>SQL, code sandbox]
    C -->|AgentTool| W[Writer agent]
    R & D & W --> C
    C --> Out([Answer])
```

**How it works.** Specialists have focused instructions and tools, and often
cheaper models. The coordinator decides who to call and when, and can call the
same specialist more than once. Hierarchies can nest, but keep them to at most
two or three levels.

**Use when.** Several specialities, a variable order, and one owner
accountable for the final answer.
**Avoid when.** The order is fixed (B1 is cheaper and clearer), or there is
only one speciality (A1).

**Trade-offs.** Flexible and modular, and specialists can be tested and owned
by different teams. The coordinator is a single point of failure, adds a
round-trip per delegation, and its quality caps the whole system's quality.

**Production checklist**
- [ ] Specialist descriptions are precise; the coordinator chooses based on them.
- [ ] There is a limit on delegation depth and total calls (F7).
- [ ] Specialists return structured results, not prose for the coordinator to re-parse.
- [ ] Each specialist has its own eval set, plus end-to-end evals.

**Examples.** *Business:* marketing agency (strategy, copy, design, domain
search). *Personal:* life-admin assistant delegating to finance, travel and
health specialists. *Societal:* social-services case assistant coordinating
eligibility, housing and employment specialists. *Environmental:* climate-risk
analyst coordinating hazard, exposure and financial-impact agents.

**In ADK.** Coordinator `LlmAgent(tools=[AgentTool(a), AgentTool(b)])` or
`sub_agents=[...]` for transfer.
**In this repo.** [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)†, [data-science](https://github.com/google/adk-recipes/tree/b1910c646c3b12d6ad02ab2b0b506af31dc89ab4/python/agents/data-science)†, [financial-advisor](../../contrib/python/financial-advisor), [academic-research](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/academic-research)†, [marketing-agency](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/marketing-agency)†.
**Related.** A2, A3, B4, C7.

---

## B4. Hand-off

> **Intent:** ownership of the conversation passes between peer agents as the
> topic changes, with context carried over.

**Problem.** A user conversation moves across areas (booking → payment → travel
insurance). Routing once at the start isn't enough, and a coordinator relaying
every message adds latency.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Booking agent
    participant B as Payments agent
    participant H as Human agent
    U->>A: Change my flight
    A->>A: find options
    U->>A: Charge my other card
    A->>B: transfer (summary + state)
    B->>U: Card updated, confirm charge?
    U->>B: This is wrong, I want a refund
    B->>H: escalate (full context)
```

**How it works.** Each agent knows which peers exist (from their descriptions)
and transfers when a request falls outside its scope. The hand-off carries a
summary and structured state, so the user never repeats themselves. A person is
always a possible hand-off target (E3).

**Use when.** Conversations are long and multi-topic, and each area has
distinct tools and policies.
**Avoid when.** Requests are one-shot (A2 is simpler), or a single owner must
assemble one answer (B3).

**Trade-offs.** Natural user experience and low latency. Risks are
"ping-pong" between agents and context lost at each hand-off.

**Production checklist**
- [ ] Define the hand-off payload: summary, state keys, open questions.
- [ ] Detect loops (A→B→A) and escalate.
- [ ] Permissions change with the agent; tools follow the current owner (F2).

**Examples.** *Business:* telecom support moving between sales, technical and
retention. *Personal:* home assistant handing between shopping and finance.
*Societal:* hospital patient line handing between scheduling, billing and nurse
triage. *Environmental:* energy-utility assistant handing between tariff advice
and solar-installation booking.

**In ADK.** `sub_agents` on peers; the model's `transfer_to_agent` decisions
are guided by each agent's `description`. Use `disallow_transfer_to_parent` and
`disallow_transfer_to_peers` to constrain the paths.
**In this repo.** [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)†, [fomc-research](https://github.com/google/adk-recipes/tree/fd9b4fe1e1ba5c12708331b1eb75d35e222a7dc9/python/agents/fomc-research)†.
**Related.** A2, B3, E3, D1.

---

## B5. Iterative refinement loop

> **Intent:** repeat generate → evaluate → improve until a quality bar is met or
> the budget runs out.

**Problem.** The target is reachable but rarely in one pass: code that passes
tests, an image that meets a brand policy, a model that beats a baseline.

```mermaid
flowchart LR
    In([Spec]) --> G[Generate / improve]
    G --> E{Evaluate<br/>tests, rubric, metric}
    E -- below bar & budget left --> G
    E -- meets bar --> Out([Accept])
    E -- budget exhausted --> X([Best so far + flag])
```

**How it works.** The evaluator should be as objective as possible (tests,
metrics, validators); use an LLM critic only when there's no alternative. Each
iteration gets the evaluator's specific feedback. The loop stops on success,
on a maximum iteration count, or when progress stops.

**Use when.** There's a measurable quality signal, and extra attempts pay off.
**Avoid when.** There's no reliable evaluator: the loop will "improve" in
random directions.

**Trade-offs.** Quality rises with compute, but cost and latency are variable.
Watch for **reward hacking**: outputs that satisfy the evaluator without
solving the real task.

**Production checklist**
- [ ] Set `max_iterations` and a cost budget; stop when the score stops improving.
- [ ] Keep the best-so-far version, not just the latest.
- [ ] Hold out some checks the loop never sees, to detect reward hacking (G1).

**Examples.** *Business:* code agent iterating until CI passes. *Personal:*
resume tailoring until it covers the job's must-have skills. *Societal:*
translating public-health notices until back-translation checks pass.
*Environmental:* optimising building HVAC schedules in a simulator until an
energy-saving target is met.

**In ADK.** ADK 2.x graph `Workflow` with a conditional edge from the evaluator
back to the generator (for example `{"continue": generate, "done": report}`),
with the budget kept in state by a function node. In 1.x style:
`LoopAgent(sub_agents=[generator, evaluator], max_iterations=N)`; the evaluator
stops the loop with the `exit_loop` tool (sets `actions.escalate=True`).
**In this repo.** [code-security-fixer](../../contrib/python/code-security-fixer), [evolutionary-llm-optimizer](../../contrib/python/evolutionary-llm-optimizer) (both loop on a graph `Workflow` until a deterministic check passes or the budget runs out), [image-scoring](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/image-scoring)†, [blog-writer](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/blog-writer)†, [machine-learning-engineering](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/machine-learning-engineering)†, [deep-search](../../core/python/deep-search).
**Related.** A4, F7, G1.

---

## B6. Debate / ensemble

> **Intent:** produce several independent answers (different prompts, models or
> roles), then adjudicate to reduce single-model error and bias.

**Problem.** High-stakes judgements (risk ratings, diagnoses, moderation) where
one model's blind spots are unacceptable.

```mermaid
flowchart LR
    Q([Case]) --> M1[Analyst A<br/>model X]
    Q --> M2[Analyst B<br/>model Y]
    Q --> M3[Devil's advocate]
    M1 & M2 & M3 --> J[Judge / aggregator]
    J -->|agreement| Out([Decision + confidence])
    J -->|disagreement| H([Human review])
```

**How it works.** Generate the answers independently, without showing them to
each other at first. Aggregate by vote, by a judge with a rubric, or by
structured debate rounds. **Disagreement is a useful signal**: route
low-agreement cases to people.

**Use when.** Errors are costly, a calibrated confidence is needed, or bias
must be reduced.
**Avoid when.** The task is low-stakes or latency-sensitive; the cost is N times
higher.

**Trade-offs.** Better accuracy and natural uncertainty estimates, at much
higher cost. Agreement among similar models can create false confidence.

**Production checklist**
- [ ] Use genuinely diverse members (models, prompts, retrieved evidence).
- [ ] Calibrate agreement against human labels (G1).
- [ ] Log every member's answer for audit (F6).

**Examples.** *Business:* credit-memo risk rating by several analysts plus a
judge. *Personal:* second opinion on a big purchase decision. *Societal:*
content-moderation appeals with an ensemble, then human review on
disagreement. *Environmental:* species identification from camera-trap
images, with experts reviewing low-agreement images.

**In ADK.** `ParallelAgent` of analysts followed by a judge `LlmAgent`, mixing
models per agent.
**Related.** B2, A4, E3, G1.

---

## B7. Blackboard (shared workspace)

> **Intent:** agents collaborate by reading from and writing to a shared,
> structured workspace instead of messaging each other directly. A controller
> decides who acts next based on the workspace state.

**Problem.** Many contributors with partial expertise refine one shared
artifact over time (an incident timeline, a research map, a design), and the
order of contributions can't be planned.

```mermaid
flowchart TB
    BB[(Blackboard<br/>facts, hypotheses, tasks, status)]
    A1[Log analyst] <--> BB
    A2[Metrics analyst] <--> BB
    A3[Change-history agent] <--> BB
    H[Humans] <--> BB
    Ctl{Controller:<br/>who can contribute next?} --> A1 & A2 & A3
    BB --> Ctl
```

**How it works.** The workspace has a schema (facts with sources, hypotheses
with confidence, open tasks). Agents subscribe to changes they can act on, which
often means it is event-driven (C2). People are first-class contributors.

**Use when.** Problems are open-ended and investigative, with many specialists,
people and agents working together over time.
**Avoid when.** The flow is simple; a coordinator (B3) is easier to reason about.

**Trade-offs.** Very extensible and human-friendly, but hard to predict;
termination and conflict resolution need explicit rules.

**Production checklist**
- [ ] Workspace writes are typed, attributed and versioned (F6).
- [ ] Conflicts between agents are resolved by explicit rules.
- [ ] Clear completion criteria and an owner (person or controller).

**Examples.** *Business:* major-incident war room. *Personal:* home-renovation
project board shared by planning, budget and supplier agents. *Societal:*
disaster-response common operating picture. *Environmental:* wildfire-response
board combining satellite hotspots, wind forecasts and crew positions.

**In ADK.** Session `state` (small) or an external store such as Firestore or
a database (large), with agents triggered by change events (C2). The
[realtime-logistics](../../contrib/python/realtime-logistics) world model is a
simple shared workspace.
**Related.** C2, D3, B3.
