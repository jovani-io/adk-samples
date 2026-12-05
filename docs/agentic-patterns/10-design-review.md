# 10. Design Review Checklist and Templates

[← 9. Case study](09-case-study-realtime-logistics.md) · [Guide index](README.md)

Use this chapter in design reviews and launch readiness reviews. Copy the
templates into your design doc.

## 10.1 Design review checklist

### Problem and scope
- [ ] Job story written; users, trigger and success metric named.
- [ ] Every action the system can take is listed, with impact and reversibility (chapter 1.4).
- [ ] The parts that are fixed workflow and the parts that need agent judgement are identified (chapter 0.4).

### Architecture
- [ ] Patterns chosen and justified against the eight forces (chapter 1.1).
- [ ] Each agent has a distinct reason to exist (tools, context, model or permissions).
- [ ] Data flow diagram with trust boundaries and untrusted inputs marked.
- [ ] State is designed: session state (D1), memory (D2), world state (D3); schemas defined.
- [ ] Trigger path designed: request, event (with filter), schedule, or live.
- [ ] Context budget per model call estimated (D4); procedures loaded on demand as skills where there are many (D5).
- [ ] Where output can be checked by code, a deterministic verifier decides, not the model (A4).
- [ ] Agent-rendered UI is staged, has text equivalents, and its actions pass the same policy gates (E5, F5).

### Control and safety
- [ ] Oversight level set per action (E1, E2 or autonomous) and the autonomy ramp planned (E4).
- [ ] Policy gates in code for every write path (F5).
- [ ] Least-privilege tools and user-scoped identity (F2).
- [ ] Prompt-injection threat model; isolation where untrusted content meets risky tools (F3).
- [ ] Generated code and browsing run in a sandbox (F4).
- [ ] Budgets, breakers and kill switch defined (F7).
- [ ] Escalation paths to people, including out of hours (E3).

### Quality and operations
- [ ] Eval set exists before build: golden, edge, adversarial; trajectory checks (G1).
- [ ] Tracing and dashboards defined; KPIs and SLOs agreed (G2).
- [ ] Failure-mode table and degraded modes (G5).
- [ ] Rollout plan: shadow → canary → full, with rollback criteria (G6).
- [ ] Cost model: cost per task at expected volume; model cascade considered (G3, G4).

### Responsibility
- [ ] Privacy review: data minimisation, retention, consent for memory (D2).
- [ ] Fairness review: outcomes measured across affected groups where decisions affect people.
- [ ] Transparency: users know they are dealing with an AI; decisions are explainable (F6).
- [ ] Accessibility and inclusion: alternative channels for people who can't or won't use the agent.
- [ ] Environmental footprint considered: right-sized models, caching, avoiding unnecessary runs.
- [ ] Accountable owner named for the system, and for each policy rule.

## 10.2 Architecture decision record (ADR) template

```markdown
# ADR-<n>: <decision title>

- Status: proposed | accepted | superseded by ADR-<m>
- Date:
- Owners:

## Context
<The forces at play: requirements, constraints, risks. Link to job story.>

## Options considered
1. <Option A>: patterns <IDs>; pros / cons
2. <Option B>: patterns <IDs>; pros / cons

## Decision
<What we chose and why, in terms of the forces.>

## Consequences
<What becomes easier, harder, more costly; new risks and their mitigations.>

## Validation
<How we will know this was right: evals, metrics, review date.>
```

## 10.3 Agent specification template

```markdown
# Agent: <name>

| Field | Value |
| --- | --- |
| Purpose (one sentence) | |
| Trigger(s) | request / event / schedule / live |
| Model(s) | <tier per step> |
| Patterns | <IDs> |
| Tools | <name: read/write, oversight level, policy gate> |
| State read / written | <keys and schemas> |
| Memory | <what is remembered, retention, consent> |
| Untrusted inputs | <sources and isolation approach> |
| Limits | <iterations, tokens, cost, rate> |
| Escalation | <conditions and target> |
| Eval set | <location, size, pass thresholds> |
| Owner / on-call | |
```

## 10.4 Pattern card template (for extending this guide)

```markdown
## <ID>. <Pattern name>

> **Intent:** <one sentence>

**Problem.** <the situation that makes this pattern necessary>

**Structure** <mermaid diagram>

**How it works** <3–5 bullets>

**Use when / Avoid when**

**Trade-offs.** <cost, latency, reliability, control>

**Production checklist** <3–5 checkboxes>

**Examples across domains.** Business / Personal / Societal / Environmental

**In ADK.** <primitives>
**In this repo.** <recipes>
**Related.** <IDs>
```

## 10.5 Launch readiness: the ten questions

1. What is the worst thing this agent can do, and what stops it?
2. Which actions are irreversible, and who approves them?
3. What untrusted content does it read, and what tools does it hold at that moment?
4. How do we know it is working today, and how will we know it got worse tomorrow?
5. What happens when the model provider is down or slow?
6. What does one task cost, and what happens to the bill at 10 times the volume?
7. Can we explain any single decision to an affected person within a day?
8. How does a user reach a person?
9. Who can switch it off, and how fast?
10. What would make us give it more autonomy, and what would make us take it away?
