# 0. Foundations

[← Guide index](README.md) · Next: [1. Choosing patterns →](01-choosing-patterns.md)

## 0.1 What makes an architecture "agentic"

A system is agentic when a model **decides what to do next**: which tool to
call, which sub-task to run, when it is done. That decision power is both the
value and the risk. Architecture is mostly about deciding **where that decision
power lives and how it is bounded**.

### The autonomy spectrum

```mermaid
flowchart LR
    L0["L0<br/>Single LLM call<br/>(classify, extract,<br/>summarise)"] --> L1["L1<br/>Workflow<br/>code decides the<br/>steps; LLM fills them"]
    L1 --> L2["L2<br/>Tool-using agent<br/>LLM picks tools<br/>inside one task"]
    L2 --> L3["L3<br/>Multi-agent system<br/>LLMs delegate to<br/>other LLMs"]
    L3 --> L4["L4<br/>Autonomous / ambient<br/>agent starts work<br/>itself, acts in the world"]
```

| Level | Who decides the next step | Predictability | Typical cost and latency | Example |
| --- | --- | --- | --- | --- |
| L0 Single call | Nobody; one shot | Highest | Lowest | Tag support tickets |
| L1 Workflow | Code | High | Low | Draft → check → format a report |
| L2 Tool-using agent | The model, within one task | Medium | Medium | Answer an account question using CRM tools |
| L3 Multi-agent | Several models | Lower | Higher | Research, analyse and write a market brief |
| L4 Autonomous | The model, including *when* to act | Lowest | Variable, ongoing | Monitor a fleet and propose reroutes |

**Design rule:** move right only when the task needs it. Each step to the right
buys flexibility at the cost of predictability, testability, latency and money.
A common mature shape is **an L1 workflow that contains a few L2 agents at the
points that need judgement**, with humans at the irreversible steps.

## 0.2 The building blocks

Every pattern in this guide arranges the same ten building blocks.

```mermaid
flowchart TB
    subgraph Inputs
        U[User / channel]
        EV[Events / schedules]
    end
    subgraph Agent_system["Agent system"]
        O[Orchestration<br/>workflow, routing, delegation]
        M[Model<br/>reasoning and generation]
        T[Tools<br/>APIs, code, search, UI]
        K[Knowledge<br/>retrieval, grounding]
        S[State and memory<br/>session, long-term, world state]
        G[Guardrails and policy]
    end
    subgraph Operations
        H[Human oversight]
        E[Evaluation]
        OB[Observability and audit]
    end
    U --> O
    EV --> O
    O <--> M
    M <--> T
    M <--> K
    O <--> S
    G -.checks.-> M
    G -.checks.-> T
    H -.approves / overrides.-> O
    OB -.traces.-> O
    E -.measures.-> OB
```

| Block | Question it answers | Typical ADK construct |
| --- | --- | --- |
| Model | How does it reason and write? | `LlmAgent(model=...)`, model cascades |
| Instructions | What is it for, and what must it never do? | `instruction`, `global_instruction`, state templating |
| Tools | How does it act and observe? | Function tools, `AgentTool`, `MCPToolset`, built-in tools |
| Knowledge | What does it know that the model doesn't? | RAG tools, search grounding |
| State and memory | What does it remember, and for how long? | Session `state`, `output_key`, `MemoryService`, external stores |
| Orchestration | Who decides the next step? | ADK 2.x graph `Workflow` (edges, function nodes, `RequestInput`); `SequentialAgent`, `ParallelAgent`, `LoopAgent`, `sub_agents` |
| Guardrails | What is blocked or checked automatically? | Callbacks, plugins, policy code |
| Human oversight | Where do people approve, monitor or take over? | Tool confirmation, long-running tools, approval queues |
| Evaluation | How do we know it works, and keeps working? | `adk eval`, eval sets, LLM-as-judge |
| Observability | What happened and why? | Tracing (OpenTelemetry / Cloud Trace), event logs |

## 0.3 Ten design principles for production agents

1. **Least autonomy that works.** Prefer a workflow when you can write the
   steps down. Use an agent only where the path really depends on the data.
2. **Deterministic where possible, probabilistic where needed.** Arithmetic,
   permissions, thresholds and compliance rules belong in code
   ([F5](07-safety-governance-patterns.md#f5-deterministic-policy-gates)).
3. **Treat an event as a trigger, not the truth.** Re-read live state before
   acting ([D3](05-memory-context-patterns.md#d3-world-state-snapshot)).
4. **Separate proposing from doing.** The model proposes; validated code
   executes; people approve what is hard to reverse
   ([E1](06-human-collaboration-patterns.md#e1-propose-approve-human-in-the-loop)).
5. **Treat every input as untrusted.** Documents, web pages, emails and tool
   outputs can carry prompt injections
   ([F3](07-safety-governance-patterns.md#f3-untrusted-data-isolation)).
6. **Give agents narrow tools and narrow identities.** Many small, well-named,
   well-typed tools beat one "do anything" tool
   ([F2](07-safety-governance-patterns.md#f2-least-privilege-tools-and-identity)).
7. **Curate context deliberately.** What goes into the context window decides
   quality more than prompt wording does
   ([D4](05-memory-context-patterns.md#d4-context-engineering)).
8. **Bound everything.** Set limits on iterations, tokens, money, wall-clock
   time, rate and blast radius
   ([F7](07-safety-governance-patterns.md#f7-circuit-breakers-budgets-and-kill-switch)).
9. **Evaluate trajectories, not just answers.** Check which tools were called,
   in what order, with which arguments
   ([G1](07b-production-patterns.md#g1-evaluation-harness)).
10. **Design for the bad day.** Plan for model outages, tool timeouts, stale
    data, duplicate events and adversarial users. Always keep a degraded mode
    ([G5](07b-production-patterns.md#g5-reliability-retries-idempotency-and-fallbacks)).

## 0.4 Workflow or agent? A quick test

Ask these five questions about each step:

| Question | If **yes** → |
| --- | --- |
| Can you write the steps as a flowchart today? | Workflow step (code) |
| Does the right next step depend on what you just found out? | Agent step |
| Would a wrong action be expensive, irreversible or regulated? | Add approval (E1) or a policy gate (F5) |
| Is the input open-ended natural language or messy documents? | LLM step (agent or single call) |
| Must the answer be exactly reproducible? | Code, or a single LLM call with strict schema and tests |

## 0.5 Vocabulary

| Term | Meaning in this guide |
| --- | --- |
| **Trajectory** | The sequence of model calls, tool calls and results in one run |
| **Tool** | A typed function the agent can call; its docstring is its contract |
| **Sub-agent** | An agent invoked by another agent, either as a tool (returns a result) or by transfer (takes over the conversation) |
| **Session state** | Key–value data scoped to one session and shared by its agents |
| **Memory** | Information persisted across sessions (user facts, past episodes) |
| **World state** | The live, authoritative state of the external domain (inventory, fleet, accounts) |
| **Guardrail** | An automatic check that blocks, edits or flags input, output or actions |
| **HITL / HOTL** | Human *in* the loop (approves before action) / human *on* the loop (monitors and can override) |
| **Blast radius** | The worst-case impact of a single wrong action |
| **Grounding** | Tying model output to retrieved, citable sources |
