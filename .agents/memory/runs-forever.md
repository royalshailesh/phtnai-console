---
name: Super-agent runs stuck in RUNNING forever
description: Why PHTN.AI super-agent runs never reach a terminal state, and how to diagnose.
---

# Runs hang in RUNNING because event emits to the BFF fail silently

The super-agent reports run lifecycle to the BFF by POSTing events to
`{BFF_URL}/api/internal/runs/{id}/events`. The emit helper (`_emit` in
`lib/super_agent_runtime/super_agent.py`) **swallows all transport errors**. So if
the BFF is unreachable, the pipeline still runs to completion locally but the
terminal `succeeded`/`failed` event never lands — the DB row stays `running`
forever and the UI spins.

**Root cause (this incident):** workspace `BFF_URL` default had been changed to
`http://oreilly-backend:8080` (a k8s-only Service DNS) which does not resolve in
the local/Replit workspace, so every emit failed. Fix: default to
`http://127.0.0.1:8080` in source; the deployment generator rewrites it to
`oreilly-backend` for the k8s bundle.

**Why the `_execute` try/except guard does NOT fully fix it:** the guard emits a
terminal `failed` on uncaught exceptions, but emit-failure is not an exception
(it's swallowed), so the guard cannot catch the most common hang. The guard only
helps when something throws *before/around* the node loop.

**How to diagnose:** if a run hangs, first check the super-agent log for emit
errors (name resolution / connection refused) and verify `BFF_URL` actually
resolves from the super-agent's network namespace. `_emit` already prints
`emit ... FAILED (url=...)` on transport failure, so the deployed cause is
visible in super-agent pod logs.

**Stale-process trap:** if only ONE product's super-agent logs the wrong
`BFF_URL` while the others are correct, AND `/proc/<pid>/environ` shows `BFF_URL`
unset, suspect a long-lived process still running pre-edit source in memory.
`os.environ.get("BFF_URL", default)` is evaluated at import time, so a process
started before the source default was corrected keeps the old default until
restarted. Compare PIDs (the stale one is oldest) and just restart that
workflow — no code change needed. Seen with the prregression super-agent
emitting the k8s DNS locally while accessibility/reqdsgn (restarted later) used
`127.0.0.1`.

**Catch-all fix (the principle):** the BFF, not the super-agent, must own the
terminal-state guarantee. A run's lifecycle otherwise depends entirely on the
super-agent successfully POSTing terminal events back; any break in that path
(dead process, wrong `BFF_URL`, blackholed sub-agent call, swallowed emit) leaves
the row stuck forever. The BFF therefore runs a periodic reaper that force-fails
any `queued`/`running` run with no progress within an SLA — removing that single
point of failure on the side where it cannot be lost. A reaper that keys off
*last event age* (with a fallback to `started_at` so zero-event runs are caught)
plus a hard total-age ceiling covers every silent-failure mode.

**Tuning:** never set the stale SLA below the super-agent's per-node RPC timeout
(currently 120s) or healthy long nodes get falsely reaped — a healthy run can
legitimately go one RPC-timeout between node-boundary events. The reaper is
env-tunable and can be disabled; keep a startup floor on the SLA so a configmap
typo (e.g. `=0`) can't turn it into "fail every run instantly". To eliminate
false reaps entirely under heavier workloads, add periodic heartbeat emits from
the super-agent while it waits on a node, then the SLA can be tightened.
