"""test_bank_builder_agent — real impl.

Walks the repo tree, identifies test files, parses imports/described-modules,
and builds a test bank. Each entry maps a test file to the source files it
likely exercises (via import resolution).
"""
from __future__ import annotations

import re
from typing import Any

from github_api import fetch_files, fetch_tree

TEST_GLOBS = (
    re.compile(r"(^|/)(test_|tests?/).+\.py$", re.IGNORECASE),
    re.compile(r"\.test\.(ts|tsx|js|jsx)$", re.IGNORECASE),
    re.compile(r"\.spec\.(ts|tsx|js|jsx)$", re.IGNORECASE),
    re.compile(r"(^|/)__tests__/", re.IGNORECASE),
    re.compile(r"(^|/)tests?/.+\.(go|rs|java|rb)$", re.IGNORECASE),
)

IMPORT_PATTERNS = [
    re.compile(r"^\s*from\s+(\.*[\w\.]+)\s+import\s+", re.MULTILINE),  # python from x|.x|..x
    re.compile(r"^\s*import\s+([\w\.]+)", re.MULTILINE),                # python import x.y
    re.compile(r"""import\s+(?:[\w*{}\s,]+from\s+)?['"]([^'"]+)['"]""", re.MULTILINE),  # js/ts
    re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)""", re.MULTILINE),  # node
]


def _resolve_relative(test_path: str, imp: str, all_paths: set[str]) -> str | None:
    """Resolve a Python relative import like '.foo' or '..bar.baz' to a repo path."""
    if not imp.startswith("."):
        return None
    leading = len(imp) - len(imp.lstrip("."))
    rest = imp.lstrip(".")
    parts = test_path.split("/")[:-1]  # drop filename
    parts = parts[: max(0, len(parts) - (leading - 1))]
    if rest:
        parts.append(rest.replace(".", "/"))
    base = "/".join(parts)
    for cand in (base + ".py", base + "/__init__.py"):
        if cand in all_paths:
            return cand
    return None


def _framework(path: str, text: str) -> str:
    p = path.lower()
    if p.endswith(".py"):
        if "import pytest" in text or "from pytest" in text:
            return "pytest"
        if "unittest" in text:
            return "unittest"
        return "python"
    if p.endswith((".ts", ".tsx", ".js", ".jsx")):
        if "from 'vitest'" in text or 'from "vitest"' in text:
            return "vitest"
        if "@testing-library" in text:
            return "rtl"
        if "describe(" in text or "it(" in text:
            return "jest"
        return "js"
    if p.endswith(".go"):
        return "go-test"
    return "unknown"


async def handle_test_bank(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input") if isinstance(params.get("input"), dict) else {}
    repo_url = params.get("repo_url") or inp.get("repo_url")
    if not repo_url:
        return {"ok": False, "agent": "test_bank_builder_agent", "error": "repo_url is required"}

    tree = await fetch_tree(repo_url, max_items=600)
    if not tree.get("ok"):
        return {"ok": False, "agent": "test_bank_builder_agent", "error": tree.get("error")}

    test_items = [it for it in tree["items"] if any(g.search(it["path"]) for g in TEST_GLOBS)]
    # Cap at 60 to keep fetch cost bounded
    test_items = test_items[:60]
    paths = [it["path"] for it in test_items]
    contents = await fetch_files(repo_url, paths, branch=tree["repo"].get("branch"))

    all_paths = {it["path"] for it in tree["items"]}
    short_index: dict[str, str] = {}
    for p in all_paths:
        stem = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        short_index.setdefault(stem, p)

    tests: list[dict[str, Any]] = []
    covers_index: dict[str, list[str]] = {}
    for it in test_items:
        text = contents.get(it["path"], "")
        imports: set[str] = set()
        for pat in IMPORT_PATTERNS:
            for m in pat.finditer(text):
                imports.add(m.group(1))
        covers: list[str] = []
        for imp in imports:
            if not imp:
                continue
            if imp.startswith("."):
                rel = _resolve_relative(it["path"], imp, all_paths)
                if rel:
                    covers.append(rel)
                continue
            for cand in (imp, imp + ".py", imp.replace(".", "/") + ".py",
                         imp.replace(".", "/") + "/__init__.py",
                         imp + ".ts", imp + ".tsx", imp + ".js"):
                if cand in all_paths:
                    covers.append(cand)
                    break
            else:
                stem = imp.rsplit("/", 1)[-1].rsplit(".", 1)[-1]
                if stem in short_index:
                    covers.append(short_index[stem])
        covers = sorted(set(covers))[:20]
        tests.append({
            "path": it["path"],
            "size": it["size"],
            "framework": _framework(it["path"], text),
            "covers": covers,
        })
        for c in covers:
            covers_index.setdefault(c, []).append(it["path"])

    return {
        "ok": True,
        "agent": "test_bank_builder_agent",
        "repo": tree["repo"],
        "test_bank": {
            "tests": tests,
            "covers_index": covers_index,
            "totals": {
                "test_files": len(tests),
                "source_files_covered": len(covers_index),
                "frameworks": sorted({t["framework"] for t in tests}),
            },
        },
    }
