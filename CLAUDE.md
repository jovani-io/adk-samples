# Fork notes for coding assistants

This repository is a fork of
[google/adk-recipes](https://github.com/google/adk-recipes). Follow
[AGENTS.md](AGENTS.md), plus these fork rules:

- **Don't modify upstream files.** Put every addition in a new
  directory (for example `contrib/python/<recipe>/` or
  `docs/<topic>/`), so that syncing from upstream never conflicts.
- If an upstream file genuinely needs a change (for example a link in
  the root `README.md`), ask the user first.
- Before syncing, check that `main` is an ancestor of `upstream/main`.
  Then fast-forward `main` and merge it into the working branch.

Fork-only content:

- `contrib/python/realtime-logistics/`: the event-driven logistics recipe.
- `docs/agentic-patterns/`: the agentic architecture patterns guidebook.
