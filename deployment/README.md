# PHTN.AI deployment bundles

This directory is **generated** by `scripts/src/generate_deployment.py`. Do
NOT edit by hand — re-run the generator and commit.

Every subdirectory is a fully self-contained Docker build context: its own
source, its own dependencies, its own Dockerfile. **Every container listens
on port 8080 internally** and is reachable by other containers via its
service name (e.g. `http://reqdsgn-requirements-generator-agent:8080`).

Nothing is shared at runtime between containers — `lib/agent_shared` is
inlined into every sub-agent (as `shared/`), `lib/super_agent_runtime` is
inlined into every super-agent, the per-product catalog is inlined into
the backend, and the workspace TS libs are inlined into the frontend (as
`vendor/`).

## Units (19)

All containers listen on internal port **8080**.

| Kind | Service name |
|---|---|
| sub-agent | `accessibility-a11y-reporter-agent` |
| sub-agent | `accessibility-site-auditor-agent` |
| sub-agent | `accessibility-site-crawler-agent` |
| sub-agent | `prregression-code-graph-builder-agent` |
| sub-agent | `prregression-feature-graph-builder-agent` |
| sub-agent | `prregression-pr-diff-analyzer-agent` |
| sub-agent | `prregression-regression-selector-agent` |
| sub-agent | `prregression-test-bank-builder-agent` |
| sub-agent | `reqdsgn-automation-generator-agent` |
| sub-agent | `reqdsgn-code-scanner-agent` |
| sub-agent | `reqdsgn-design-generator-agent` |
| sub-agent | `reqdsgn-gap-analyzer-agent` |
| sub-agent | `reqdsgn-requirements-generator-agent` |
| sub-agent | `reqdsgn-testcase-generator-agent` |
| super-agent | `accessibility-super-agent` |
| super-agent | `prregression-super-agent` |
| super-agent | `reqdsgn-super-agent` |
| backend | `backend` |
| frontend | `frontend` |

## Quick start (Docker Compose)

```bash
cd deployment
export DATABASE_URL=postgres://...   # required
export SESSION_SECRET=...            # required
export OPENAI_API_KEY=...            # required for reqdsgn + prregression
export INTERNAL_TOKEN=...            # optional but recommended
docker compose up --build
# Then open http://localhost:8080
```

## Build all images manually

```bash
for d in deployment/sub-agents/*/* deployment/super-agents/* deployment/backend deployment/frontend; do
  name="$(basename "$d")"
  parent="$(basename "$(dirname "$d")")"
  if [[ "$d" == */sub-agents/* ]]; then tag="phtnai/${parent}-${name}:latest"
  elif [[ "$d" == */super-agents/* ]]; then tag="phtnai/${name}-super-agent:latest"
  else tag="phtnai/${name}:latest"; fi
  docker build -t "$tag" "$d"
done
```

## Regenerate

```bash
python3 scripts/src/generate_deployment.py
```
