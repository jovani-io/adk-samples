# Agentic Architecture Patterns: A Guidebook for Solution Designers

**Author:** Jovani ([jovani-io](https://github.com/jovani-io))

**Version:** 1.1.1 · [Changelog](CHANGELOG.md) · Reviewed 2026-12-08 against ADK 2.16 and
[adk-recipes](https://github.com/google/adk-recipes) commit `c003b3c4`

This guidebook is for architects and solution designers who need to decide **how
to structure an AI agent system**, not just which model to call. It covers
production systems in business, personal, societal, environmental and other
settings.

It catalogs proven patterns, explains when each one fits and when it doesn't,
and shows how to combine them into production-grade designs. Each pattern maps
to [Agent Development Kit (ADK)](https://google.github.io/adk-docs/) primitives
and, where possible, to a runnable recipe in this repository.

> **The core idea:** most agentic systems fail because of architecture
> (unclear autonomy boundaries, unfiltered triggers, missing approval points,
> no evaluation), not because the model is weak. Pick the *least* autonomy
> that solves the problem, then add structure where risk is highest.

## How to use this guide

| If you want to… | Start here |
| --- | --- |
| Understand the building blocks and vocabulary | [0. Foundations](00-foundations.md) |
| Choose patterns for a new use case | [1. Choosing patterns](01-choosing-patterns.md) |
| Look up a specific pattern | The catalog, chapters 2–7 (index below) |
| See complete designs for a domain | [8. Domain playbooks](08-domain-playbooks.md) |
| See every layer in running code | [9. Case study: real-time logistics](09-case-study-realtime-logistics.md) |
| Review a design before build or launch | [10. Design review checklist and templates](10-design-review.md) |
| See what changed since you last read it | [Changelog](CHANGELOG.md) |

## Pattern catalog

Every pattern uses the same card layout: **intent, problem, structure, how it
works, use when, avoid when, trade-offs, production checklist, examples across
domains, ADK mapping, recipes in this repo, related patterns.**

### [2. Single-agent and reasoning patterns](02-reasoning-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| A1 | Tool-using agent (ReAct) | One model reasons in a loop and acts through tools |
| A2 | Router | Classify the request, then send it to the right specialist or workflow |
| A3 | Planner–executor | Make an explicit plan first, then execute and re-plan |
| A4 | Generator–critic (reflection) | A second pass critiques and improves the first |
| A5 | Agentic RAG | Retrieval is a tool the agent uses iteratively, with citations |

### [3. Multi-agent orchestration patterns](03-orchestration-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| B1 | Sequential pipeline | Fixed chain of steps, each feeding the next |
| B2 | Parallel fan-out / gather | Independent work in parallel, then merge |
| B3 | Coordinator (supervisor) | A lead agent delegates to specialist agents |
| B4 | Hand-off | Ownership of the conversation moves between peer agents |
| B5 | Iterative refinement loop | Repeat generate–evaluate until good enough or out of budget |
| B6 | Debate / ensemble | Several independent answers, then adjudicate |
| B7 | Blackboard | Agents collaborate through a shared, structured workspace |

### [4. Runtime and integration patterns](04-runtime-integration-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| C1 | Agent as a service | Synchronous request–response behind an API |
| C2 | Event-driven agent | Events trigger the agent; a filter sits before the LLM |
| C3 | Live streaming agent | Bidirectional, interruptible audio/video/text sessions |
| C4 | Ambient (scheduled) agent | Runs on a schedule or watch condition, unprompted |
| C5 | Durable long-running agent | Survives restarts; waits hours or days for events or people |
| C6 | Tool gateway (MCP) | Tools exposed through a standard, governed protocol |
| C7 | Agent-to-agent interop (A2A) | Agents across teams or orgs collaborate as services |
| C8 | Computer-use agent | Operates software through its UI when no API exists |

### [5. Memory, knowledge and context patterns](05-memory-context-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| D1 | Structured session state | Pass data between steps as typed state, not chat history |
| D2 | Long-term memory | Remember users, episodes and learned procedures across sessions |
| D3 | World-state snapshot | Events are triggers; a live state store is the truth |
| D4 | Context engineering | Curate exactly what enters the context window, and when |
| D5 | Skills (progressive disclosure) | Package procedures as skills and load them only when needed |

### [6. Human–AI collaboration patterns](06-human-collaboration-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| E1 | Propose–approve (human in the loop) | Agent proposes; a person approves consequential actions |
| E2 | Human on the loop | Agent acts; people monitor and can override |
| E3 | Escalation to human | Agent recognises its limits and hands over with context |
| E4 | Progressive autonomy | Autonomy is earned step by step, with evidence |
| E5 | Staged generative UI | Answer with structured widgets, staged and emitted once per turn |

### [7. Safety, security and governance patterns](07-safety-governance-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| F1 | Layered guardrails | Checks before the model, after the model and around tools |
| F2 | Least-privilege tools and identity | Agents act with the narrowest, user-scoped permissions |
| F3 | Untrusted-data isolation | Content the agent reads can never become instructions |
| F4 | Sandboxed execution | Generated code and browsing run in disposable isolation |
| F5 | Deterministic policy gates | Hard rules live in code, not in prompts |
| F6 | Audit trail | Every decision is reconstructable after the fact |
| F7 | Circuit breakers and budgets | Bound cost, rate, blast radius; keep a kill switch |

Production engineering patterns (evaluation, observability, model cascades,
caching, reliability, staged rollout) are in
[7b. Production engineering patterns](07b-production-patterns.md) (G1–G6).

## Recipes in this repository by pattern

| Recipe | Primary patterns |
| --- | --- |
| [realtime-logistics](../../contrib/python/realtime-logistics) | C2 event-driven, D3 world state, E1 propose–approve, F6 audit, G5 deterministic fallback |
| [llm-auditor](../../contrib/python/llm-auditor) | B1 sequential, A4 generator–critic |
| [deep-search](../../core/python/deep-search) | A3 planner–executor, E1 plan approval, B5 loop |
| [rag-agent-search](../../core/python/rag-agent-search) | A5 agentic RAG |
| [safety-plugins](../../core/python/safety-plugins) | F1 layered guardrails (plugins, LLM-as-judge, Model Armor) |
| [adk-voice-agent](../../core/python/adk-voice-agent) | C3 live streaming |
| [financial-advisor](../../contrib/python/financial-advisor) | B3 coordinator with agents as tools |
| [ambient-expense-agent](../../core/python/ambient-expense-agent) | C2 event-driven (Pub/Sub), E1 approval above a threshold, F5 policy gate |
| [small-business-loan-agent](../../contrib/python/small-business-loan-agent) | B3 coordinator, E1 approval with pause and resume |
| [cross-session-memory](../../core/python/cross-session-memory) | D2 long-term memory (Memory Bank) |
| [oauth-user-consent-flow](../../core/python/oauth-user-consent-flow) | F2 user-scoped identity (OAuth on behalf of the user) |
| [code-security-fixer](../../contrib/python/code-security-fixer) | A4 generator with a deterministic validator, B5 loop on a graph `Workflow`, F4 sandboxed checks |
| [evolutionary-llm-optimizer](../../contrib/python/evolutionary-llm-optimizer) | A4 verifier-guided search, B5 loop, F7 evaluation budget |
| [agent-skills-tutorial](../../contrib/python/agent-skills-tutorial) | D5 skills with progressive disclosure |
| [staged-ui-widgets](../../contrib/python/staged-ui-widgets) | E5 staged generative UI (A2UI) |
| [long-horizon-harness](../../core/python/long-horizon-harness) | C5 durable agent, D2 self-improving memory, D4 compaction, D5 skills, F4 per-user sandbox, F7 halts, C7 A2A |
| [ambient-quality-agent](../../core/python/ambient-quality-agent) | C4 ambient agent, G1 production evaluation, G2 observability |
| [rag-vector-search](../../core/python/rag-vector-search), [multiformat-hybrid-rag](../../contrib/python/multiformat-hybrid-rag), [high-volume-document-analyzer](../../contrib/python/high-volume-document-analyzer) | A5 agentic RAG (ingestion pipelines, hybrid search, batched reading) |
| [brand-search-optimization](../../contrib/python/brand-search-optimization) | C8 computer use, B3 coordinator |
| [genmedia-for-commerce](../../core/python/genmedia-for-commerce) | A4 judge model checks output fidelity, E1 confirm before generating |

### Retired recipes (†)

These recipes were removed from the upstream repository. Links marked † point to their last upstream version. They still illustrate the pattern well, but are no longer maintained.

| Recipe | Primary patterns |
| --- | --- |
| [image-scoring](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/image-scoring)† | B5 refinement loop, A4 critic |
| [blog-writer](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/blog-writer)† | B5 refinement loop, B3 coordinator |
| [machine-learning-engineering](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/machine-learning-engineering)† | B2 parallel, B5 loop, B1 sequential at scale |
| [travel-concierge](https://github.com/google/adk-recipes/tree/0521e23a290f21e00c52129a7863965a676e3f95/python/agents/travel-concierge)† | B3 coordinator, B4 hand-off, D1 state, C6 MCP |
| [data-science](https://github.com/google/adk-recipes/tree/b1910c646c3b12d6ad02ab2b0b506af31dc89ab4/python/agents/data-science)† | B3 coordinator, F4 sandboxed code execution |
| [customer-service](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/customer-service)† | A1 tool-using agent, F1 callbacks |
| [camel](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/camel)† | F3 untrusted-data isolation |
| [software-bug-assistant](https://github.com/google/adk-recipes/tree/3ec2724c2a42cf77d8605a2dec456c15c39d8f67/python/agents/software-bug-assistant)† | C6 tool gateway (MCP) |
| [incident-management](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/incident-management)† | F2 identity propagation |
| [order-processing](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/order-processing)† | E1 approval above a threshold, F5 policy gate |
| [google-trends-agent](https://github.com/google/adk-recipes/tree/7d187b6f97522915a153b1cdc30a8f4a164c7b5a/python/agents/google-trends-agent)† | B1 sequential pipeline |
| [academic-research](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/academic-research)†, [marketing-agency](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/marketing-agency)† | B3 coordinator with agents as tools |

## Conventions

- **Agent** means an LLM-driven component that chooses its own next step.
  **Workflow** means code-defined control flow. Most production systems are
  workflows containing a few agents.
- Diagrams use Mermaid and render on GitHub.
- Where a pattern is code-defined flow, the "In ADK" notes name the ADK 2.x
  graph `Workflow` first: plain functions and single-turn `Agent`s as nodes,
  `edges=[...]` with conditional routes, `RequestInput` to pause for a person,
  joins and retries. This is how the newer recipes in this repo are built. The
  1.x names (`LlmAgent`, `SequentialAgent`, `LoopAgent`, `AgentTool`, …) are
  still available in 2.x. Check the
  [ADK docs](https://google.github.io/adk-docs/) for the version you use.
- Examples span four domain lenses: **Business**, **Personal**, **Societal**
  (public sector, health, education, civic) and **Environmental** (climate,
  energy, nature).

## Versioning

The guide uses semantic versions (`MAJOR.MINOR.PATCH`). Every release is an
entry in the [changelog](CHANGELOG.md), and the version above must match the
newest entry.

| Bump | When | Examples |
| --- | --- | --- |
| **MAJOR** | A pattern is removed, renamed or renumbered, or the card layout changes in a way that breaks references | Merging two patterns; moving B5 to a different family |
| **MINOR** | A new pattern or playbook, or a substantive change to an existing one's guidance | Adding D5; adding playbook 8.15; changing a pattern's checklist |
| **PATCH** | Corrections and upkeep that don't change guidance | Fixing a link, wording or a diagram; updating example recipes; adding process notes |

**Stable identifiers.** Pattern IDs (A1, B3, …) and playbook numbers (8.1, …)
are never reused. A retired pattern keeps its ID in the changelog, so a
reference such as "use C2 here" stays meaningful in old design documents.

**Release steps**
1. Add a changelog entry above the newest one, dated, with the sections that
   apply (Added, Changed, Fixed, Removed).
2. Update the **Version** line at the top of this page, including the review
   date, the ADK version and the adk-recipes commit you checked against.
3. Check that links resolve and diagrams render.

**Reviewing against upstream.** When `google/adk-recipes` or ADK changes,
re-check the "In this repo" and "In ADK" notes against the new state: links to
moved or retired recipes, new recipes that show a pattern, and renamed ADK
primitives. Record the review in the version line even if nothing changed.
