---
name: generate_deployment super_agent patching is brittle
description: Why the deployment super_agent.py once shipped an undefined-name NameError, and the rule that prevents it.
---

# generate_deployment.py patches super_agent.py by fragile string .replace()

`scripts/src/generate_deployment.py` Step 3 inlines
`lib/super_agent_runtime/super_agent.py` into each `deployment/super-agents/<product>/`
and mutates it with a series of literal `src.replace(old, new)` calls. Those
`old` needles are coupled to the *exact* current shape of the lib source.

**The trap:** when the lib evolved to be deployment-native (it now defines
`_BUNDLE_SCHEMA`/`_BUNDLE_ENDPOINTS` as siblings and auto-selects them, and its
`_sub_agent_endpoints()` already reads `endpoints.json`), two old needles went
stale:
- the path-resolution replace (which used to inject `ENDPOINTS_PATH = _HERE/…`)
  no longer matched → it **silently no-opped**, so `ENDPOINTS_PATH` was never
  defined. Unlike the BFF_URL needle, this replace had **no `count != 1` guard**,
  so nothing raised.
- the `_sub_agent_endpoints()` replace still matched → it injected a body that
  referenced the now-undefined `ENDPOINTS_PATH` and renamed the real logic to
  `_sub_agent_endpoints_legacy()`.

Net: the generated super_agent.py raised `NameError: ENDPOINTS_PATH` the moment a
run started — so every deployed run failed (and could hang if the terminal event
also failed to persist).

**Rule:** the lib super_agent.py is the single source and is already
deployment-native. `generate_deployment.py` should patch it *minimally* — only
BFF_URL default → backend k8s service, the startup env guard, and /health(z).
Do NOT re-introduce path-resolution or `_sub_agent_endpoints` rewrites.

**Why:** string-needle patching against an evolving source silently rots; a
no-match replace that has no guard ships broken code with zero signal.

**How to apply:** every `src.replace(needle, …)` in generate_deployment that is
load-bearing MUST be preceded by `if src.count(needle) != 1: raise` (as the
BFF_URL patch already does) so a drifted needle fails the build loudly instead of
no-opping. After regenerating, sanity-check the bundle:
`rg ENDPOINTS_PATH deployment/super-agents/*/super_agent.py` must be empty and
`python3 -m py_compile` must pass.
