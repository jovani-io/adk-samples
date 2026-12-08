# 8. Domain Playbooks

[← 7b. Production engineering](07b-production-patterns.md) · [Guide index](README.md) · Next: [9. Case study →](09-case-study-realtime-logistics.md)

Each playbook is a reference design: the job, the pattern stack, the
architecture, where people stay in control, the main risks, and how to measure
success. Use them as starting points and adjust with the method in
[chapter 1](01-choosing-patterns.md#16-a-step-by-step-design-method).

| # | Playbook | Domain | Core recipe |
| --- | --- | --- | --- |
| 8.1 | Accounts payable automation | Business | Document pipeline |
| 8.2 | Customer support | Business | Grounded assistant + hand-off |
| 8.3 | Supply-chain disruption response | Business | Operations copilot ([case study](09-case-study-realtime-logistics.md)) |
| 8.4 | Personal life-admin agent | Personal | Personal agent |
| 8.5 | Adaptive learning tutor | Personal / education | Real-time conversational |
| 8.6 | Public benefits navigator | Societal | Grounded assistant + durable case |
| 8.7 | Clinical documentation and care coordination | Societal / health | Document pipeline + propose–approve |
| 8.8 | Disaster response coordination | Societal | Blackboard + event-driven |
| 8.9 | Flood and wildfire early warning | Environmental | Autonomous monitor |
| 8.10 | Sustainability (ESG) reporting | Environmental / business | Research and synthesis + critic |
| 8.11 | Regenerative farming advisor | Environmental / personal | Ambient + personal agent |
| 8.12 | Scientific literature review | Research | Research and synthesis |
| 8.13 | Remote patient monitoring and care escalation | Societal / health | Operations copilot + escalation |
| 8.14 | Patient-facing symptom triage and care navigation | Societal / health | Grounded assistant + escalation |
| 8.15 | B2B outbound sales and lead pipeline | Business | Workflow with two AI steps + propose–approve |

---

## 8.1 Accounts payable automation (Business)

**Job story.** When supplier invoices arrive by email or portal, capture, check
and post them, so finance only handles exceptions.

**Pattern stack.** C2 (new invoice event) → B1 pipeline (extract → validate →
match → code → post) → B2 (parallel checks) → A4 (critic on extraction) → F5
(tolerances) → E1 (exceptions only) → E4 (expand auto-posting) → F6.

```mermaid
flowchart LR
    In[[Invoice received]] --> X[Extract fields<br/>small model]
    X --> V{Schema + checksum<br/>validation F5}
    V --> P2
    subgraph P2[Parallel checks B2]
        M[3-way match PO/receipt]
        D[Duplicate check]
        S[Supplier risk]
    end
    P2 --> G{Policy gate F5}
    G -- within tolerance --> Post[Auto-post]
    G -- exception --> Q[Approval queue E1<br/>with suggested fix]
```

| Action | Oversight |
| --- | --- |
| Extract and code an invoice | Autonomous, sampled (E2) |
| Post an invoice within tolerance | Autonomous (after the E4 ramp) |
| Post an exception, change supplier bank details | E1 + two-person rule |

**Key risks.** Invoice fraud (changed bank details), prompt injection in PDF
text (F3), duplicate payment. **KPIs.** Straight-through rate, exception
handling time, cost per invoice, duplicate or fraudulent payments prevented.

---

## 8.2 Customer support (Business)

**Job story.** When a customer contacts us on any channel, resolve the issue
with accurate, policy-compliant help, and hand over to a person seamlessly when
needed.

**Pattern stack.** C1/C3 → A2 router → B4 hand-off between specialists → A1
tools (orders, accounts) → A5 (policy and knowledge base) → D2 (customer
memory) → F1 + F5 (refund limits) → E3 escalation → G1/G2.

```mermaid
flowchart LR
    Ch([Chat / voice / email]) --> R{Router A2}
    R --> O[Orders agent]
    R --> B[Billing agent]
    R --> T[Tech support agent]
    O <-->|hand-off B4| B
    B <-->|hand-off| T
    O & B & T --> KB[(Knowledge A5)]
    O & B & T -->|refund / credit| PG{Policy gate F5}
    O & B & T -->|escalate E3| H([Human agent<br/>with summary])
```

**Key risks.** Wrong policy answers (mitigate with grounding and citations),
unauthorised refunds (F5), customers trapped with the bot (E3 always
reachable). **KPIs.** Resolution without human, CSAT, escalation quality,
policy-violation rate, cost per contact.

---

## 8.3 Supply-chain disruption response (Business)

See the full [case study](09-case-study-realtime-logistics.md) and the runnable
[realtime-logistics](../../contrib/python/realtime-logistics) recipe.
**Stack.** C2 + D3 + A1 + E1 + F5 + F6 + F7 + G5.

---

## 8.4 Personal life-admin agent (Personal)

**Job story.** When things land in my inbox and calendar, keep my commitments,
bills and plans in order, and only interrupt me for decisions.

**Pattern stack.** C1 (chat) + C4 (morning sweep) → B3 coordinator (email,
calendar, finance, travel specialists) → C6 MCP connectors → D2 memory (my
preferences) → F2 (read and draft rights only) → F3 (email content is
untrusted) → E1 (send, pay, book) → E4.

```mermaid
flowchart TB
    Sweep[C4 Morning sweep] --> C[Coordinator]
    Me([Me, chat]) --> C
    C --> E[Email agent<br/>read, draft]
    C --> Cal[Calendar agent]
    C --> F[Finance agent<br/>read-only]
    E & Cal & F --> MCP[MCP connectors C6]
    C --> Mem[(My preferences D2)]
    C --> Prop[Proposals: send, pay, book] --> Me
```

**Key risks.** Prompt injection through email (the main threat; use F3
quarantine extraction), privacy, mistaken payments. **KPIs.** Hours saved per
week, missed deadlines, proposals accepted unchanged, incidents.

---

## 8.5 Adaptive learning tutor (Personal / education)

**Job story.** When a learner practises, explain and question them at the
right level, remember their misconceptions, and keep teachers informed.

**Pattern stack.** C3 live voice/text → A1 (exercise and solver tools) → A4
critic (checks explanations for correctness) → D2 (learner model) → F1
(age-appropriate content) → E3 (escalate wellbeing concerns to an adult) →
C4 (weekly teacher digest).

**Design notes.** Use the Socratic approach in instructions (guide, don't
just answer). Check maths and code with tools, not the model. Store the learner
model as structured mastery estimates, not chat logs.
**Key risks.** Wrong explanations, over-reliance, child safety and data
protection. **KPIs.** Learning gains (pre/post), engagement, teacher-rated
helpfulness, safety incidents.

---

## 8.6 Public benefits navigator (Societal)

**Job story.** When a resident asks what support they are entitled to, explain
their options in plain language, help them apply, and track the application
until a decision is made.

**Pattern stack.** C1 (web, SMS, phone via C3) → A5 (legislation and
guidance, with citations) → F5 (eligibility rules as code: the agent explains,
the rules engine decides) → C5 durable application case → E1 (caseworker
decides) → E3 (vulnerable residents to a person) → F6 (explainable decisions)
→ accessibility and multilingual support.

```mermaid
flowchart LR
    R([Resident]) --> A[Navigator agent]
    A --> KB[(Guidance A5)]
    A --> Rules{Eligibility rules<br/>engine F5}
    A --> Case[Durable case C5<br/>docs, deadlines, reminders]
    Case --> CW([Caseworker decides E1])
    A -->|distress / complexity| Human([Advisor E3])
```

**Key risks.** Wrongly discouraging eligible people (measure false negatives),
bias, privacy, digital exclusion (offer phone and in-person routes).
**KPIs.** Take-up of entitlements, time to decision, error rate, satisfaction
across demographic groups.

---

## 8.7 Clinical documentation and care coordination (Societal / health)

**Job story.** When a clinician finishes a consultation, draft the note,
referrals and follow-up tasks for the clinician to review, so they spend more
time with patients.

**Pattern stack.** C3 (ambient transcription, with consent) → B1 (transcribe →
structure → code) → A5 (guidelines) → A4 critic (completeness and
contraindication checks with deterministic drug-interaction tools) → E1 (the
clinician signs everything) → F2 (record access as the clinician) → F6 → G1
with clinical reviewers.

**Design notes.** The agent **never** places orders by itself. Show the source
transcript span for each statement in the note. Use deterministic tools for
dosing and interactions.
**Key risks.** Wrong facts in the note, privacy, automation bias (clinicians
signing without reading). **KPIs.** Documentation time, note accuracy (audited),
clinician edits per note, patient safety events.

---

## 8.8 Disaster response coordination (Societal)

**Job story.** When a disaster unfolds, maintain one shared, current picture of
needs, resources and risks, and propose allocations to coordinators.

**Pattern stack.** C2 (social media, 911/112 logs, sensors, field reports) → B7
blackboard (common operating picture) → B2 specialists (triage, logistics,
shelters, communications) → B6 ensemble for verifying uncertain reports → E1
(coordinators allocate resources) → C7 (inter-agency agents) → F3 (rumours and
misinformation are untrusted) → F7.

```mermaid
flowchart TB
    Feeds[[Reports, sensors, social, field teams]] --> F[Filter + verify]
    F --> BB[(Common operating picture B7)]
    T[Triage agent] <--> BB
    L[Logistics agent] <--> BB
    S[Shelter agent] <--> BB
    Comms[Public comms agent] <--> BB
    BB --> Coord([Coordinators approve E1])
    BB <-->|A2A C7| Other[Other agencies' agents]
```

**Key risks.** Misinformation, overloaded people, connectivity loss (offline
fallback). **KPIs.** Time from report to response, unmet-needs backlog,
duplicate dispatches avoided.

---

## 8.9 Flood and wildfire early warning (Environmental)

**Job story.** When environmental conditions point to a rising hazard, detect
it early, assess who and what is exposed, and prepare warnings and response
actions for authorities.

**Pattern stack.** C4 + C2 (satellite hotspots, river gauges, weather models,
IoT sensors) → filter (thresholds, persistence checks) → D3 (hazard and
exposure state) → B2 (hazard, exposure, vulnerable-population analyses in
parallel) → B6 ensemble on uncertain detections → E1 (authority issues the
warning) → E2 (automatic pre-alerts to duty officers) → F7 (rate limits on
public alerts) → G5 (rules-based fallback thresholds).

```mermaid
flowchart LR
    Sat[[Satellite hotspots]] --> Filt
    Gauge[[River gauges / IoT]] --> Filt
    Wx[[Forecast models, polled]] --> Filt
    Filt[Threshold + persistence filter] --> WS[(Hazard + exposure state D3)]
    Filt -->|candidate event| P2[Parallel assessment B2]
    P2 --> Ens{Ensemble confidence B6}
    Ens -- high --> Draft[Draft warning + actions]
    Ens -- low --> Duty([Duty officer review E2])
    Draft --> Auth([Authority approves E1]) --> Pub[Public alert channels]
```

**Key risks.** False alarms wear down public trust; missed events cost lives;
the gap between data latency and warning time. **KPIs.** Lead time, false alarm
rate, detection rate, reach of warnings to the population at risk.

---

## 8.10 Sustainability (ESG) reporting (Environmental / business)

**Job story.** When the reporting cycle starts, gather emissions and
sustainability data from across the business, draft disclosures that comply
with the framework, and make every claim traceable to evidence.

**Pattern stack.** A3 planner (map the framework's requirements to data
sources) → B2 (collect by site and scope in parallel) → A5 (framework
standards) → B1 (calculate with deterministic emission-factor code, never the
LLM) → A4 critic (catch unsupported claims and greenwashing language) → F6
(evidence chain) → E1 (sustainability lead and auditor sign off).

**Key risks.** Calculation errors (keep maths in code), unsupported claims,
data gaps hidden by fluent prose (the critic flags them explicitly). **KPIs.**
Reporting cycle time, audit findings, share of claims linked to evidence.

---

## 8.11 Regenerative farming advisor (Environmental / personal)

**Job story.** When conditions on my farm change, tell me what to do this week
for yield and soil health, in my language, even with poor connectivity.

**Pattern stack.** C4 weekly sweep + C2 (sensor and weather alerts) → A1 (soil,
weather, market and pest tools) → A5 (agronomy guidance, local knowledge) →
D2 (field history) → A4 critic (check advice against local regulations and
safety of inputs) → channels such as SMS and voice (C3) → E1 for purchases.

**Design notes.** Make it work offline or over SMS; use units and crop names in
the local language; cite local extension services and escalate to them (E3).
**KPIs.** Adoption of advice, yield and soil-carbon indicators, input costs,
water use.

---

## 8.12 Scientific literature review (Research)

**Job story.** When a researcher poses a question, find, screen and synthesise
the relevant literature with transparent, reproducible methods.

**Pattern stack.** A3 planner (search strategy, inclusion criteria; researcher
approves via E1) → B2 parallel screening of abstracts → B6 double screening by
two models, with disagreements to a person → A5 full-text extraction with
citations → A4 critic (claims checked against sources) → D1 (PRISMA-style
counts in state) → F6 (reproducible log).

**KPIs.** Screening recall compared with human reviewers, time saved,
extraction accuracy, reproducibility.
**In this repo.** [academic-research](https://github.com/google/adk-recipes/tree/a9dc17718dc8aa2388a0c170263ef05d6e964147/python/agents/academic-research)†, [deep-search](../../core/python/deep-search).

---

## 8.13 Remote patient monitoring and care escalation (Societal / health)

**Job story.** When a patient with a long-term condition (heart failure, COPD,
diabetes, recovery after surgery) is monitored at home, spot worrying trends
early, check in with the patient, and bring the right clinician in at the
right time, so problems are caught before they become emergency admissions.

**Pattern stack.** C2 (readings from home devices and patient-reported
symptoms) → filter before the LLM (per-patient thresholds, trends over days,
missing readings) → D3 (patient state: latest readings, care plan,
medications, recent contacts) → F5 (red-flag rules in code) → A1 triage agent
with read-only tools → A5 (the care team's protocols, with citations) → C1 or
C3 (check-in with the patient by chat or voice) → E3 (escalation to the nurse
worklist) → E1 (clinicians decide every care-plan change) → F2
(patient-scoped access) → D2 (only with consent) → F6 → G1 (clinician-reviewed
evals) → G5 (rules still alert the nurse if the model is unavailable).

```mermaid
flowchart LR
    Dev[[Home devices<br/>weight, BP, SpO2, glucose]] --> Filt
    PRO[[Patient-reported<br/>symptoms]] --> Filt
    Filt[Per-patient thresholds<br/>trends, missing data] --> PS[(Patient state D3<br/>readings, care plan, meds)]
    Filt -->|red flag| Rule{Red-flag rules F5}
    Rule -->|urgent| Urg[Emergency advice to patient<br/>+ page on-call nurse]
    Filt -->|concerning trend| Ag[Triage agent A1<br/>protocols A5]
    Ag -->|read| PS
    Ag <-->|check-in questions| Pt([Patient])
    Ag -->|summary + suggested action| Q[Nurse worklist E3]
    Q --> Nurse([Nurse or clinician decides E1])
    Nurse -->|care-plan change| EHR[(Health record)]
```

| Action | Oversight |
| --- | --- |
| Remind the patient to take a reading, ask check-in questions from the care plan | Autonomous within the care plan, logged (F6) |
| Tell the patient to seek urgent or emergency care | Deterministic red-flag rules only (F5); the model can add urgency but never removes it |
| Add a patient to the nurse worklist with a summary | Autonomous; nurses review the list (E2) |
| Close an alert as "no action needed" | Nurse only |
| Change medication, dose, thresholds or the care plan | Clinician decides (E1); the agent prepares the summary and evidence |

**Design notes.**
- **Escalation is one-way.** The agent may escalate on its own, but only a
  person can de-escalate. A reassuring conversation never cancels a red flag.
- **Alert fatigue is the main failure mode.** Combine readings into one case
  per patient per day, remove duplicates, and rank the worklist by risk. This
  is the same filter-before-the-LLM idea as in C2.
- **Missing data is a signal.** No readings for two days triggers a check-in,
  not silence.
- **Thresholds belong to the care team.** They are set per patient, versioned
  and changed only by clinicians. Patient messages are clinically important
  but untrusted for tool use (F3), so free text can't change thresholds.
- **Always a route to a person.** Every message includes how to reach the care
  team, in plain language and the patient's language, with accessible formats
  for people who can't use the app (E3).
- **Regulation comes first.** In many jurisdictions, software that triages
  patients or recommends clinical action is regulated as a medical device.
  Involve clinical safety, privacy and regulatory leads before design is
  fixed, and keep data in the required region.

**Key risks.** Missed deterioration; false reassurance; alert fatigue; device
errors (for example, pulse oximeters can be less accurate on darker skin);
automation bias; privacy breaches; widening inequity for patients without
devices, connectivity or digital skills.
**KPIs.** Time from a concerning reading to clinician review; emergency
admissions and 30-day readmissions; alerts per nurse per day and the share
that led to action; patients still taking readings after 90 days; patient
experience; every outcome measured per subgroup (age, ethnicity, language).
**In this repo.** [realtime-logistics](../../contrib/python/realtime-logistics) (the same event → filter → live state → propose–approve skeleton), [ambient-expense-agent](../../core/python/ambient-expense-agent) (a workflow that pauses for a reviewer), [adk-voice-agent](../../core/python/adk-voice-agent) (voice check-ins), [cross-session-memory](../../core/python/cross-session-memory) (memory across conversations).

---

## 8.14 Patient-facing symptom triage and care navigation (Societal / health)

**Job story.** When someone feels unwell and isn't sure what to do, ask the
right questions, direct them to the right level of care (emergency, urgent,
a routine appointment, a pharmacist or self-care), and hand over a clear
summary, so they get timely care and services aren't overloaded.

**Pattern stack.** C1 or C3 (chat or voice) → F5 emergency screen on every
message → A1 triage agent that asks, clarifies and extracts → D1 (structured
symptoms in state) → F5 (a validated triage protocol sets the care level) →
A5 (approved patient content, with sources) → F1 (no diagnosis, no
prescribing) → E3 (nurse line for uncertainty, distress or anything out of
scope) → A4 (summary checked against the conversation) → F2 (record access
only after an identity check) → F3 → F6 → G1 (clinician-reviewed evals).

```mermaid
flowchart LR
    Pt([Patient<br/>chat or voice]) --> Scr{Emergency screen F5<br/>every message}
    Scr -->|red flag| Em[Call emergency services now]
    Scr -->|no red flags| Ag[Triage agent A1<br/>asks, clarifies, extracts]
    Ag <-->|questions| Pt
    Ag -->|structured symptoms D1| Proto{Validated triage<br/>protocol F5}
    Proto --> Disp[Care level +<br/>what to do if worse]
    Disp -->|urgent or routine| Book[Offer appointment<br/>or nurse call-back]
    Disp -->|self-care| Info[Approved self-care<br/>content A5]
    Ag -->|unsure, distress,<br/>out of scope| Nurse([Nurse line E3])
    Book --> Sum[Summary for clinician<br/>checked by A4]
```

| Action | Oversight |
| --- | --- |
| Ask questions, explain the next step | Autonomous, using approved content only (A5, F1) |
| Advise calling emergency services | Deterministic emergency screen on every message (F5); the model can trigger it but never overrule it |
| Choose the care level | The validated protocol, from the structured answers (F5); the model never assigns a lower level |
| Book an appointment or call-back | Autonomous after the patient confirms; logged (F6) |
| Diagnose, prescribe, or advise stopping a medicine | Never; hand over to a clinician (E3) |

**Design notes.**
- **The model talks, the protocol decides.** The model makes the conversation
  natural and turns free text into structured answers; a clinically validated
  protocol in code chooses the care level. When answers are unclear, choose
  the higher level.
- **Screen every message, not just the first.** Emergency symptoms often come
  up halfway through ("…and now my arm feels numb"). The screen runs on each
  turn, before the model.
- **Always say what to do if things get worse.** Every outcome includes
  safety-netting advice: which symptoms mean "seek help now", and how.
- **No dead ends.** A person is always one step away, and the hand-over
  carries the summary so the patient doesn't have to repeat themselves (E3).
- **Patients can't talk the agent down.** Requests such as "just tell me it's
  fine" or pasted text with instructions are treated as data (F3). Nothing in
  the conversation lowers the protocol's care level.
- **Different people, different protocols.** Children, pregnancy and people
  answering for someone else (parents, carers) follow their own question sets.
  Support plain language, other languages and voice.
- **Identity is optional for advice, required for records.** Anyone can get
  triage advice; reading the health record or booking needs an identity check,
  and access is scoped to that patient (F2).
- **Regulation comes first.** As in 8.13, triage software is often regulated as
  a medical device. It needs a clinical safety case and testing against
  clinician triage before launch. For patients already enrolled in home
  monitoring, see 8.13.

**Key risks.** Under-triage (sending someone who needs urgent care to
self-care) is the most serious; over-triage that overloads emergency
departments; invented medical advice; bias across groups (for example,
heart-attack symptoms that present differently in women); privacy breaches.
**KPIs.** Under-triage and over-triage rates against clinician review;
share of conversations completed versus handed over; time to appropriate
care; low-urgency emergency-department visits; patient understanding of the
advice; every measure reported per subgroup (age, sex, language).
**In this repo.** [safety-plugins](../../core/python/safety-plugins) (guardrails before and after the model), [rag-agent-search](../../core/python/rag-agent-search) (answers grounded in approved content), [adk-voice-agent](../../core/python/adk-voice-agent) (voice conversations), [staged-ui-widgets](../../contrib/python/staged-ui-widgets) (showing care options and appointment slots as widgets, E5).

---

## 8.15 B2B outbound sales and lead pipeline (Business)

**Job story.** When a team sells high-value, project-based services to
organisations, find the right prospects, start conversations with polite,
limited outreach, and hand every interested lead to a person quickly, so
people spend their time on consultations and quotes, not cold email.

**Pattern stack.** The pipeline is a **workflow** (B1) with two small AI steps;
people run the later stages. C4 (daily batch of eligible leads) → B1 (select →
draft → gate → send) → A5 (approved messaging only) → A4 with deterministic
checks (opt-out line, no price) → F5 (send rules in code) → D3 (re-read the
lead's live status before every send) → E1 for the first batches, then E4
(spot checks, E2) → C2 (replies, bounces and form events) with a filter before
the model → A2 (reply classifier) → E3 (point person) → F7 (send caps,
breakers, kill switch) → F6 → G1 → G6 (dry run first).

```mermaid
flowchart LR
    Cron[[Daily schedule C4]] --> Sel[Select due cold leads<br/>from the leads list D3]
    Sel --> Dr[Draft email<br/>approved messaging A5]
    Dr --> Chk{Gate in code F5<br/>cold, not suppressed,<br/>under 3 emails,<br/>opt-out line, no price}
    Chk -- fail --> Skip[Skip + log F6]
    Chk -- pass, early batches --> Appr([Team approves E1])
    Chk -- pass, trusted --> Send
    Appr --> Send[Re-check live status D3,<br/>then send, within caps F7]
    Inbox[[Replies, bounces,<br/>opt-outs C2]] --> Rule{Opt-out rules first,<br/>then classifier A2}
    Rule -- opt-out --> Sup[(Suppression list)]
    Rule -- interested --> Pp([Point person within 24 h E3])
    Rule -- unclear --> Pp
    Rule -- out of office --> Pause[Pause sequence]
    Rule -- bounce --> Stop[Stop + mark invalid]
```

**Stage state machine.** The dashboard owns the stage; the AI steps only
propose changes to it. Only the transitions marked "automatic" happen without a
person.

```mermaid
stateDiagram-v2
    [*] --> Prospect: added to the list
    Prospect --> Queued: contact details complete (automatic)
    Queued --> Contacted: gate passed, email sent (automatic)
    Contacted --> Contacted: follow-up, up to 3 emails (automatic)
    Contacted --> Paused: out-of-office (automatic)
    Paused --> Contacted: return date passed (automatic)
    Contacted --> Replied: reply classified as interested (automatic stop, person confirms)
    Contacted --> OptedOut: opt-out (automatic, permanent)
    Contacted --> Invalid: bounce (automatic)
    Contacted --> Nurture: no reply after 3 emails (automatic)
    Replied --> RFI: prospect agrees to share requirements (person confirms)
    RFI --> Consultation: RFI complete
    Consultation --> Quote: scope confirmed
    Consultation --> Nurture: project 6+ months away
    Quote --> Agreement: quote accepted
    Quote --> Nurture: no decision at expiry
    Agreement --> Won: signed
    Replied --> Lost: not interested (person records reason)
    Consultation --> Lost
    Quote --> Lost
    Nurture --> Queued: re-contact after 90 days (automatic)
    OptedOut --> [*]
    Won --> [*]
    Lost --> [*]
```

| Action | Oversight |
| --- | --- |
| Draft an email | Autonomous; nothing leaves without passing the gate |
| Send the first batches | E1: the team approves each email |
| Send later batches | Autonomous within caps, with sampled review (E4, E2) |
| Honour an opt-out | Automatic and immediate; code only, permanent (F5) |
| Stop the sequence on a reply | Automatic; a person decides what the reply means |
| Send the RFI | E1 at first; automatic only once classifier agreement with people is proven (E4) |
| Quote, price, agreement | People only; the agent may prepare a draft for approval (E1) |

**Design notes.**
- **The model drafts and classifies; code decides.** Limits, status checks and
  opt-outs live in code (F5), not in the prompt.
- **Re-check before sending (D3).** A lead may have replied, opted out or
  turned warm since the draft was written. Deduplicate by organisation and
  domain, so a colleague of a warm contact never gets a cold email.
- **Opt-out is the safest path, so make it the most reliable one.** Run keyword
  rules before any model, cover variants ("stop", "remove me", a forwarded
  reply), keep one global suppression list, and stop whenever unsure.
- **Replies and scraped lead data are untrusted (F3).** The classifier and the
  drafter have no tools beyond proposing; sending happens only through the gate.
- **Protect the sending domain (F7).** Use a dedicated outreach subdomain, ramp
  volume slowly, cap daily sends, and trip a breaker when bounces or complaints
  spike.
- **Don't let handoffs fall through (E3).** Alert the point person on a reply
  and escalate if the response SLA is missed.
- **Business contacts only, with a lawful basis.** Record where each contact
  came from, and have whoever owns compliance confirm the rules for the regions
  you contact.

**Key risks.** Emailing a warm or ongoing lead as if cold; ignored opt-outs;
damage to the sending domain's reputation; off-brand or inaccurate claims;
prompt injection in replies; poor data quality in the leads list.
**KPIs.** Reply rate and positive-reply rate; opt-out and bounce rate; time from
positive reply to first human response; share of drafts edited or rejected;
leads per stage and conversion between stages; cost per qualified lead.
**In this repo.** [ambient-expense-agent](../../core/python/ambient-expense-agent) (event → workflow → human approval), [code-security-fixer](../../contrib/python/code-security-fixer) (the model proposes, code checks), [realtime-logistics](../../contrib/python/realtime-logistics) (filter before the model, re-validate at execution).
