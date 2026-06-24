---
name: PHTN.AI Bitbucket branch sync vs deployment bundle
description: Which direction the oreilly-* branches drift from the workspace/deployment bundle, and the safe sync rule.
---

# Branch ↔ bundle drift is bidirectional — never overlay the whole bundle

The 19 `oreilly-*` Bitbucket branches (k8s deploy sources) and the workspace
`deployment/` bundle drift in **opposite directions** depending on file type:

- **Branches are AHEAD on infra / ROOT_PATH / CVE files** — these were hand-tuned
  directly on branches in prior sessions and never back-ported to workspace:
  `Dockerfile` (BASE_PATH/ROOT_PATH build args, alpine+CVE patches, nginx cache
  dirs), `nginx.conf` (path-prefixed `/oreilly-frontend/...` routing + proxy
  timeouts), `requirements.txt` (adds `playwright==1.49.1`), `src/api/middleware.py`
  (ROOT_PATH-aware quiet paths + `/rpc` skip-auth), `Jenkinsfile`, `tsconfig*.json`.
- **Workspace/bundle is AHEAD on business logic** — frontend theme/pages
  (`src/index.css`, `src/pages/*`, `src/components/ResultsViewer.tsx`), backend
  `main.py`/`auth.py`, sub-agent `shared/llm.py`, super-agent `super_agent.py`.

**Rule:** sync ONLY business-logic via an explicit allowlist; PRESERVE all branch
infra. Overlaying the full bundle REGRESSES the deployed apps (breaks nginx path
routing, drops playwright, reverts middleware ROOT_PATH handling, reintroduces CVEs).

**Why:** the deployed env uses Azure path-based ingress that double-prefixes
ROOT_PATH; the branch infra encodes that and the workspace source does not.

**How to apply:** allowlist = frontend `src/**`+`index.html`+`public/**` (not
`vendor/`,`tsconfig*`); backend `main.py,auth.py,db.py,schema.sql`; sub-agent
`shared/*.py`,`src/handler.py`,`.phtnai/PHTN-AGENT.json` (NOT `requirements.txt`,
NOT `src/api/middleware.py`); super-agent `super_agent.py`,`.phtnai/*`,`product/**`.
Branch→bundle dir: `oreilly-frontend`→`deployment/frontend`,
`oreilly-backend`→`deployment/backend`,
`oreilly-<product>-super-agent`→`deployment/super-agents/<product>`,
`oreilly-<product>-<agent>`→`deployment/sub-agents/<product>/<agent_w_underscores>_agent`.
Use filecmp before sending; a clean run is ~25 files total.
