# Fork notes for coding assistants

This repository is a fork of
[google/adk-recipes](https://github.com/google/adk-recipes). Follow
[AGENTS.md](AGENTS.md), plus these fork rules:

- **Don't modify upstream files.** Put every addition in a new
  directory (for example `contrib/python/<recipe>/` or
  `docs/<topic>/`), so that syncing from upstream never conflicts.
- If an upstream file genuinely needs a change (for example a link in
  the root `README.md`), ask the user first.
- `main` carries our own commits on top of upstream, so it can't be
  fast-forwarded. To sync, fetch `upstream/main` and merge it into a
  working branch, then open a PR to `main`. Because we only add new
  files, the merge should be conflict-free; if it isn't, stop and ask.

Fork-only content:

- `contrib/python/realtime-logistics/`: the event-driven logistics recipe.
- `docs/agentic-patterns/`: the agentic architecture patterns guidebook.
