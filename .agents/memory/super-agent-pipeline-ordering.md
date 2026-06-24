---
name: super-agent pipeline ordering & endpoint resolution
description: Why the super-agent needs a canonical per-product order and bundle-first endpoint merge; the trap that hangs deployed runs.
---

# Super-agent run ordering & endpoint resolution

The bundled `PHTN-SCHEMA.json` keeps the canonical Bitbucket template's
`workflow.nodes` (placeholder steps over placeholder agents like
`data_fetcher_agent` / `fetcher_node`). These NEVER match the real product
`agent_id`s (`site_crawler_agent`, etc.), so `matched == 0` in
`_execute_inner` is the normal case, not an edge case.

**Rule 1 — order the agents yourself.** When schema nodes don't match
endpoints, the super-agent must walk an authoritative per-product order
(`_PIPELINE_ORDER` in `lib/super_agent_runtime/super_agent.py`), then append any
uncovered endpoints. Do NOT rely on dict/env iteration order.
**Why:** with iteration order, accessibility ran reporter→auditor→crawler
(reversed) — the reporter executed before the crawler produced any data, so runs
were garbage even when they "succeeded".

**Rule 2 — `endpoints.json` is the source of truth for sub-agent URLs; env only
overrides with a valid URL.** `AGENT_URL_*` ConfigMap vars are documented as
`FILL_BY_DEVOPS`. If they're left as placeholders (or set wrong) and take
absolute priority, the super-agent POSTs to garbage URLs and the sub-agents are
never triggered — the run then hangs in RUNNING. Resolution must use the bundled
`endpoints.json` (correct k8s DNS by construction) as the base and only let
`AGENT_URL_*` override per-key when the value starts with `http://|https://`.
Same guard for `BFF_URL` (fall back to `_DEFAULT_BFF_URL`, which
`generate_deployment.py` patches to the backend service).

**How to apply:** any change to product agents must update `_PIPELINE_ORDER` (it
is a compatibility layer until the per-product `workflow.nodes` are rewritten to
real `agent_id`s). The proper long-term fix is to make `workflow.nodes` the
single source of truth and retire the fallback map.

**Symptom signature of the env-precedence trap:** deployed run sits RUNNING for
minutes, all sub-agents PENDING in the UI, no `node_started` events — because
either the sub-agent URLs or `BFF_URL` were misconfigured env placeholders.

**Rule 3 — per-mode pipeline reduction must apply AFTER node determination,
regardless of whether nodes came from the schema or the canonical fallback.**
`matched == 0` is NOT always true — some reqdsgn schemas DO have nodes whose
ids match real agents, so the canonical-order branch is skipped and `nodes`
come straight from the schema (full 6-stage pipeline). A reduced mode (e.g.
reqdsgn `mode=="codebase"` → only code_scanner→testcase→automation) therefore
must be enforced as a final filter on `nodes` just before the run loop, not
only inside the `matched==0` branch. **Why:** if you only reduce in the
`matched==0` branch, codebase runs walk the full pipeline and
requirements/design/gap stages fail (no feature_brief), failing the whole run.
