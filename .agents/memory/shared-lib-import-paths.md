---
name: Sub-agent imports of repo-root shared libs
description: How sub-agent handlers in agents/<product>/sub-agents/<agent>/src/ import lib/agent_shared/* without hard-coded paths.
---

Rule: from a sub-agent handler at `agents/<product>/sub-agents/<agent>/src/handler.py`, reach `lib/agent_shared/*` by inserting `Path(__file__).resolve().parents[5] / "lib"` onto `sys.path` and importing `from agent_shared.X import …`. For the generated deployment bundle (where `shared/` is inlined alongside the agent), also insert `parents[1]` and fall back to `from shared.X import …`.

**Why:** Sub-agent processes are launched directly (not as a package), so the repo root is not automatically on sys.path. Inserting the *parent of* `lib` (repo root) makes Python look for `agent_shared/` at the repo root — which does not exist; the package lives at `lib/agent_shared/`. The directory you insert on sys.path must contain the *top-level package name* you import.

**How to apply:** Any sub-agent that wants to reuse `lib/agent_shared/llm.py`, `repo_fetch.py`, `github_api.py`, etc. should use the dual-path block (`parents[5]/lib` for live tree, `parents[1]` for the deployment bundle) and try both `from agent_shared.X import …` then `from shared.X import …` so the same handler works in both layouts.
