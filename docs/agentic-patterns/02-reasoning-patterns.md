# 2. Single-Agent and Reasoning Patterns

[← 1. Choosing patterns](01-choosing-patterns.md) · [Guide index](README.md) · Next: [3. Orchestration patterns →](03-orchestration-patterns.md)

These patterns shape how **one agent** thinks and acts. They are the units
that the orchestration patterns in chapter 3 combine.

---

## A1. Tool-using agent (ReAct)

> **Intent:** one model works in a loop of reason → call a tool → observe the
> result, until it can answer or finish the task.

**Problem.** The steps depend on what the agent finds out: look up the order,
then the shipping status, then the refund policy. You can't write the path down
in advance, but the tools are known.

**Structure**

```mermaid
flowchart LR
    In([Request]) --> M{Model:<br/>reason}
    M -- tool call --> T[Tool]
    T -- observation --> M
    M -- final answer --> Out([Response])
```

**How it works**
- The model sees the instructions, the conversation and each tool's name,
  docstring and typed parameters.
- On each turn it either calls one or more tools or answers.
- Tool results go back into the context; the loop ends when the model answers,
  hits a step limit, or a tool ends the run.

**Use when**
- One coherent job needs a handful of tools (roughly 3–15).
- The path varies by case, but the job stays the same.

**Avoid when**
- The steps are always the same (use B1); tools are numerous and unrelated
  (use A2 or B3); actions are high-impact (wrap with E1 and F5).

**Trade-offs.** It is flexible and quick to build. Reliability depends on tool
design, and cost and latency grow with the number of turns.

**Production checklist**
- [ ] Tools are small and single-purpose, with clear docstrings and typed parameters.
- [ ] Tool errors come back as structured messages the model can recover from, not stack traces.
- [ ] Read tools are separate from write tools; write tools are guarded (F1, F5, E1).
- [ ] There is a maximum number of tool calls per run, and timeouts on each tool.
- [ ] Trajectory evals check that the right tools are called with the right arguments (G1).

**Examples across domains**
- *Business:* customer-service agent that checks orders, applies policy and books returns.
- *Personal:* home-finance helper that reads transactions and categorises spending.
- *Societal:* benefits-eligibility assistant that checks rules and documents.
- *Environmental:* farm advisor that combines soil-sensor readings, weather forecasts and crop guides.

**In ADK.** `LlmAgent(tools=[...])` with Python functions (docstrings become the
tool schema), built-in tools such as `google_search`, `MCPToolset` or
`AgentTool`. Use `ToolContext` to read or write state inside a tool.

**In this repo.** [customer-service](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/customer-service)†, [realtime-logistics](../../contrib/python/realtime-logistics) (`tools.py`).

**Related.** A2, B3, F1, F2, F5.

---

## A2. Router

> **Intent:** classify each request and send it to the specialist agent, workflow
> or plain function best suited to it.

**Problem.** One front door receives very different requests (billing, tech
support, sales). A single agent with every tool and instruction becomes
confused, slow and expensive.

**Structure**

```mermaid
flowchart LR
    In([Request]) --> R{Router<br/>small model or rules}
    R -->|billing| A[Billing agent]
    R -->|technical| B[Support workflow]
    R -->|FAQ| C[Cached answer / RAG]
    R -->|unclear or risky| H[Human / clarify]
```

**How it works**
- The router can be keyword rules, an embedding classifier, a small model or
  an LLM with structured output, from cheapest to most flexible.
- It returns a route plus a confidence score. Low confidence leads to a
  clarifying question or a human.
- Each route has its own focused instructions, tools and model size.

**Use when**
- Requests fall into distinct categories with different tools or rules.
- You want cheap handling for easy requests and costly handling only for hard
  ones (cost routing; see G3).

**Avoid when**
- One task needs several specialities together (use B3 coordinator).
- The categories are fuzzy and change mid-conversation (use B4 hand-off).

**Trade-offs.** Cheaper and more accurate per route, and each route can be
tested separately. The cost is a misrouting risk and one more hop of latency.

**Production checklist**
- [ ] Every route has a confidence threshold and a fallback route.
- [ ] Misroutes are logged and fed into the router's eval set.
- [ ] The router can't be pushed by user text into a privileged route (F3); routes carry their own permissions.

**Examples across domains**
- *Business:* insurance front door routing to claims, policy changes, sales.
- *Personal:* personal assistant routing to calendar, email or shopping skills.
- *Societal:* city 311 service routing to waste, roads, permits or emergencies.
- *Environmental:* citizen-science intake routing photos to species ID, pollution reports or invasive-species alerts.

**In ADK.** A coordinator `LlmAgent` whose `sub_agents` have clear
`description`s; the model transfers to the best match. For deterministic
routing, use a custom `BaseAgent` or an ADK 2.x graph `Workflow` with
conditional edges.

**In this repo.** [auto-insurance-agent](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/auto-insurance-agent)†, [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)†.

**Related.** B3, B4, G3, E3.

---

## A3. Planner–executor

> **Intent:** write an explicit plan first, then execute its steps, re-planning
> when results differ from what was expected.

**Problem.** For long, multi-step goals, step-by-step improvisation (A1) drifts,
repeats itself or forgets parts of the goal.

**Structure**

```mermaid
flowchart LR
    G([Goal]) --> P[Planner]
    P --> Plan[(Plan:<br/>ordered steps)]
    Plan --> H{Human review?}
    H -->|approve / edit| X[Executor<br/>step by step]
    X -->|results| C{On track?}
    C -- yes, more steps --> X
    C -- no --> P
    C -- done --> S[Synthesiser] --> Out([Result])
```

**How it works**
- The planner writes a structured plan (a list of steps with goals, tools and
  completion criteria) into state.
- Optionally a person reviews or edits the plan. This is cheap oversight with
  high leverage.
- The executor works through the steps. A check after each step decides
  whether to continue, re-plan or stop.

**Use when**
- Goals take many steps (research, migrations, multi-part analyses).
- Stakeholders want to see and approve the approach before money or time is
  spent.

**Avoid when**
- The task is short; planning overhead would exceed the work.
- The environment changes too fast for a plan to stay valid (use C2 with A1).

**Trade-offs.** Gives coherence, transparency and a natural approval point. Costs
an extra model call, and plans can become stale.

**Production checklist**
- [ ] The plan is structured data (a schema), not free text.
- [ ] There is a limit on how many times the agent may re-plan.
- [ ] Progress is saved per step, so a run can resume (C5).

**Examples across domains**
- *Business:* due-diligence agent that plans which filings, news and financials to review.
- *Personal:* trip planner that drafts an itinerary for approval before booking.
- *Societal:* grant-proposal assistant that plans sections, evidence and deadlines.
- *Environmental:* site-assessment agent that plans which datasets (land cover, flood maps, species records) to analyse.

**In ADK.** A planner `LlmAgent` with `output_key="plan"`, followed by an
executor (`LoopAgent` or coordinator) that reads `{plan}` from state. ADK also
provides `planners` (for example `BuiltInPlanner` to use the model's
thinking).

**In this repo.** [deep-search](../../core/python/deep-search) (plan, human approval, research loop).

**Related.** B5, E1, C5, D1.

---

## A4. Generator–critic (reflection)

> **Intent:** separate producing an answer from judging it, so quality is
> checked against explicit criteria.

**Problem.** One-pass outputs contain factual errors, policy violations or
missed requirements, and the model rarely catches its own mistakes in the same
pass.

**Structure**

```mermaid
flowchart LR
    In([Task]) --> G[Generator]
    G --> D[(Draft)]
    D --> C[Critic<br/>rubric, tools, grounding]
    C -->|issues| R[Reviser]
    R --> Out([Improved output])
    C -->|pass| Out
```

**How it works**
- The critic gets a **rubric** (requirements, policy, style) and ideally tools
  to check facts (search, database, calculator). Self-critique without new
  information helps much less.
- The critic returns structured findings: pass or fail, issues and evidence.
- The reviser fixes only what the findings list. If it has to repeat, it
  becomes B5.

**Use when**
- Outputs have verifiable requirements: facts, citations, format, policy,
  tests that pass.
- Errors are costly, but a person can't review every output.

**Avoid when**
- There are no clear criteria. A critic asked to "make it better" adds cost
  without much quality.
- Latency is critical and the first pass is already good enough.

**Trade-offs.** Measurably better accuracy and compliance, at roughly two to
three times the cost and latency.

**Production checklist**
- [ ] The rubric is versioned and shared with the eval harness (G1).
- [ ] The critic can use a different model or provider, to reduce shared blind spots.
- [ ] Deterministic checks (schema, links, unit tests) run before the LLM critic.

**Examples across domains**
- *Business:* contract-clause drafting checked against the company's legal playbook.
- *Personal:* a cover letter checked against the job description.
- *Societal:* plain-language rewrites of public notices checked for readability and accuracy.
- *Environmental:* sustainability-report claims checked against source data to catch greenwashing.

**Variant: verifier-guided search.** When correctness can be checked by code
(tests pass, a query returns the same rows, a schema validates), replace the
LLM critic with a **deterministic verifier** and let the generator propose many
candidates. Code keeps the best verified ones and feeds the verifier's reasons
back to the generator until a budget is spent. The model never grades its own
work, so quality is as strong as the verifier, not the critic's judgement.

**In ADK.** ADK 2.x graph `Workflow`: the generator is a single-turn `Agent`
(`mode="single_turn"`, `output_schema`) and the critic or verifier is a function
node, with conditional edges back to the generator. In 1.x style:
`SequentialAgent(sub_agents=[generator, critic, reviser])` with `output_key`
passing drafts through state, or `after_model_callback` for lightweight checks.

**In this repo.** [llm-auditor](../../contrib/python/llm-auditor) (critic → reviser with search grounding), [code-security-fixer](../../contrib/python/code-security-fixer) (Bandit and exploit tests gate every patch), [evolutionary-llm-optimizer](../../contrib/python/evolutionary-llm-optimizer) (verifier-guided search over SQL rewrites), [genmedia-for-commerce](../../core/python/genmedia-for-commerce) (judge model checks product fidelity), [image-scoring](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/image-scoring)†.

**Related.** B5, B6, G1, F1.

---

## A5. Agentic RAG

> **Intent:** retrieval is a tool the agent uses on purpose: it rewrites
> queries, searches several sources, checks whether results are sufficient,
> and cites them.

**Problem.** Classic single-shot RAG (embed question → top-k → answer) fails on
multi-part questions, unclear wording, information spread over several
documents, and questions that need structured data as well as text.

**Structure**

```mermaid
flowchart LR
    Q([Question]) --> A{Agent}
    A -->|rewrite / decompose| S1[Vector search]
    A --> S2[Keyword / SQL / API]
    A --> S3[Web search]
    S1 & S2 & S3 --> A
    A -->|enough evidence?| Chk{Sufficient?}
    Chk -- no --> A
    Chk -- yes --> Ans([Answer + citations])
```

**How it works**
- The agent breaks the question into parts, picks sources per part, and can
  retrieve again.
- Answers must cite their sources. "I don't know" is a valid outcome.
- Access control is applied **at retrieval time**, using the user's identity
  (F2).

**Use when**
- Answers depend on private, large or frequently changing documents.
- Auditability matters: regulated advice, policy, medicine, law.

**Avoid when**
- The knowledge is small and stable; put it in the prompt or a cached context
  instead.
- The question needs live operational state; use tools and D3 rather than
  document search.

**Trade-offs.** More accurate and auditable than single-shot RAG, but slower and
costlier. Retrieval quality (chunking, metadata, freshness) sets the ceiling.

**Production checklist**
- [ ] The retrieval eval set measures recall@k and answer faithfulness separately.
- [ ] Document-level permissions are enforced in the retriever, not the prompt.
- [ ] Retrieved text is treated as untrusted data (F3).
- [ ] The freshness of the index is monitored; each answer shows source dates.

**Examples across domains**
- *Business:* sales engineer assistant across product docs, tickets and pricing.
- *Personal:* "ask my documents" over warranties, leases and medical letters.
- *Societal:* clinicians' guideline assistant with citations to protocols.
- *Environmental:* regulation navigator across permits, emissions rules and environmental impact studies.

**In ADK.** `VertexAiRagRetrieval` tool, search grounding tools, custom
retrieval functions, `MCPToolset` for enterprise sources.

**In this repo.** [rag-agent-search](../../core/python/rag-agent-search), [rag-vector-search](../../core/python/rag-vector-search) (with an ingestion pipeline), [multiformat-hybrid-rag](../../contrib/python/multiformat-hybrid-rag) (contextual chunking, hybrid semantic and keyword search), [high-volume-document-analyzer](../../contrib/python/high-volume-document-analyzer) (reads a large corpus in batches).

**Related.** A1, D4, F2, F3.
