"""One-shot migration: restructure every sub-agent + the super-agent to the
PHTN.AI framework layout (mirrors phtnai-framework/agents/<x>/framework/).

Sub-agent layout:
    phtnai/PHTN-AGENT.json     # manifest (brain)
    src/handler.py              # business logic
    src/__init__.py
    scripts/  static/  templates/  test-reports/  tests/   (with .gitkeep)
    .env.example  .gitignore  __init__.py

Super-agent layout:
    phtnai/PHTN-SUPER-AGENT.json
    phtnai/schemas/<product>/PHTN-SCHEMA.json
    src/super_agent.py  src/__init__.py
    templates/   (PHTN-SCHEMA template + DSP/QA prompt library)
    dashboard/  deploy/  docs/  mock-agents/  scripts/  tests/  langgraph/
    requirements.txt  requirements-minimal.txt  requirements-extras.txt
    __init__.py  .env.example  .gitignore  .super-agent.pid
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENTS = ROOT / "agents" / "sub_agent"
OLD_SUPER = ROOT / "super-agent"
NEW_SUPER = ROOT / "agents" / "super-agent"
OLD_SCHEMAS = ROOT / "schemas"

PRODUCTS = ("accessibility", "reqdsgn", "prregression")
SUB_DIRS = ("phtnai", "scripts", "src", "static", "templates", "test-reports", "tests")

ENV_EXAMPLE = """# PHTN.AI sub-agent — env template
OPENAI_API_KEY=
INTERNAL_TOKEN=
BFF_URL=http://127.0.0.1:8080
LOG_LEVEL=INFO
"""

GITIGNORE = """__pycache__/
*.pyc
.env
.venv
test-reports/*
!test-reports/.gitkeep
"""

INIT_AGENT = '"""PHTN.AI sub-agent package."""\n'
INIT_SRC = '"""Sub-agent business logic. The host loader picks up the first\nasync `handle_*` coroutine exported from `.handler`."""\nfrom .handler import *  # noqa: F401,F403\n'
INIT_TESTS = ""


def _move(src: Path, dst: Path) -> None:
    if src.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))


def _gitkeep(d: Path) -> None:
    (d / ".gitkeep").touch(exist_ok=True)


def _write_if_missing(p: Path, content: str) -> None:
    if not p.exists():
        p.write_text(content)


def _purge_pycache(root: Path) -> None:
    for d in root.rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)


# ──────────────────────────── sub-agents ────────────────────────────
def migrate_sub_agent(adir: Path) -> None:
    # 1) framework dirs
    for d in SUB_DIRS:
        (adir / d).mkdir(exist_ok=True)
    # 2) manifest -> phtnai/
    _move(adir / "PHTN-AGENT.json", adir / "phtnai" / "PHTN-AGENT.json")
    # 3) handler.py -> src/
    _move(adir / "handler.py", adir / "src" / "handler.py")
    # 4) package files
    _write_if_missing(adir / "__init__.py", INIT_AGENT)
    has_handler = (adir / "src" / "handler.py").exists()
    _write_if_missing(
        adir / "src" / "__init__.py", INIT_SRC if has_handler else INIT_AGENT
    )
    _write_if_missing(adir / "tests" / "__init__.py", INIT_TESTS)
    _write_if_missing(adir / ".env.example", ENV_EXAMPLE)
    _write_if_missing(adir / ".gitignore", GITIGNORE)
    # 5) keep empty dirs git-trackable
    for d in ("scripts", "static", "templates", "test-reports"):
        if not any((adir / d).iterdir()):
            _gitkeep(adir / d)
    # 6) drop bytecode
    _purge_pycache(adir)


# ──────────────────────────── super-agent ───────────────────────────
SUPER_DIRS = (
    "phtnai",
    "dashboard",
    "deploy",
    "docs",
    "mock-agents",
    "scripts",
    "src",
    "templates",
    "tests",
)

SUPER_REQS = """fastapi>=0.110
uvicorn[standard]>=0.27
httpx>=0.27
pydantic>=2.0
"""
SUPER_REQS_MIN = """fastapi
uvicorn
httpx
pydantic
"""
SUPER_REQS_EXTRA = """# Optional: full LangGraph runtime (see ./langgraph/)
langgraph>=0.2.0
langchain>=0.3.0
"""
SUPER_GITIGNORE = """__pycache__/
*.pyc
.env
.venv
.super-agent.pid
"""
SUPER_INIT = '"""PHTN.AI super-agent — orchestrates a per-product workflow\nby reading PHTN-SCHEMA.json and JSON-RPC\'ing each sub-agent in turn.\n"""\n'
SUPER_PID = "0\n"


def migrate_super_agent() -> None:
    NEW_SUPER.mkdir(parents=True, exist_ok=True)
    for d in SUPER_DIRS:
        (NEW_SUPER / d).mkdir(exist_ok=True)

    # super_agent.py -> src/super_agent.py
    if (OLD_SUPER / "super_agent.py").exists():
        _move(OLD_SUPER / "super_agent.py", NEW_SUPER / "src" / "super_agent.py")
    _write_if_missing(NEW_SUPER / "src" / "__init__.py", SUPER_INIT)

    # per-product PHTN-SCHEMA.json -> phtnai/schemas/<product>/
    old_schemas = OLD_SUPER / "schemas"
    if old_schemas.exists():
        for prod in old_schemas.iterdir():
            if prod.is_dir():
                target = NEW_SUPER / "phtnai" / "schemas" / prod.name
                if not target.exists():
                    shutil.move(str(prod), str(target))

    # versioned PHTN-SCHEMA templates from /schemas/super-agent/ -> templates/
    if (OLD_SCHEMAS / "super-agent").exists():
        for f in (OLD_SCHEMAS / "super-agent").glob("*.json"):
            dest = NEW_SUPER / "templates" / f.name
            if not dest.exists():
                shutil.copy2(str(f), str(dest))

    # PHTN-AGENT-SCHEMA templates -> templates/sub-agent/
    if (OLD_SCHEMAS / "sub-agent").exists():
        (NEW_SUPER / "templates" / "sub-agent").mkdir(exist_ok=True)
        for f in (OLD_SCHEMAS / "sub-agent").glob("*.json"):
            dest = NEW_SUPER / "templates" / "sub-agent" / f.name
            if not dest.exists():
                shutil.copy2(str(f), str(dest))

    # langgraph runtime -> agents/super-agent/langgraph/
    if (OLD_SUPER / "langgraph").exists() and not (NEW_SUPER / "langgraph").exists():
        shutil.move(str(OLD_SUPER / "langgraph"), str(NEW_SUPER / "langgraph"))

    # super-agent manifest (the brain)
    manifest = NEW_SUPER / "phtnai" / "PHTN-SUPER-AGENT.json"
    if not manifest.exists():
        manifest.write_text(json.dumps({
            "agent_type": "SUPER_AGENT",
            "name": "PHTN.AI Super-Agent",
            "version": "0.1.0",
            "description": "Orchestrates per-product PHTN-SCHEMA workflows; JSON-RPCs each sub-agent in turn and streams structured events back to the BFF.",
            "products": list(PRODUCTS),
            "network": {"endpoint": "http://0.0.0.0:7100"},
            "schema_loader": {
                "root": "phtnai/schemas",
                "filename": "PHTN-SCHEMA.json",
            },
            "sub_agent_loader": {
                "root": "../",
                "manifest_path": "phtnai/PHTN-AGENT.json",
            },
        }, indent=2))

    # repo files
    _write_if_missing(NEW_SUPER / "__init__.py", SUPER_INIT)
    _write_if_missing(NEW_SUPER / "requirements.txt", SUPER_REQS)
    _write_if_missing(NEW_SUPER / "requirements-minimal.txt", SUPER_REQS_MIN)
    _write_if_missing(NEW_SUPER / "requirements-extras.txt", SUPER_REQS_EXTRA)
    _write_if_missing(NEW_SUPER / ".env.example", ENV_EXAMPLE)
    _write_if_missing(NEW_SUPER / ".gitignore", SUPER_GITIGNORE)
    _write_if_missing(NEW_SUPER / ".super-agent.pid", SUPER_PID)
    _write_if_missing(NEW_SUPER / "tests" / "__init__.py", INIT_TESTS)

    for d in ("dashboard", "deploy", "docs", "mock-agents", "scripts"):
        if not any((NEW_SUPER / d).iterdir()):
            _gitkeep(NEW_SUPER / d)

    _purge_pycache(NEW_SUPER)


# ────────────────────────────── cleanup ─────────────────────────────
def cleanup() -> None:
    # remove old super-agent (now empty or holds stale dirs)
    if OLD_SUPER.exists():
        # at this point everything has been moved out
        for child in list(OLD_SUPER.rglob("*")):
            if child.is_dir() and not any(child.iterdir()):
                continue
        shutil.rmtree(OLD_SUPER, ignore_errors=True)
    # remove /schemas/ — templates have been copied to agents/super-agent/templates/
    if OLD_SCHEMAS.exists():
        shutil.rmtree(OLD_SCHEMAS, ignore_errors=True)


def main() -> None:
    print(f"[migrate] repo root: {ROOT}")
    # sub-agents
    for product in PRODUCTS:
        pdir = AGENTS / product
        if not pdir.exists():
            continue
        for adir in sorted(p for p in pdir.iterdir() if p.is_dir()):
            print(f"[migrate] sub-agent: {adir.relative_to(ROOT)}")
            migrate_sub_agent(adir)
    # super-agent
    print("[migrate] super-agent")
    migrate_super_agent()
    # cleanup
    print("[migrate] cleanup")
    cleanup()
    print("[migrate] done")


if __name__ == "__main__":
    main()
