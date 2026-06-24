# PHTN.AI Console

Unified enterprise platform running 3 products under ONE PHTN.AI super-agent:
1. **Accessibility** — wraps PwAria (ARIA snapshot + analyzer + reporter)
2. **Requirements → Design → Test Cases** — LLM-backed DSP pipeline (`reqdsgn`)
3. **PR Regression Impact** — code+feature graphs to score regression risk (`prregression`)

UI in TypeScript (React + Vite). Backend + agent runtimes in Python (FastAPI + Playwright + OpenAI).

## Tree (single source of truth)

The tree is **product-scoped**: each of the 3 products owns its super-agent
and its sub-agents under `agents/<product>/`. There is no central super-agent
process; one super-agent process runs per product, all sharing the same
runtime library at `lib/super_agent_runtime/`.

```
/artifacts/web/              FRONTEND  — React console
/artifacts/api-server/       BACKEND   — FastAPI BFF + DB schema (schema.sql)
/artifacts/mockup-sandbox/   (canvas component preview server)

/lib/agent_shared/           SHARED utilities used by every sub-agent (not an agent)
  llm.py                     shared OpenAI wrapper + load_spec()
  repo_fetch.py              GitHub raw-file fetcher
  runtime.py                 standalone per-agent FastAPI runner (serve_agent)
  specs/                     DSP + QAdutchspec prompt templates

/lib/super_agent_runtime/    SHARED super-agent runtime (one process per product)
  super_agent.py             FastAPI orchestrator; PHTNAI_PRODUCT env var picks
                             the product, loads agents/<product>/super-agent/phtnai/
                             PHTN-SCHEMA.json, and discovers sub-agents from
                             agents/<product>/sub-agents/<agent>/...

/agents/                     PER-PRODUCT layout
  <product>/                 accessibility | reqdsgn | prregression
    super-agent/             FULL Bitbucket super-agent framework copy (flat —
                             no nested framework/ wrapper; everything lives here)
      phtnai/
        PHTN-SUPER-AGENT.json   per-product super-agent identity (the brain)
        PHTN-SCHEMA.json        per-product orchestration spec (v20, single)
      langgraph/                full LangGraph framework (swap-in ready)
      dashboard/ deploy/ docs/ mock-agents/ scripts/ templates/ tests/
    sub-agents/
      <agent>/                  Bitbucket-shape sub-agent
        agent.py                capability/skill helpers + execute() shim
        app.py                  FastAPI app: /rpc, /health, /capabilities,
                                /.well-known/agent-card.json
        handler.py              business logic (async `handle_*`)
        logging_config.py       log factory with correlation/agent-id injection
        requirements.txt  __init__.py  .env.example  .gitignore
        src/run_agent.py        STANDALONE entrypoint — calls
                                lib/agent_shared.runtime.serve_agent()
        src/handler.py          business logic (same module as ./handler.py)
        framework/              FULL Bitbucket framework copy, with
          phtnai/PHTN-AGENT.json    the brain (identity, skills, prompt, network)
          src/{api,context,core,evaluation,guardrails,human_loop,llm,mcp,memory,
               observability,ontology,parsers,security,shared,tools,triggers}
          scripts/ static/ templates/ test-reports/ tests/

/iac/                        Helm chart + per-agent values for k8s deploy
/lib/                        shared frontend libs (api-client-react, api-spec, api-zod, db)
/scripts/src/                generators + workflow launch shells + migrate_agent_layout.py

/deployment/                 GENERATED — self-contained k8s-ready bundle per pod.
                             Re-run `python3 scripts/src/generate_deployment.py`
                             to regenerate. Each subdir under here ships with
                             its own source + inlined deps + Dockerfile + k8s
                             manifests; pods share nothing at runtime.
  sub-agents/<product>/<agent>/   agent code + `shared/` (inlined agent_shared)
  super-agents/<product>/         super_agent.py + product/ catalog snapshot
  backend/                        api-server + `catalog/` snapshot of agents
  frontend/                       web + vendor/ (inlined @workspace libs)
```

**Ports (per-product, one process each):**

| Product       | Super-agent | Sub-agents |
|---------------|-------------|------------|
| accessibility | 7100        | 7101–7103  |
| reqdsgn       | 7200        | 7201–7206  |
| prregression  | 7300        | 7301–7305  |

**Sync rule:** each agent is defined exactly once at `/agents/<...>/<agent>/`,
and its brain is always at `framework/.phtnai/PHTN-AGENT.json` (sub-agents) or
`.phtnai/PHTN-SUPER-AGENT.json` (super-agent). The host loader, super-agent,
and BFF all resolve manifests from `framework/.phtnai/` (with fallback to older
`.phtnai/` and flat layouts during transition). Edit that one file and
everything reflects.

**Re-running the migration:** `python3 scripts/src/migrate_to_bitbucket_layout.py`
is idempotent. It preserves each agent's existing PHTN-AGENT.json and
handler.py while re-laying down the full framework template from
`/agents/_framework/`.

## Run & operate

Workflows (managed by Replit; do NOT use `pnpm dev` at root):

- `artifacts/api-server: PHTN.AI BFF` — FastAPI BFF on `localhost:8080`, proxied at `/api`. Fan-outs to `SUPER_AGENT_URL_{ACCESSIBILITY,REQDSGN,PRREGRESSION}` (default `127.0.0.1:{7100,7200,7300}`).
- `Super-Agent (accessibility|reqdsgn|prregression)` — one orchestrator process per product. Each runs `PHTNAI_PRODUCT=<product> bash scripts/src/run_super_agent.sh`, loads `agents/<product>/super-agent/phtnai/PHTN-SCHEMA.json`, and JSON-RPCs each sub-agent in turn.
- `Sub-Agent Host (accessibility|reqdsgn|prregression)` — each fans out via `scripts/src/run_sub_agent_host.sh`, spawning one `python3 agents/<product>/sub-agents/<agent>/src/run_agent.py` per sub-agent (Bitbucket "one process per agent" model).
- `artifacts/web: web` — React console at `/`

One-off:
- `python3 scripts/src/generate_catalog.py` — bootstrap a new product from the schema templates
- `python3 scripts/src/assign_agent_ports.py` — assign unique ports across sub-agents
- `python3 scripts/src/generate_helm_values.py` — emit per-agent helm values
- `python3 scripts/src/generate_deployment.py` — regenerate `/deployment/` (19 self-contained Docker build contexts: 14 sub-agents + 3 super-agents + backend + frontend, **every container listens on port 8080 internally**, reachable container-to-container via service name e.g. `http://reqdsgn-requirements-generator-agent:8080`). Idempotent — wipes and rebuilds. Inlines `lib/agent_shared` into every sub-agent as `shared/`, inlines `lib/super_agent_runtime/super_agent.py` + a per-product catalog snapshot (with each sub-agent endpoint rewritten to its `:8080` service DNS) into every super-agent, inlines an `agents/` catalog snapshot into the backend, and inlines the `@workspace/*` TS libs into the frontend as `vendor/`. Also emits a top-level `docker-compose.yml` so the whole stack can be brought up with `docker compose up --build` (frontend published on host `:8080`). No k8s manifests are generated — Docker-only.

Required env: `DATABASE_URL`, `SESSION_SECRET`, `OPENAI_API_KEY`. Optional: `INTERNAL_TOKEN`, `BFF_URL`, `SUPER_AGENT_URL`, `PHTNAI_PRODUCT`.

## Stack

- **Frontend**: React + Vite + Tailwind + shadcn/radix, wouter router, TanStack Query
- **BFF**: FastAPI, psycopg 3, bcrypt, itsdangerous signed cookies, JSON-RPC fan-out to super-agent
- **Super-agent runtime**: small FastAPI orchestrator that executes the `workflow.nodes` list in `PHTN-SCHEMA.json` by JSON-RPC'ing each sub-agent and emitting events to the BFF
- **Sub-agent host**: one Python process per product that multiplexes every sub-agent on its own port + A2A agent-card endpoint
- **DB**: PostgreSQL (`users`, `sessions`, `runs`, `run_events`)
- **Accessibility runtime**: Playwright (Python) for `aria_snapshot`, heuristic analyzer + reporter
- **Reqdsgn runtime**: OpenAI (gpt-4o-mini default) for requirements/design/testcase/automation generation, DSP+QAdutchspec templates as prompts

## Architecture decisions

- **Schemas verbatim**: PHTN-SCHEMA v20 and PHTN-AGENT v10 templates are deep-copied; the generator only mutates identifiers. Nothing is dropped.
- **Two-layer runtime**: a small Python orchestrator runs the schema today; the full LangGraph framework is preserved at `super-agent/langgraph/` and can be plugged in without changing the BFF or per-agent manifests.
- **One process per product host**: the sub-agent host listens on a port per agent so each agent can be lifted into its own k8s pod unchanged.
- **First user is bootstrap admin**: `POST /api/auth/register` only succeeds when the users table is empty; further accounts go through `POST /api/users` (admin-only).
- **Internal endpoint for agent events**: super-agent/sub-agents post to `/api/internal/runs/{id}/events`; gated by `INTERNAL_TOKEN` env when set.

## Product

End-user flow:
1. Sign in (bootstrap on first run).
2. Pick a product (Accessibility / Req→Design / PR Regression).
3. Provide input — `{"url": "..."}` for accessibility, `{"feature_brief": "...", "repo_url": "..."}` for reqdsgn.
4. Watch the live event stream as the super-agent walks the workflow.
5. Browse history under **Runs**.

## User preferences

- UI in TypeScript, backend and everything else in Python.
- Catalog manifests must preserve every key from the source templates (no dropped fields).
- Real runtime, no mocks.
- Tree layout: frontend / backend / agents / super-agent, single source of truth for each agent.

## Gotchas

- Don't edit `artifacts/api-server/.replit-artifact/artifact.toml` directly — write the change to `artifact.edit.toml` and call `verifyAndReplaceArtifactToml`.
- Sub-agent host reads port from `network.port` (or falls back to `mcp.server.port`). Run `assign_agent_ports.py` after generating new agents.
- `aria_snapshot_agent` uses Playwright Chromium. Nix deps: nspr, nss, cups, libdrm, mesa, **libgbm** (split out of mesa in modern nixpkgs — must be listed separately in `replit.nix`), alsa-lib, at-spi2-atk, libxkbcommon, pango, cairo, gtk3, xorg.libxcb/libX11/libXcomposite/libXdamage/libXext/libXfixes/libXrandr, dbus, glib, gdk-pixbuf, fontconfig, freetype, expat, systemd. Real Chromium snapshots are confirmed working (`via: playwright`, no `browser_error`). If you ever see `libgbm.so.1: cannot open shared object file`, re-add `pkgs.libgbm` via `installSystemDependencies(["libgbm"])` and restart the sub-agent host. The handler still falls back to `http_html_fallback` if Playwright launch fails for any reason (timeouts, blocked sites, etc.), so analyzer/reporter stay end-to-end resilient.
- The super-agent walks `workflow.nodes` from PHTN-SCHEMA in order; nodes that reference an `agent_id` not present in the active product's sub-agents are emitted as `node_skipped`. A per-product override (in `super_agent.py`) authoritatively orders reqdsgn's 4-stage LLM pipeline.

## Status & next sessions

All 3 products are real and E2E-verified:
- **Accessibility** — `site_crawler_agent` → `site_auditor_agent` (11 WCAG 2.2 checks, A/AA/AAA + severity) → `a11y_reporter_agent`. UI has a Dashboard/Pages/Report tab layout and a "Download bundle (.zip)" export.
- **reqdsgn** — 6-stage LLM pipeline (code_scan → requirements → design → testcase → automation → gap_analysis).
- **prregression** — 5 agents (pr_diff_analyzer, code_graph_builder, feature_graph_builder, test_bank_builder, regression_selector); verified on `pallets/flask#5000`.

Platform:
- React console (Hub landing at `/`, Products, Runs, live Run Console, downloads). FastAPI BFF (products, runs, events, internal sink). DB: users/sessions/runs/run_events.
- Every `PHTN-AGENT.json` / `PHTN-SCHEMA.json` is a deep-merge of the canonical Bitbucket template + our overrides (no template field dropped). Idempotent sync scripts under `scripts/src/sync_*_from_bitbucket.py`.
- Bitbucket framework layout mirrored per agent; `migrate_to_bitbucket_layout.py` is idempotent.
- **Runs-forever fix (deployed):** BFF stale-run reaper in `artifacts/api-server/main.py` force-fails any run with no terminal event within an SLA, so a run can never hang in RUNNING regardless of why the super-agent went silent. See `.agents/memory/runs-forever.md`. Pushed to `oreilly-backend`.

Open:
- Swap the small super-agent orchestrator for the full LangGraph runtime at `super-agent/langgraph/...`.
- Rewrite catalog `workflow.nodes` per product so it references only the product's own sub-agents (super-agent's per-product override currently masks the inherited s2s nodes).
- Install Playwright Chromium in the runtime container for live ARIA snapshots.

## Pointers

- See the `pnpm-workspace` skill for monorepo structure.
- See `agents/super-agent/langgraph/.../app.py` for the full LangGraph runtime
  that the small orchestrator can be swapped for.
- `scripts/src/migrate_agent_layout.py` is the one-shot migrator that produced
  the current framework layout from the prior flat `<agent>/handler.py` +
  `<agent>/PHTN-AGENT.json` tree. Safe to re-run (idempotent).
