---
name: BFF ingress ROOT_PATH prefix normalisation
description: Why the BFF must strip its ingress ROOT_PATH prefix on EVERY route, not just health, or internal event POSTs 404 and runs hang RUNNING.
---

# BFF ingress ROOT_PATH prefix

On Azure k8s the ingress forwards `/<service-prefix>/*` (e.g. `/oreilly-backend/*`)
to the BFF **without rewriting the path**. So two classes of caller reach the BFF
on different base paths:

- Browser traffic arrives at the bare `/api/...` (a separate ingress rule).
- Internal callers (super-agent / sub-agents) build URLs from
  `BFF_URL=https://host/oreilly-backend`, so they hit
  `/oreilly-backend/api/internal/runs/{id}/events`.

**The trap:** registering only the health route at ROOT_PATH-prefixed paths is not
enough. The prefixed `/oreilly-backend/api/internal/...` POST hit no route →
**HTTP 404** → run events never persisted → the run sat in RUNNING until the
stale-run reaper force-failed it. The super-agent itself was healthy (nodes ran
in correct order and SUCCEEDED); the symptom was purely lost events.

**Rule:** the BFF owns its ingress prefix. Add an ASGI middleware that strips a
configured `ROOT_PATH` (and any double-prefix) from `scope["path"]`/`raw_path`
before routing, so EVERY route resolves whether or not the caller included the
prefix. Do not solve this per-route (the health-only prefixed routes were the
incomplete version of this fix). uvicorn is launched WITHOUT `--root-path`, so the
middleware sees the full inbound path and there is no double-handling.

**How to apply:** any new ingress-fronted FastAPI service that internal callers
reach via a path-prefixed URL needs the same strip middleware. Verify with a
prefixed request reaching the route (a 200, or a DB/FK error from a fake id —
anything but 404 — proves the path resolved).
