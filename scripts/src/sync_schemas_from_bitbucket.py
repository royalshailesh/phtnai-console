#!/usr/bin/env python3
"""
Sync per-product PHTN-SCHEMA.json files with the canonical Bitbucket
super-agent schema (deep-merge: canonical template fills gaps, our
overrides win on conflicts).

Mirror of scripts/src/sync_brains_from_bitbucket.py, but for the
super-agent's per-product workflow schemas.

Source of truth:
  /tmp/phtnai-framework/phtnai-superagent-framework/langgraph/
    agents/super-agent/framework/.phtnai/PHTN-SCHEMA.json

Targets:
  agents/super-agent/phtnai/schemas/<product>/PHTN-SCHEMA.json
    where <product> in {accessibility, reqdsgn, prregression}

Idempotent. Re-clones the Bitbucket repo if missing.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_DIR = Path("/tmp/phtnai-framework")
REPO_URL = "git@bitbucket.org:photonint/phtnai-framework.git"
CANON_REL = (
    "phtnai-superagent-framework/langgraph/agents/super-agent/"
    "framework/.phtnai/PHTN-SCHEMA.json"
)
AGENTS_ROOT = Path("agents")
PRODUCTS = ("accessibility", "reqdsgn", "prregression")


def _target_for(product: str) -> Path:
    return AGENTS_ROOT / product / "super-agent" / "phtnai" / "PHTN-SCHEMA.json"


def ensure_repo() -> Path:
    canon = REPO_DIR / CANON_REL
    if canon.exists():
        return canon
    if REPO_DIR.exists():
        shutil.rmtree(REPO_DIR)
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", "develop", REPO_URL, str(REPO_DIR)],
        check=True,
    )
    if not canon.exists():
        raise SystemExit(f"canonical schema not found at {canon}")
    return canon


# Paths where the override list authoritatively replaces the template list.
# Everything else: if both sides are lists, prefer the override but only when
# non-empty; otherwise keep the template list so canonical scaffolding survives.
LIST_OVERRIDE_PATHS = frozenset({
    "subAgents",
    "workflow.nodes",
    "workflow.edges",
})


def deep_merge(template, override, path=""):
    """
    Deep-merge: start from template, recursively overlay override.
    - dict + dict -> recurse
    - list + list at LIST_OVERRIDE_PATHS -> override wins entirely
    - list + list elsewhere -> override wins only if non-empty (else keep template)
    - any + non-None scalar -> override wins
    - any + None -> keep template value
    """
    if isinstance(template, dict) and isinstance(override, dict):
        out = dict(template)
        for k, v in override.items():
            child = f"{path}.{k}" if path else k
            if k in out:
                out[k] = deep_merge(out[k], v, child)
            else:
                out[k] = v
        return out
    if isinstance(template, list) and isinstance(override, list):
        if path in LIST_OVERRIDE_PATHS:
            return override
        return override if override else template
    if override is None:
        return template
    return override


def count_nested_keys(d, prefix=""):
    keys = set()
    if isinstance(d, dict):
        for k, v in d.items():
            p = f"{prefix}.{k}" if prefix else k
            keys.add(p)
            keys |= count_nested_keys(v, p)
    elif isinstance(d, list) and d and isinstance(d[0], dict):
        keys |= count_nested_keys(d[0], prefix + "[]")
    return keys


def main() -> int:
    canon_path = ensure_repo()
    template = json.loads(canon_path.read_text())
    template_keys = count_nested_keys(template)

    print(f"Canonical: {canon_path}")
    print(f"  top-level keys: {len(template)}, total nested: {len(template_keys)}")
    print()

    any_changed = False
    for product in PRODUCTS:
        target = _target_for(product)
        if not target.exists():
            print(f"  ! {product}: SKIP (no schema at {target})")
            continue

        ours = json.loads(target.read_text())
        before_keys = count_nested_keys(ours)
        missing_before = template_keys - before_keys

        merged = deep_merge(template, ours)
        after_keys = count_nested_keys(merged)
        missing_after = template_keys - after_keys

        before_txt = json.dumps(ours, indent=2, sort_keys=True)
        after_txt = json.dumps(merged, indent=2, sort_keys=True)
        changed = before_txt != after_txt

        if changed:
            target.write_text(json.dumps(merged, indent=2) + "\n")
            any_changed = True

        print(
            f"  {product}: keys {len(before_keys)} -> {len(after_keys)}  "
            f"missing-vs-canon {len(missing_before)} -> {len(missing_after)}  "
            f"{'WROTE' if changed else 'unchanged'}"
        )

    print()
    print("Done." if any_changed else "All schemas already in sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
