# Changelog

All notable changes to this guidebook are recorded here. The current version
is in the [guide index](README.md). The format follows
[Keep a Changelog](https://keepachangelog.com/), and the version numbers follow
the policy in [Versioning](README.md#versioning).

## [1.1.1] - 2026-12-09

### Added
- Versioning: a version line and "Versioning" section in the guide index, this
  changelog, and a "reviewed against" record.
- The web edition shows the guide version and links to this changelog.

## [1.1.0] - 2026-12-08

### Added
- Playbook **8.15 B2B outbound sales and lead pipeline**: a workflow with two
  small AI steps (drafting and reply classification), send rules in code, human
  approval for early batches, and a stage state machine for a dashboard.

## [1.0.0] - 2026-12-05

First release in `main`. Contents:

- **43 patterns in 7 families.** A: reasoning (A1–A5), B: orchestration
  (B1–B7), C: runtime and integration (C1–C8), D: memory and context (D1–D5),
  E: human collaboration (E1–E5), F: safety and governance (F1–F7),
  G: production engineering (G1–G6).
- **14 domain playbooks** (8.1–8.14), including two health playbooks: 8.13
  remote patient monitoring and 8.14 patient-facing symptom triage.
- A case study built on the runnable
  [realtime-logistics](../../contrib/python/realtime-logistics) recipe, a
  design review checklist with templates, and a foundations and
  pattern-selection chapter.
- Examples across business, personal, societal and environmental domains.
- Links to current recipes in `contrib/` and `core/`. Recipes retired upstream
  link to their last upstream version and are marked †.

### Development before 1.0.0
The guide was developed on a branch before this first release. In that time it
grew from 41 patterns and 12 playbooks to the contents above:

- Added **D5 Skills (progressive disclosure)** and **E5 Staged generative UI**,
  and a verifier-guided search variant of **A4**.
- Rebased every recipe link onto the current upstream layout, and added the
  current upstream recipes as examples.
- Named the ADK 2.x graph `Workflow` first where a pattern is code-defined flow.
- Added playbooks 8.13 and 8.14, and credited the author.

<!--
Template for the next release (copy above the newest entry):

## [x.y.z] - YYYY-MM-DD

### Added
### Changed
### Fixed
### Removed
-->
