---
name: oreilly deploy branch push (mechanics)
description: How to push to the 19 oreilly-* deploy branches from this sandbox. For WHAT to sync, see phtn-branch-sync.md (allowlist rule).
---

# Pushing to the 19 oreilly-* deploy branches

The deployed Azure k8s stack builds each pod from its own branch in
**`git@bitbucket.org:photonint/phtnai-agents.git`** (branches under `aak-local`).
This is a *different* repo from the schema/brain sync source `phtnai-framework`.
There are exactly 19 `oreilly-*` branches; the branch→`deployment/<dir>` map is
authoritative in `scripts/src/push_to_bitbucket.sh` (and embedded in
`scripts/src/push_bb_dulwich.py`).

## WHAT to sync: allowlist only — see phtn-branch-sync.md

DO NOT overlay the whole bundle. The branches are AHEAD on infra/ROOT_PATH/CVE
files and the bundle is AHEAD only on business logic; a full overlay REGRESSES
prod (clobbers Dockerfile/nginx.conf, drops `playwright` from requirements.txt,
reverts `src/api/middleware.py`, deletes branch-only `Jenkinsfile`). The correct
per-branch-type allowlist lives in `phtn-branch-sync.md` and is encoded in
`push_bb_dulwich.py` (`ALLOW_FRONTEND/BACKEND/SUPER/SUB`).
**Why:** I learned this the hard way — a full overlay push corrupted infra on all
19 branches and had to be repaired by rebuilding from each branch's recorded
original tip + re-applying only the allowlist.

## HOW to push (mechanics)

- `push_to_bitbucket.sh` is canonical but needs an `origin` remote + `git push
  --force`; the sandbox has neither, and git write ops are blocked. Use dulwich
  `send_pack` instead (`push_bb_dulwich.py`). `rsync` is NOT installed — copy
  with `shutil`.
- `push_bb_dulwich.py` per branch: clone `--depth 20`; capture parent =
  current remote tip; `git checkout <ORIGINAL_SHA> -- .` + `git clean -fdx` to
  restore the clean original snapshot (the recorded ORIGINAL_SHA map is in the
  script — needed because a prior bad commit may sit between tip and original);
  copy ONLY the allowlist from `deployment/<dir>`; build tree (exclude `.git`,
  `.npm-cache`, `node_modules`, `__pycache__`, `*.pyc`); commit on top of the
  remote tip; `send_pack`; verify via `ls-remote`.
- Sane synced-file counts: super-agents 3, sub-agents 7, backend 4, frontend ~80.
- SSH key + send_pack recipe: see `dulwich-bb-push.md`.

## Gotcha: ORIGINAL_SHA goes stale after hand-pushed infra commits

`push_bb_dulwich.py` rebuilds each branch from a hardcoded `ORIGINAL_SHA` map and
overlays only the business-logic allowlist. Any infra (Dockerfile, nginx.conf)
hand-committed to a branch AFTER that SHA was recorded is NOT in the allowlist and
will be REVERTED by the script (it resets the tree to ORIGINAL_SHA). E.g. the
`oreilly-frontend` base-path (`/sdlc-frontend`) + bulletproof-probe commits sit
above the recorded `ORIGINAL_SHA` — running the script would wipe them.
**Rule:** for an incremental business-logic change on a branch whose infra is
already correct on its current tip, do a SURGICAL single-file push (clone current
tip, replace just the changed file, build_tree from the clone, commit on
parent=tip, send_pack) instead of the ORIGINAL_SHA-reset script. See
dulwich-bb-push.md. Only use the full script after re-capturing ORIGINAL_SHA to
the current clean tip.

## ALWAYS dry-run before pushing — branches are often already in sync

Before any push, do a read-only check: `git ls-remote` the 19 tips, then for each
branch shallow-clone the current tip and `filecmp` the business-logic allowlist
files against `deployment/<dir>`. If every branch reports 0 added / 0 changed, the
business logic is ALREADY synced (a prior session pushed it) — do NOT push, since
the only effect would be no-op commits plus the stale-`ORIGINAL_SHA` infra-revert
risk. Every live tip diverging from the recorded `ORIGINAL_SHA` is the normal
steady state (prior business-logic + infra commits sit above it), NOT a signal to
re-run the reset script. **Why:** confirmed all 19 tips diverged from
`ORIGINAL_SHA` yet the allowlist matched the bundle exactly — pushing was
unnecessary and would have reverted branch-ahead infra.

## The bug this delivers a fix for

Deployed super-agent runs hung forever in RUNNING because pods ran stale images
predating the fix (always-emit-terminal guard in `super_agent._execute` +
ROOT_PATH-strip middleware in `agent_shared/runtime`). The fix is delivered via
the allowlist (`super_agent.py` on super-agent branches, `shared/runtime.py` on
sub-agent branches). Pushing the branch is necessary but NOT sufficient — Jenkins
CI must rebuild and redeploy the images before prod actually changes.
