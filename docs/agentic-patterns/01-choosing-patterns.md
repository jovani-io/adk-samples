# 1. Choosing Patterns

[← 0. Foundations](00-foundations.md) · [Guide index](README.md) · Next: [2. Reasoning patterns →](02-reasoning-patterns.md)

Real systems combine 4–8 patterns, one or more from each family. This chapter
gives a repeatable way to pick them.

## 1.1 Characterise the use case: eight forces

Score your use case on each force before choosing. Each force pushes the
design towards particular patterns.

| Force | Low end → high end | What high pushes you towards |
| --- | --- | --- |
| **Task variability** | same steps every time → depends on findings | A1, A3, B3 instead of B1 |
| **Consequence of error** | cosmetic → financial, legal, physical, safety | E1, F5, F6, F7, E4 |
| **Reversibility** | easily undone → irreversible | E1 before every irreversible action |
| **Data freshness** | static docs → second-by-second | C2, C3, D3 |
| **Initiative** | answers when asked → acts on its own | C4, C2, E2 |
| **Duration** | seconds → days or weeks | C5, D1, durable state |
| **Breadth of expertise** | one skill → many domains | A2, B3, C7, D5 |
| **Adversarial exposure** | internal trusted data → public, untrusted content | F1, F3, F4, F2 |

Also note the **non-functional targets**: p95 latency, cost per task, volume
per day, availability, data residency and regulatory regime. They often decide
between otherwise equal designs.

## 1.2 Decision tree

```mermaid
flowchart TD
    Start([New use case]) --> Q1{Can the steps be<br/>written down in advance?}
    Q1 -- Yes --> Q1a{Independent steps?}
    Q1a -- Yes --> B2[B2 Parallel fan-out]
    Q1a -- No --> B1[B1 Sequential pipeline]
    Q1 -- No --> Q2{One skill area or many?}
    Q2 -- One --> A1[A1 Tool-using agent]
    Q2 -- Many, distinct request types --> A2[A2 Router]
    Q2 -- Many, combined in one task --> B3[B3 Coordinator]
    A1 & A2 & B3 & B1 & B2 --> Q3{Quality bar hard to<br/>hit in one pass?}
    Q3 -- Yes --> A4[Add A4 critic or B5 loop]
    Q3 -- No --> Q4
    A4 --> Q4{Needs private or<br/>fresh knowledge?}
    Q4 -- Docs --> A5[Add A5 agentic RAG]
    Q4 -- Live systems --> D3[Add D3 world state + tools]
    Q4 -- No --> Q5
    A5 --> Q5
    D3 --> Q5{What starts the work?}
    Q5 -- A person, waits for answer --> C1[C1 Agent as a service]
    Q5 -- A person, real-time voice/video --> C3[C3 Live streaming]
    Q5 -- External events --> C2[C2 Event-driven]
    Q5 -- A clock / condition --> C4[C4 Ambient]
    C1 & C3 & C2 & C4 --> Q6{Can any action cause<br/>harm or cost if wrong?}
    Q6 -- Yes --> E1[E1 Propose–approve + F5 policy gates + F7 budgets]
    Q6 -- No --> Q7
    E1 --> Q7{Runs longer than<br/>a request, or waits on people?}
    Q7 -- Yes --> C5[C5 Durable agent]
    Q7 -- No --> Done([Always add: F1, F6, G1, G2])
    C5 --> Done
```

## 1.3 Composition recipes

These blueprints recur across industries. Start from the closest one and
adjust.

| Recipe | Pattern stack | Good for |
| --- | --- | --- |
| **Grounded assistant** | C1 + A1 + A5 + D2 + F1 + E3 | Help desks, policy Q&A, internal knowledge, citizen services |
| **Document pipeline** | C1 or C2 + B1 + B2 + A4 + F5 + E1 (exceptions only) | Invoices, claims, permits, contracts, research screening |
| **Research and synthesis** | A3 + B3 + B2 + A5 + A4 + D1 | Market research, literature review, due diligence, policy analysis |
| **Operations copilot** | C2 + D3 + A1 + E1 + F7 + F6 | Logistics, IT incidents, grid operations, fraud ops |
| **Personal agent** | C1 + C4 + D2 + D5 + C6 + F2 + E1 | Inbox and calendar, finances, travel, health routines |
| **Creative production** | B1 + B5 + A4 + B6 + E1 | Marketing content, design variants, code generation |
| **Real-time conversational** | C3 + A2 + A1 + D2 + F1 + E3 | Voice support, tutoring, accessibility assistants |
| **Cross-organisation network** | C7 + B3 + F2 + F6 + F3 | Supply-chain partners, inter-agency services, marketplaces |
| **Autonomous monitor** | C4 + C2 + D3 + A4 + E2 + F7 + E4 | Compliance monitoring, environmental sensing, security |
| **Verified optimiser** | B1 + B5 + A4 (deterministic verifier) + F4 + F7 + E1 | Code fixes, query and cost tuning, configuration search |
| **Guided commerce** | C1 + A1 + A5 + D1 + E5 + E1 | Shopping, plan comparison, booking, self-service applications |

## 1.4 Matching autonomy to risk

Combine **consequence of error** with **reversibility** to set the default
oversight level for each *action* (not each agent).

|  | Easily reversible | Hard to reverse | Irreversible or regulated |
| --- | --- | --- | --- |
| **Low impact** | Act autonomously, log (F6) | Act, notify (E2) | Propose–approve (E1) |
| **Medium impact** | Act, notify (E2) | Propose–approve (E1) | E1 + policy gate (F5) |
| **High impact** | E1 | E1 + F5 + two-person rule | Human decides; agent only prepares (E1 + F5 + F6) |

The same agent can sit in different cells per tool. For example: reading a
calendar is autonomous, sending an email needs approval, and paying an invoice
needs approval, a policy gate and an audit record.

## 1.5 Anti-patterns to avoid

| Anti-pattern | Symptom | Fix |
| --- | --- | --- |
| **Agent for everything** | Slow, costly, flaky runs for tasks with fixed steps | Turn the fixed parts into a workflow (B1/B2); keep agents for judgement |
| **The god agent** | One prompt with 40 tools and 5 jobs; tools picked wrongly | Split by job with A2 or B3; keep about 10–15 tools per agent; load procedures on demand as skills (D5) |
| **The model grades itself** | The same model writes and approves its own output | A separate critic (A4), or better, a deterministic verifier |
| **Tools that render UI** | Duplicate or missing widgets; order changes run to run | Stage widgets in state and emit them once per turn (E5) |
| **Multi-agent theatre** | Many "personas" chatting with no clear benefit | Every agent needs a distinct tool set, context or model; otherwise merge |
| **LLM on every event** | Bill grows with traffic; same incident analysed 50 times | Filter, deduplicate and aggregate before the model (C2) |
| **Prompt as policy** | "Never refund over $500" is written only in the prompt | Enforce in code (F5); the prompt only explains it |
| **Unbounded loops** | Reflection loops that never converge | Set a max iteration count, a budget and a convergence test (B5, F7) |
| **Chat history as database** | Data passed between steps by re-reading the transcript | Structured state (D1) and external stores (D3) |
| **Acting on stale events** | Actions based on what was true 5 minutes ago | Re-validate against live state at execution time (D3, E1) |
| **Trusting retrieved text** | A web page or email steers the agent | Isolate untrusted data (F3); narrow tools (F2) |
| **Launch without evals** | Regressions found by customers | Eval sets on every change (G1), shadow mode (G6) |
| **No off switch** | Can't stop a misbehaving agent quickly | Feature flags, kill switch, circuit breakers (F7) |

## 1.6 A step-by-step design method

1. **Write the job story.** "When ___, the agent should ___, so that ___."
   Name the users, the trigger and what success looks like.
2. **List the actions** the system could take. Rate each one for impact and
   reversibility (section 1.4).
3. **Score the eight forces** (section 1.1).
4. **Walk the decision tree** (section 1.2) and pick a starting recipe
   (section 1.3).
5. **Draw the data flow:** triggers → filter → state → agents → tools →
   approvals → effects. Mark trust boundaries.
6. **Define the evaluation** before building: golden tasks, trajectory checks,
   safety probes, and KPI targets.
7. **Plan the autonomy ramp** (E4): shadow mode → assisted → supervised →
   autonomous for low-risk actions.
8. **Run the design review** ([chapter 10](10-design-review.md)) and record
   decisions as architecture decision records.
