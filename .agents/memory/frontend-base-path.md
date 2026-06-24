---
name: Changing the deployed frontend public subpath (base path)
description: Where the /<subpath>/ for the deployed frontend is wired, and why source needs no change.
---

# Changing the frontend public subpath (e.g. /oreilly-frontend -> /sdlc-frontend)

The React app source is **base-path-agnostic** — do NOT edit source to change the
public subpath:
- `artifacts/web/vite.config.ts` reads `BASE_PATH` env at build time -> `base`.
- `src/lib/api.ts` and `src/App.tsx` derive everything from
  `import.meta.env.BASE_URL` (API prefix + wouter router basename).

The public subpath is wired ONLY in two **branch-only infra files** on the
`oreilly-frontend` branch of `git@bitbucket.org:photonint/phtnai-agents.git`:
- `Dockerfile`: build line `BASE_PATH=/<subpath>` + `ENV ROOT_PATH="/<subpath>"`
  (+ HEALTHCHECK uses `${ROOT_PATH}`).
- `nginx.conf`: `location /<subpath>/{,api/,health,healthz}` blocks, the
  `rewrite ^/<subpath>(/api/.*)$ $1 break` (strips prefix so backend gets clean
  `/api/...`), and the `try_files ... /<subpath>/index.html`.

**To change the subpath:** clone the `oreilly-frontend` branch, `sed
s#/old-subpath#/new-subpath#g` on Dockerfile + nginx.conf, push those two files.
Leave `proxy_pass http://oreilly-backend` untouched (different service; the
substring differs from `oreilly-frontend` so a literal replace is safe).

**Why edit the branch, not the bundle:** `deployment/frontend/Dockerfile` and
`nginx.conf` are GENERIC placeholders (no base path) and are excluded from the
push allowlist (ALLOW_FRONTEND = `src/**`,`index.html`,`public/**`). They are NOT
the deployed config. `push_bb_dulwich.py` will never push them, so the subpath
change must be a direct branch commit (patch the 2 files onto the remote tip via
dulwich; see dulwich-bb-push.md).

**How to apply:** the git branch name stays `oreilly-frontend` (pod/service
name); only the served URL prefix changes. Jenkins CI must rebuild+redeploy the
image before prod reflects it. The Azure ingress route for the new subpath is
managed outside this repo (cluster-side).

## Gotcha: k8s readiness/liveness probe 404 after a base-path change
The frontend pod's k8s probe is configured cluster-side to hit the
ROOT_PATH-prefixed health path (e.g. `/oreilly-frontend/health`). nginx only
served health under the old prefix, so changing the base path made the probe
404 -> `Readiness probe failed: statuscode 404` -> pod Unhealthy.
Durable repo-side fix (in branch `nginx.conf`), made bulletproof because the
exact probe path is cluster-side/unknown (CONFIGMAP.md says `GET /`, nginx
comments say the ROOT_PATH-prefixed path): cover EVERY plausible probe path —
`location = / {200}`, `location ~ ^/[^/]+/(health|healthz)$ {200}`, and a legacy
`location /oreilly-frontend/ { return 301 /sdlc-frontend/; }` (k8s httpGet treats
3xx as healthy). Fast cluster-side alternative (no image rebuild): repoint the
probe path to `/<new-subpath>/healthz`. Either way Jenkins must rebuild+redeploy
the frontend image (probe edit needs only a pod roll) before it goes green.
