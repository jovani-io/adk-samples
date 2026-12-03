# Agentic Architecture Patterns: A Guidebook for Solution Designers

This guidebook is for architects and solution designers who need to decide **how
to structure an AI agent system**, not just which model to call. It covers
production systems in business, personal, societal, environmental and other
settings.

It catalogs proven patterns, explains when each one fits and when it doesn't,
and shows how to combine them into production-grade designs. Each pattern maps
to [Agent Development Kit (ADK)](https://google.github.io/adk-docs/) primitives
and, where possible, to a runnable sample in this repository.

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

## Pattern catalog

Every pattern uses the same card layout: **intent, problem, structure, how it
works, use when, avoid when, trade-offs, production checklist, examples across
domains, ADK mapping, samples in this repo, related patterns.**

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

### [6. Human–AI collaboration patterns](06-human-collaboration-patterns.md)
| ID | Pattern | One-line intent |
| --- | --- | --- |
| E1 | Propose–approve (human in the loop) | Agent proposes; a person approves consequential actions |
| E2 | Human on the loop | Agent acts; people monitor and can override |
| E3 | Escalation to human | Agent recognises its limits and hands over with context |
| E4 | Progressive autonomy | Autonomy is earned step by step, with evidence |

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

## Samples in this repository by pattern

| Sample | Primary patterns |
| --- | --- |
| [realtime-logistics](../../python/agents/realtime-logistics) | C2 event-driven, D3 world state, E1 propose–approve, F6 audit, G5 deterministic fallback |
| [llm-auditor](../../python/agents/llm-auditor) | B1 sequential, A4 generator–critic |
| [image-scoring](../../python/agents/image-scoring) | B5 refinement loop, A4 critic |
| [blog-writer](../../python/agents/blog-writer) | B5 refinement loop, B3 coordinator |
| [gemini-fullstack](../../python/agents/gemini-fullstack) | A3 planner–executor, E1 plan approval, B5 loop |
| [machine-learning-engineering](../../python/agents/machine-learning-engineering) | B2 parallel, B5 loop, B1 sequential at scale |
| [travel-concierge](../../python/agents/travel-concierge) | B3 coordinator, B4 hand-off, D1 state, C6 MCP |
| [data-science](../../python/agents/data-science) | B3 coordinator, F4 sandboxed code execution |
| [academic-research](../../python/agents/academic-research), [financial-advisor](../../python/agents/financial-advisor), [marketing-agency](../../python/agents/marketing-agency) | B3 coordinator with agents as tools |
| [customer-service](../../python/agents/customer-service) | A1 tool-using agent, F1 callbacks |
| [RAG](../../python/agents/RAG) | A5 agentic RAG |
| [safety-plugins](../../python/agents/safety-plugins) | F1 layered guardrails (plugins, LLM-as-judge, Model Armor) |
| [camel](../../python/agents/camel) | F3 untrusted-data isolation |
| [software-bug-assistant](../../python/agents/software-bug-assistant) | C6 tool gateway (MCP) |
| [incident-management](../../python/agents/incident-management) | F2 identity propagation |
| [order-processing](../../python/agents/order-processing) | E1 approval above a threshold, F5 policy gate |
| [realtime-conversational-agent](../../python/agents/realtime-conversational-agent) | C3 live streaming |
| [google-trends-agent](../../python/agents/google-trends-agent) | B1 sequential pipeline |

## Conventions

- **Agent** means an LLM-driven component that chooses its own next step.
  **Workflow** means code-defined control flow. Most production systems are
  workflows containing a few agents.
- Diagrams use Mermaid and render on GitHub.
- ADK names (`LlmAgent`, `SequentialAgent`, `LoopAgent`, `AgentTool`, …) are
  from ADK 1.x and are still available in 2.x. ADK 2.x adds a graph-based
  `Workflow` (nodes, edges, joins, retries) that can express several
  orchestration patterns explicitly. Check the
  [ADK docs](https://google.github.io/adk-docs/) for the version you use.
- Examples span four domain lenses: **Business**, **Personal**, **Societal**
  (public sector, health, education, civic) and **Environmental** (climate,
  energy, nature).
