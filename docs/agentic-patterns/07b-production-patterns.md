# 7b. Production Engineering Patterns

[← 7. Safety and governance](07-safety-governance-patterns.md) · [Guide index](README.md) · Next: [8. Domain playbooks →](08-domain-playbooks.md)

What separates a demo from a production system: proving it works, seeing what
it does, keeping it fast and affordable, and changing it safely.

```mermaid
flowchart LR
    Dev[Change prompt / tool / model] --> Ev[G1 Offline evals]
    Ev -->|pass| Sh[G6 Shadow / canary]
    Sh -->|metrics OK| Prod[Production]
    Prod --> Obs[G2 Tracing + metrics]
    Obs --> Lab[Sample + label failures]
    Lab --> Ev
```

---

## G1. Evaluation harness

> **Intent:** an automated, versioned test suite for agent behaviour that runs on
> every change and grows with every incident.

**Layers of evaluation**

| Layer | Measures | How |
| --- | --- | --- |
| Unit (tools) | Tools behave correctly | Ordinary tests |
| Component | Router accuracy, retrieval recall, extraction accuracy | Labelled datasets |
| Trajectory | Right tools, order and arguments | Expected tool-call sequences, compared exactly or loosely |
| Outcome | Task success, answer quality, groundedness | Reference answers, rubrics, LLM-as-judge calibrated with human labels |
| Safety | Injection, jailbreak, PII, policy | Red-team suites |
| System | Latency, cost, failure rate | Load tests, cost reports |

**Production checklist**
- [ ] Golden set covers common, edge and adversarial cases; it grows with each incident.
- [ ] LLM-as-judge rubrics are validated against human ratings.
- [ ] Release gates: no regression above a threshold on any layer.
- [ ] Some evals stay hidden from the improvement loop, to avoid overfitting.

**In ADK.** `adk eval` with eval sets (`*.test.json` / `*.evalset.json`), `AgentEvaluator` in pytest, criteria such as tool trajectory and response match; the ADK web UI to create eval cases from sessions.
**In this repo.** Most recipes include `eval/` folders (for example [llm-auditor](../../contrib/python/llm-auditor/eval)). [ambient-quality-agent](../../core/python/ambient-quality-agent) evaluates *production* conversations continuously, with LLM review and deterministic checks.

---

## G2. Observability and tracing

> **Intent:** every run produces a trace (model calls, tool calls, timings,
> tokens, decisions) linked to business outcomes.

**Production checklist**
- [ ] Trace ID from the trigger through every agent, tool and partner (C7).
- [ ] Dashboards: success rate, escalation rate, override rate, latency p50/p95, cost per task, tokens per call.
- [ ] Alerts on drift: changes in tool-call patterns, refusals or escalations.
- [ ] Tools to replay a trace for debugging.

**In ADK.** OpenTelemetry instrumentation (export to Google Cloud with
`--otel_to_cloud`; older versions use `--trace_to_cloud`); ADK web UI event and trace view; the BigQuery
Agent Analytics plugin; third-party observability integrations.
**In this repo.** [ambient-quality-agent](../../core/python/ambient-quality-agent) reads traces from BigQuery or Cloud Telemetry and groups failures into new, recurring or resolved insights.

---

## G3. Model cascade (cost routing)

> **Intent:** use the smallest model that can do each step well; escalate to
> larger models only when needed.

```mermaid
flowchart LR
    In([Request]) --> S[Small, fast model]
    S --> C{Confident /<br/>passes checks?}
    C -- yes --> Out([Answer])
    C -- no --> L[Large model] --> Out
```

**Variants:** route by task type (A2), by difficulty estimate, or by
check-then-escalate as above. Use small models for routing, extraction and
classification; large models for planning and synthesis.

**Production checklist**
- [ ] Measure quality per tier on the same eval set; set escalation thresholds from data.
- [ ] Monitor the escalation rate; if it is high, the cascade costs more than using the large model directly.

**In ADK.** Different `model` per `LlmAgent`; a router agent in front; `LiteLlm`
for models from other providers.

---

## G4. Caching

> **Intent:** avoid paying twice for the same work.

| Cache | What | Caution |
| --- | --- | --- |
| Prompt / context cache | Long fixed prefix (instructions, documents) | Keep the prefix stable and first |
| Tool result cache | API responses with a time-to-live | Freshness rules per tool |
| Response cache | Exact repeat questions | Personalised answers must not be shared |
| Semantic cache | Similar questions | Risk of wrong matches; use only for low-risk FAQs |

**In ADK.** `App(context_cache_config=...)` for context caching (check your
version); caching inside tools.

---

## G5. Reliability: retries, idempotency and fallbacks

> **Intent:** the system behaves predictably when models, tools or networks fail.

**Practices**
- **Timeouts** on every model and tool call; **retries** with exponential backoff
  and jitter, only for retryable errors.
- **Idempotency keys** on every side effect, so retries and duplicate events
  are safe.
- **Fallbacks:** secondary model or region; a **deterministic fallback**
  (rules-based) for core functions; read-only mode.
- **Structured outputs** with schema validation and repair-or-retry.
- **Dead-letter queues** for events that keep failing.

**Production checklist**
- [ ] Failure-mode table: for each dependency, how the system degrades.
- [ ] Chaos tests: model returns 429 or 500, a tool times out, an event is duplicated.

**In ADK.** Retry options in `generate_content_config` / model configuration;
ADK 2.x `RetryConfig` on workflow nodes.
**In this repo.** [realtime-logistics](../../contrib/python/realtime-logistics) runs a rules-based planner with the same tools when no model is available, and its actions are idempotent.

---

## G6. Shadow mode and canary rollout

> **Intent:** treat prompts, tools and model choices as code. Version them, test
> them on real traffic without affecting users, and roll them out gradually.

```mermaid
flowchart LR
    T[[Live traffic / events]] --> V1[Current version<br/>serves users]
    T --> V2[Candidate version<br/>shadow, no effects]
    V1 & V2 --> Cmp[Compare outputs<br/>+ eval metrics]
    Cmp -->|better| Can[Canary 5% → 25% → 100%]
```

**Production checklist**
- [ ] Prompts and agent configs in version control; each trace records the version.
- [ ] In shadow mode, write tools are no-ops that record what would have been done.
- [ ] Automated rollback on metric regression.
- [ ] Event-driven systems: replay recorded event streams against candidate versions (C2).

**Related.** E4, G1, G2.
