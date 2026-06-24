"""Flatten every sub-agent to mirror the canonical Bitbucket
`phtnai-subagent-framework/agents/sub_agent/framework/` layout.

Target shape for each agent directory:

    <agent>/
    ├── phtnai/             (manifest + schema)
    ├── scripts/
    ├── src/                 (framework runtime + handler.py)
    ├── static/
    ├── templates/
    ├── test-reports/
    ├── tests/
    ├── .env.example
    ├── .gitignore
    └── __init__.py

Steps:
  1. Move every file/dir under `<agent>/framework/` up one level.
  2. Move the custom `<agent>/handler.py` into `<agent>/src/handler.py`.
  3. Delete obsolete root files installed by the prior Bitbucket-shape
     migration: `agent.py`, `app.py`, `logging_config.py`, `__pycache__`.
  4. For each agent whose manifest still carries the framework template's
     default `agent_id`, give it a deterministic unique id derived from the
     product + slug.

Idempotent: safe to re-run.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
AGENTS_ROOT = REPO_ROOT / "agents" / "sub_agent"
OBSOLETE_ROOT_FILES = ("agent.py", "app.py", "logging_config.py", "requirements.txt")


def _move(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    if dst.exists():
        if src.is_dir():
            for child in src.iterdir():
                _move(child, dst / child.name)
            try:
                src.rmdir()
            except OSError:
                pass
        else:
            # Prefer the framework copy.
            dst.unlink()
            shutil.move(str(src), str(dst))
    else:
        shutil.move(str(src), str(dst))


def _flatten_one(agent_dir: Path, product: str) -> str:
    fwk = agent_dir / "framework"
    notes: list[str] = []

    if fwk.exists() and fwk.is_dir():
        for child in list(fwk.iterdir()):
            _move(child, agent_dir / child.name)
        try:
            fwk.rmdir()
            notes.append("flattened framework/")
        except OSError:
            notes.append("framework/ not empty after move; left as-is")

    # Move custom handler.py into src/
    custom_handler = agent_dir / "handler.py"
    src_dir = agent_dir / "src"
    if custom_handler.exists():
        src_dir.mkdir(exist_ok=True)
        dest = src_dir / "handler.py"
        if dest.exists():
            dest.unlink()
        shutil.move(str(custom_handler), str(dest))
        notes.append("handler.py -> src/handler.py")

    # Delete obsolete root files left over from the Bitbucket-shape migration.
    for f in OBSOLETE_ROOT_FILES:
        p = agent_dir / f
        if p.exists() and p.is_file():
            p.unlink()
            notes.append(f"rm {f}")
    pyc = agent_dir / "__pycache__"
    if pyc.exists():
        shutil.rmtree(pyc, ignore_errors=True)
        notes.append("rm __pycache__")

    # Ensure manifest has a unique agent_id.
    manifest_path = agent_dir / ".phtnai" / "PHTN-AGENT.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        aid = manifest.get("agent_id") or ""
        if not aid or aid.startswith("phtnai-subagent-framework"):
            new_aid = f"{product}-{agent_dir.name.removesuffix('_agent')}-001"
            manifest["agent_id"] = new_aid
            if not manifest.get("name") or manifest["name"].lower().startswith("phtnai"):
                manifest["name"] = f"{product.title()} :: {agent_dir.name.replace('_', ' ').title()}"
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
            notes.append(f"agent_id -> {new_aid}")
    return ", ".join(notes) or "no-op"


def main() -> int:
    if not AGENTS_ROOT.exists():
        print(f"no agents/ dir at {AGENTS_ROOT}", file=sys.stderr)
        return 1
    total = 0
    for product_dir in sorted(AGENTS_ROOT.iterdir()):
        if not product_dir.is_dir() or product_dir.name.startswith("_") or product_dir.name == "super-agent":
            continue
        product = product_dir.name
        for agent_dir in sorted(product_dir.iterdir()):
            if not agent_dir.is_dir() or agent_dir.name.startswith("_"):
                continue
            note = _flatten_one(agent_dir, product)
            print(f"[{product}/{agent_dir.name}] {note}", flush=True)
            total += 1
    print(f"\nprocessed {total} agents")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
