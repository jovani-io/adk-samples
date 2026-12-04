# 6. Human–AI Collaboration Patterns

[← 5. Memory and context](05-memory-context-patterns.md) · [Guide index](README.md) · Next: [7. Safety and governance →](07-safety-governance-patterns.md)

Human oversight should be **designed in**: placed at the right actions, with
the right information, at the right moment. These patterns are where
accountability, trust and compliance are won or lost.

| Pattern | The human… | The agent… | Typical risk level |
| --- | --- | --- | --- |
| E1 Propose–approve | Decides | Prepares and recommends | High, irreversible |
| E2 Human on the loop | Monitors, can override | Acts | Medium, reversible |
| E3 Escalation | Takes over | Recognises its limits, hands over | Any |
| E4 Progressive autonomy | Grants trust over time | Earns it with evidence | Changes over time |
| E5 Staged generative UI | Sees, compares and acts through widgets | Stages structured UI, emitted once per turn | Any user-facing agent |

---

## E1. Propose-approve (human in the loop)

> **Intent:** the agent prepares a concrete, executable proposal with its
> reasoning; a person approves, edits or rejects it; only then does validated
> code execute it.

**Problem.** Agents are good at analysis and drafting, but some actions
(payments, medical orders, legal filings, physical-world changes) need human
accountability.

```mermaid
sequenceDiagram
    participant Ag as Agent
    participant Q as Approval queue
    participant P as Person
    participant X as Executor
    participant W as World state
    Ag->>Q: propose(action, params, reason, evidence)
    Q->>P: notify (UI, chat, email)
    P->>Q: approve / edit / reject
    Q->>X: execute(approved action)
    X->>W: re-validate preconditions
    alt still valid
        X->>W: commit (idempotent)
    else changed
        X-->>Q: failed: reason → agent re-plans
    end
```

**How it works**
- The agent's write tools **queue** proposals instead of acting.
- Each proposal is **specific and executable** (exact parameters), with a short
  reason and the evidence behind it.
- Proposals have **idempotency keys**; a newer proposal for the same target
  supersedes the older one.
- The executor **re-checks preconditions** when approval arrives, because the
  world may have changed while waiting.

**Use when.** Irreversible, high-cost, regulated or reputationally sensitive
actions.
**Avoid when.** Volume is high and actions are low-risk: approval fatigue leads
to rubber-stamping. Use E2 and E4 instead.

**Trade-offs.** Strong control and clear accountability, but human latency and
attention become the bottleneck.

**Production checklist**
- [ ] Approval UI shows: what will happen, why, evidence, impact, alternatives.
- [ ] Bulk approve for similar low-risk items; one-click reject with a reason (which feeds evals).
- [ ] Approvals expire; stale proposals are re-planned, never executed late.
- [ ] Approver identity and decision are recorded (F6); two-person rule for the highest-risk actions.

**Examples.** *Business:* reroutes, refunds over a threshold, outbound contracts.
*Personal:* sending emails or payments on your behalf. *Societal:* benefit
decisions prepared by the agent, decided by a caseworker. *Environmental:*
reservoir release changes recommended by a flood agent, approved by an
operator.

**In ADK.** `FunctionTool(..., require_confirmation=True)` (or a function that
decides per call) for built-in confirmation; `LongRunningFunctionTool` for
approvals that complete later; in an ADK 2.x graph `Workflow`, a node that
yields `RequestInput` to pause until a person answers; or custom propose tools
plus an approval service (as in realtime-logistics).
**In this repo.** [realtime-logistics](../../contrib/python/realtime-logistics) (`actions.py`), [order-processing](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/order-processing)†, [deep-search](../../core/python/deep-search) (plan approval), [ambient-expense-agent](../../core/python/ambient-expense-agent) (review of high-value expenses), [small-business-loan-agent](../../contrib/python/small-business-loan-agent) (pause for approval, then resume).
**Related.** F5, F6, D3, C5.

---

## E2. Human on the loop

> **Intent:** the agent acts on its own within set limits; people watch a live
> feed, get alerts on anomalies, and can pause, override or undo.

```mermaid
flowchart LR
    A[Agent acts<br/>within limits] --> L[(Action log)]
    L --> D[Live dashboard]
    L --> AN{Anomaly or<br/>limit near?}
    AN -- yes --> Alert[Alert on-call] --> P([Person])
    P -->|pause / override / undo| A
```

**Use when.** Reversible, medium-impact actions at volume (pricing tweaks,
routing, content tagging, energy load shifting).

**Production checklist**
- [ ] Clear limits (rate, amount, scope) enforced in code (F5, F7).
- [ ] Undo for every action, or compensating actions.
- [ ] Automatic pause when anomaly thresholds are crossed (F7).
- [ ] Regular sampling and review of autonomous actions (G1).

**Examples.** *Business:* dynamic stock rebalancing between stores. *Personal:*
automatic savings transfers within set limits. *Societal:* traffic-signal
timing adjustments with operator oversight. *Environmental:* smart-grid
battery dispatch within operator-set limits.

**Related.** E4, F7, G2.

---

## E3. Escalation to human

> **Intent:** the agent recognises when it should not continue (low confidence,
> policy edge case, user distress, repeated failure) and hands over to a person
> with full context.

**Triggers to design for**
- Low confidence or disagreement (A2 router confidence, B6 ensemble disagreement).
- Policy edge cases (F5 rules return "needs human").
- Signals of distress or vulnerability: health, safety, financial hardship, minors.
- Repeated tool failures or loops; the user explicitly asks for a person.

**Hand-over package:** summary, what has been tried, the relevant state, the
open question, and the suggested next step. The person must never have to ask
"what's going on?".

**Production checklist**
- [ ] Escalation reachable from every state; the user always has a way out.
- [ ] Rate of escalations and their outcomes tracked; used to improve the agent.
- [ ] Out-of-hours behaviour defined (queue, callback, emergency route).

**Examples.** *Business:* support escalation to a specialist team. *Personal:*
finance agent escalating a suspected fraud to the bank. *Societal:* mental-health
signposting with an immediate crisis-line hand-over. *Environmental:* pollution
report escalated to an inspector when it involves a health hazard.

**In ADK.** A transfer target or tool such as `escalate_to_human` that creates a
ticket or hand-off; `before_model_callback` checks for distress or policy
triggers.
**Related.** B4, F1, F5.

---

## E4. Progressive autonomy

> **Intent:** autonomy is granted per action type in stages, each unlocked by
> measured evidence, and can be withdrawn automatically.

```mermaid
flowchart LR
    S0["Stage 0<br/>Shadow<br/>agent proposes,<br/>nobody sees"] --> S1["Stage 1<br/>Assist<br/>suggestions<br/>shown to people"]
    S1 --> S2["Stage 2<br/>Supervised<br/>propose–approve (E1)"]
    S2 --> S3["Stage 3<br/>Autonomous within limits<br/>human on the loop (E2)"]
    S3 -. "error rate ↑ / incident" .-> S2
```

**Promotion criteria (examples)**
- Agreement with human decisions ≥ 95% over at least 500 cases at the current stage.
- No severe incident in the last 30 days.
- Edge cases sampled and reviewed by domain experts.

**Production checklist**
- [ ] Autonomy level stored as configuration per action type, not hard-coded.
- [ ] Metrics compared per stage: accuracy, time saved, overrides, incidents.
- [ ] Automatic demotion rules (F7).

**Examples.** *Business:* invoice coding goes from suggestions, to auto-posting
under $1k, to auto-posting all with sampling. *Personal:* an email agent drafts
first, then auto-replies to routine scheduling. *Societal:* document
classification in records offices. *Environmental:* irrigation scheduling from
advisory to automatic within water-budget limits.

**Related.** E1, E2, G6, F7.

---

## E5. Staged generative UI

> **Intent:** the agent answers with structured interface elements (cards,
> tables, timelines, forms) that a staging layer decides to show, update or
> withhold, instead of tools rendering them directly.

**Problem.** Plain text is a poor way to compare options, approve a proposal
or fill in details. Letting tools render widgets as soon as they run works for
one widget, but breaks across turns: widgets can't be shown again without
recomputing, two tools can send the same widget twice, the order depends on the
model's tool calls, and an unchanged widget is resent as if it were new.

```mermaid
flowchart LR
    T1[Tool: search] -->|payload| ST[(Staged widgets<br/>in session state)]
    T2[Tool: compare] -->|payload| ST
    T3[Tool: show_again] -->|flag| ST
    ST --> F[End-of-turn flush<br/>dedupe, order, suppress unchanged]
    F --> UI[Client renders<br/>widgets beside the reply]
    F --> LOG[Outcome per widget:<br/>emitted or why not]
```

**How it works**
- Tools never render. Each one writes a widget payload into session state and
  returns a short text summary to the model.
- One step at the end of the turn converts what was staged and emits it, in a
  declared order, once per widget id.
- Because payloads outlive the turn, a later request ("show me those again")
  re-emits without recomputing, and an update that changes nothing is
  suppressed.
- The flush records why each widget was or wasn't sent, which answers "why is
  my widget missing?".

**Use when.** Users compare, choose or approve things (products, plans, routes,
proposals); the same widget is revisited or updated over several turns; or the
same agent serves several front ends.
**Avoid when.** Answers are short text, or a single widget per turn is enough;
tools can then render directly.

**Trade-offs.** Faster decisions and fewer misunderstandings for users, and
predictable, testable UI behaviour. Costs a staging layer, a widget schema
shared with every client, and accessibility work for each widget type.

**Production checklist**
- [ ] Widgets are declarative data (a schema such as A2UI), never generated code or HTML.
- [ ] Only one place in the code emits widgets; a test fails if a tool renders directly.
- [ ] Every widget has a text equivalent for screen readers and text-only channels.
- [ ] Actions taken through a widget (approve, buy) go through the same policy gates as text requests (F5, E1).

**Examples.** *Business:* a procurement agent showing a supplier comparison
table with an approve button (E1). *Personal:* a shopping assistant with
product cards and a delivery timeline. *Societal:* a benefits assistant
showing an eligibility checklist the applicant can fill in. *Environmental:*
a home-energy coach showing a usage chart and the savings from each option.

**In ADK.** Tools write payloads to state through `ToolContext`; an
`after_agent_callback` emits them with `render_ui_widget`; A2UI as the widget
format; long-horizon-harness streams structured UI parts over A2A (C7).
**In this repo.** [staged-ui-widgets](../../contrib/python/staged-ui-widgets) (A2UI product cards, comparison table, delivery timeline, spend chart).
**Related.** E1, D1, C7, F5.
