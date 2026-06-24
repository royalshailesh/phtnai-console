# BRANCHING.md — PHTN.AI k8s Microservice Branching

> **Generated** by `scripts/src/generate_deployment.py`. Do not edit by hand.

This document is the master DevOps reference for the 19 Bitbucket branches that
correspond to the 19 independent k8s pod images for the PHTN.AI platform.

---

## 1. Branch → source directory mapping

Each branch contains the **contents** of its deployment directory (not a
subfolder — `Dockerfile` is at the branch root). No code from `agents/`,
`lib/`, or `scripts/` is present in any branch.

| Branch | Source directory | Env var reference |
|---|---|---|
| `oreilly-accessibility-a11y-reporter` | `deployment/sub-agents/accessibility/a11y_reporter_agent/` | `deployment/sub-agents/accessibility/a11y_reporter_agent/CONFIGMAP.md` |
| `oreilly-accessibility-site-auditor` | `deployment/sub-agents/accessibility/site_auditor_agent/` | `deployment/sub-agents/accessibility/site_auditor_agent/CONFIGMAP.md` |
| `oreilly-accessibility-site-crawler` | `deployment/sub-agents/accessibility/site_crawler_agent/` | `deployment/sub-agents/accessibility/site_crawler_agent/CONFIGMAP.md` |
| `oreilly-prregression-code-graph-builder` | `deployment/sub-agents/prregression/code_graph_builder_agent/` | `deployment/sub-agents/prregression/code_graph_builder_agent/CONFIGMAP.md` |
| `oreilly-prregression-feature-graph-builder` | `deployment/sub-agents/prregression/feature_graph_builder_agent/` | `deployment/sub-agents/prregression/feature_graph_builder_agent/CONFIGMAP.md` |
| `oreilly-prregression-pr-diff-analyzer` | `deployment/sub-agents/prregression/pr_diff_analyzer_agent/` | `deployment/sub-agents/prregression/pr_diff_analyzer_agent/CONFIGMAP.md` |
| `oreilly-prregression-regression-selector` | `deployment/sub-agents/prregression/regression_selector_agent/` | `deployment/sub-agents/prregression/regression_selector_agent/CONFIGMAP.md` |
| `oreilly-prregression-test-bank-builder` | `deployment/sub-agents/prregression/test_bank_builder_agent/` | `deployment/sub-agents/prregression/test_bank_builder_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-automation-generator` | `deployment/sub-agents/reqdsgn/automation_generator_agent/` | `deployment/sub-agents/reqdsgn/automation_generator_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-code-scanner` | `deployment/sub-agents/reqdsgn/code_scanner_agent/` | `deployment/sub-agents/reqdsgn/code_scanner_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-design-generator` | `deployment/sub-agents/reqdsgn/design_generator_agent/` | `deployment/sub-agents/reqdsgn/design_generator_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-gap-analyzer` | `deployment/sub-agents/reqdsgn/gap_analyzer_agent/` | `deployment/sub-agents/reqdsgn/gap_analyzer_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-requirements-generator` | `deployment/sub-agents/reqdsgn/requirements_generator_agent/` | `deployment/sub-agents/reqdsgn/requirements_generator_agent/CONFIGMAP.md` |
| `oreilly-reqdsgn-testcase-generator` | `deployment/sub-agents/reqdsgn/testcase_generator_agent/` | `deployment/sub-agents/reqdsgn/testcase_generator_agent/CONFIGMAP.md` |
| `oreilly-accessibility-super-agent` | `deployment/super-agents/accessibility/` | `deployment/super-agents/accessibility/CONFIGMAP.md` |
| `oreilly-prregression-super-agent` | `deployment/super-agents/prregression/` | `deployment/super-agents/prregression/CONFIGMAP.md` |
| `oreilly-reqdsgn-super-agent` | `deployment/super-agents/reqdsgn/` | `deployment/super-agents/reqdsgn/CONFIGMAP.md` |
| `oreilly-backend` | `deployment/backend/` | `deployment/backend/CONFIGMAP.md` |
| `oreilly-frontend` | `deployment/frontend/` | `deployment/frontend/CONFIGMAP.md` |

---

## 2. Required k8s Service names

`endpoints.json` in each super-agent pod defaults to these service names.
DevOps must create k8s `Service` objects with exactly these names (or override
them with `AGENT_URL_<NAME>` env vars — see Section 3).

| Service name | Role | Port |
|---|---|---|
| `oreilly-accessibility-a11y-reporter` | accessibility sub-agent | `8080` |
| `oreilly-accessibility-site-auditor` | accessibility sub-agent | `8080` |
| `oreilly-accessibility-site-crawler` | accessibility sub-agent | `8080` |
| `oreilly-prregression-code-graph-builder` | prregression sub-agent | `8080` |
| `oreilly-prregression-feature-graph-builder` | prregression sub-agent | `8080` |
| `oreilly-prregression-pr-diff-analyzer` | prregression sub-agent | `8080` |
| `oreilly-prregression-regression-selector` | prregression sub-agent | `8080` |
| `oreilly-prregression-test-bank-builder` | prregression sub-agent | `8080` |
| `oreilly-reqdsgn-automation-generator` | reqdsgn sub-agent | `8080` |
| `oreilly-reqdsgn-code-scanner` | reqdsgn sub-agent | `8080` |
| `oreilly-reqdsgn-design-generator` | reqdsgn sub-agent | `8080` |
| `oreilly-reqdsgn-gap-analyzer` | reqdsgn sub-agent | `8080` |
| `oreilly-reqdsgn-requirements-generator` | reqdsgn sub-agent | `8080` |
| `oreilly-reqdsgn-testcase-generator` | reqdsgn sub-agent | `8080` |
| `oreilly-accessibility-super-agent` | super-agent | `8080` |
| `oreilly-prregression-super-agent` | super-agent | `8080` |
| `oreilly-reqdsgn-super-agent` | super-agent | `8080` |
| `oreilly-backend` | BFF | `8080` |
| `oreilly-frontend` | SPA + nginx proxy | `8080` |

---

## 3. Env-var overrides for agent URLs

Each super-agent's `endpoints.json` values can be overridden at runtime with:

```
AGENT_URL_<AGENT_NAME_UPPERCASED>=http://<custom-service>:8080
```

Examples:
```
AGENT_URL_SITE_CRAWLER_AGENT=http://my-crawler-svc:8080
AGENT_URL_REQUIREMENTS_GENERATOR_AGENT=http://my-req-gen-svc:8080
```

This lets DevOps remap without editing files or rebuilding images.

---

## 4. Per-service ConfigMap + Secret reference

Each deployment directory contains a `CONFIGMAP.md` with:
- A ready-to-run `kubectl create configmap` command
- A ready-to-run `kubectl create secret generic` command
- A table of all env vars with defaults and descriptions

See the `CONFIGMAP.md` in each service's deployment directory.

---

## 5. How to re-generate

```bash
python3 scripts/src/generate_deployment.py
```

This wipes and rebuilds all 19 deployment directories. Idempotent.

---

## 6. How to re-push branches

```bash
# Verify isolation first (exits 0 if clean):
python3 scripts/src/verify_deployment_isolation.py

# Dry run (prints what would be pushed, no network calls):
bash scripts/src/push_to_bitbucket.sh --dry-run

# Live push to Bitbucket:
bash scripts/src/push_to_bitbucket.sh
```

---

## 7. Source of truth

- **`agents/`** is the single source of truth for agent business logic and brains.
- **`deployment/`** is generated — never edit a branch directly.
- Edit the source in `agents/<product>/sub-agents/<agent>/` or
  `agents/<product>/super-agent/`, re-run the generator, then re-push.

---

## 8. Local smoke test (per branch)

```bash
git clone <bitbucket-repo> -b oreilly-<branch> myservice
cd myservice
cp .env.example .env   # fill in secrets
docker build -t test .
docker run --env-file .env -p 8080:8080 test
curl http://localhost:8080/health
```
