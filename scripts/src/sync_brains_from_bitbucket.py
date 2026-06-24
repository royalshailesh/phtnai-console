#!/usr/bin/env python3
"""
Sync every PHTN-AGENT.json (14 sub-agents) and verify the super-agent's
PHTN-SCHEMA.json against the canonical Bitbucket templates, preserving every
nested key from the upstream templates.

Rule (replit.md): "Catalog manifests must preserve every key from the source
templates (no dropped fields)."

Algorithm: deep-merge. Start from the Bitbucket template as the BASE (so every
nested key is present). Overlay our current values on top so all per-agent
customizations (agent_id, name, description, skills, prompts, network port,
etc.) win.

Bootstrap: if /tmp/phtnai-framework is missing, the script will clone it via
the SSH remote (requires the workspace SSH key to be a Bitbucket access key).

Idempotent: re-runnable. Writes only if content changes.
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BB_ROOT = Path("/tmp/phtnai-framework")
BB_REMOTE = "git@bitbucket.org:photonint/phtnai-framework.git"
BB_BRANCH = "develop"

BB_SUBAGENT_TEMPLATE = BB_ROOT / "phtnai-subagent-framework/agents/sub_agent/framework/phtnai/PHTN-AGENT.json"
BB_SUPERAGENT_SCHEMA = BB_ROOT / "phtnai-superagent-framework/langgraph/agents/super-agent/framework/phtnai/PHTN-SCHEMA.json"

AGENTS_ROOT = ROOT / "agents"
PRODUCTS = ("accessibility", "reqdsgn", "prregression")
# In the per-product layout there is no single "super-agent schema" — each
# product owns its own PHTN-SCHEMA.json under agents/<product>/super-agent/phtnai/.
SUPER_AGENT_SCHEMAS = [
    ROOT / "agents" / p / "super-agent" / "phtnai" / "PHTN-SCHEMA.json"
    for p in PRODUCTS
]


def ensure_bitbucket_clone() -> None:
    """Clone (or reuse) the Bitbucket framework repo into /tmp."""
    if BB_SUBAGENT_TEMPLATE.exists() and BB_SUPERAGENT_SCHEMA.exists():
        return
    print(f"Bitbucket template not found at {BB_ROOT}; cloning...")
    if BB_ROOT.exists():
        subprocess.run(["rm", "-rf", str(BB_ROOT)], check=True)
    env = {
        **os.environ,
        "GIT_SSH_COMMAND": "ssh -o StrictHostKeyChecking=accept-new -o BatchMode=yes",
    }
    res = subprocess.run(
        ["git", "clone", "--depth", "1", "-b", BB_BRANCH, BB_REMOTE, str(BB_ROOT)],
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        print("FATAL: git clone failed.", file=sys.stderr)
        print(res.stderr, file=sys.stderr)
        print(
            "\nRemediation: ensure the workspace SSH key (~/.ssh/id_ed25519.pub) is\n"
            "registered as a Bitbucket access key on the photonint/phtnai-framework repo,\n"
            "then re-run this script.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    print(f"  cloned {BB_REMOTE}@{BB_BRANCH} -> {BB_ROOT}")


def deep_merge(base, overlay):
    """Recursive merge: overlay wins on scalars/lists; dicts merge key-by-key."""
    if isinstance(base, dict) and isinstance(overlay, dict):
        out = dict(base)
        for k, v in overlay.items():
            out[k] = deep_merge(out[k], v) if k in out else v
        return out
    return overlay


def deep_missing(b, o, path: str = "") -> list[str]:
    drops: list[str] = []
    if isinstance(b, dict) and isinstance(o, dict):
        for k in b:
            sub = f"{path}.{k}" if path else k
            if k not in o:
                drops.append(sub)
            else:
                drops.extend(deep_missing(b[k], o[k], sub))
    return drops


def sync_sub_agents(template: dict) -> int:
    brains = sorted(SUB_AGENTS_ROOT.glob("*/*/phtnai/PHTN-AGENT.json"))
    print(f"\n[sub-agents] template keys={len(template)} | {len(brains)} brains found")
    rewrote = 0
    for brain in brains:
        product = brain.parent.parent.parent.name
        name = brain.parent.parent.name
        ours = json.loads(brain.read_text())
        merged = deep_merge(template, ours)
        new_text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
        before = len(deep_missing(template, ours))
        if new_text != brain.read_text():
            brain.write_text(new_text)
            rewrote += 1
            after = len(deep_missing(template, merged))
            print(f"  rewrote {product}/{name}: filled {before} keys (now {after} missing)")
        else:
            print(f"  unchanged {product}/{name} (0 missing)")
    return rewrote


def sync_super_agent(template: dict) -> int:
    rewrote = 0
    for SUPER_AGENT_SCHEMA in SUPER_AGENT_SCHEMAS:
        if not SUPER_AGENT_SCHEMA.exists():
            print(f"\n[super-agent] SKIP: {SUPER_AGENT_SCHEMA} not found")
            continue
        print(f"\n[super-agent] template keys={len(template)} target={SUPER_AGENT_SCHEMA}")
        ours = json.loads(SUPER_AGENT_SCHEMA.read_text())
        merged = deep_merge(template, ours)
        new_text = json.dumps(merged, indent=2) + "\n"
        if new_text != SUPER_AGENT_SCHEMA.read_text():
            SUPER_AGENT_SCHEMA.write_text(new_text)
            rewrote += 1
    return rewrote


def _sync_super_agent_legacy_dead_code(template: dict) -> int:  # noqa: ARG001
    """Kept only to anchor the patch; real logic above."""
    if False:
        return 0
    print(f"\n[super-agent] template keys={len(template)}")
    ours = json.loads(SUPER_AGENT_SCHEMA.read_text())
    merged = deep_merge(template, ours)
    new_text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
    before = len(deep_missing(template, ours))
    if new_text != SUPER_AGENT_SCHEMA.read_text():
        SUPER_AGENT_SCHEMA.write_text(new_text)
        after = len(deep_missing(template, merged))
        print(f"  rewrote PHTN-SCHEMA.json: filled {before} keys (now {after} missing)")
        return 1
    print("  unchanged PHTN-SCHEMA.json (0 missing)")
    return 0


def main() -> int:
    ensure_bitbucket_clone()
    sub_template = json.loads(BB_SUBAGENT_TEMPLATE.read_text())
    super_template = json.loads(BB_SUPERAGENT_SCHEMA.read_text())

    rewrote_sub = sync_sub_agents(sub_template)
    rewrote_super = sync_super_agent(super_template)

    print(f"\nDone. Rewrote {rewrote_sub} sub-agent brains, {rewrote_super} super-agent schema.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
