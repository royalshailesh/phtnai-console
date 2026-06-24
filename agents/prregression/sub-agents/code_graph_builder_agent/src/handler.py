"""code_graph_builder_agent — real impl.

Walks the repo tree, fetches a bounded sample of source files, and builds a
lightweight code graph: nodes = files, edges = import relationships. Uses
regex to keep it language-agnostic and dependency-free.
"""
from __future__ import annotations

import re
from typing import Any

from github_api import fetch_files, fetch_tree

IMPORT_PATTERNS = [
    re.compile(r"^\s*from\s+([\w\.]+)\s+import\s+", re.MULTILINE),  # python
    re.compile(r"^\s*import\s+([\w\.]+)", re.MULTILINE),             # python / js
    re.compile(r"""import\s+(?:[\w*{}\s,]+from\s+)?['"]([^'"]+)['"]""", re.MULTILINE),  # js/ts
    re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)""", re.MULTILINE),  # node
]

SOURCE_EXTS = (".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java")


async def handle_code_graph(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input") if isinstance(params.get("input"), dict) else {}
    repo_url = params.get("repo_url") or inp.get("repo_url")
    if not repo_url:
        return {"ok": False, "agent": "code_graph_builder_agent", "error": "repo_url is required"}

    tree = await fetch_tree(repo_url, max_items=400)
    if not tree.get("ok"):
        return {"ok": False, "agent": "code_graph_builder_agent", "error": tree.get("error")}

    src_items = [it for it in tree["items"] if it["path"].endswith(SOURCE_EXTS) and it["size"] < 50_000]
    # Sample up to 80 source files to stay within rate limits + LLM-free budget.
    sample = src_items[:80]
    paths = [it["path"] for it in sample]
    contents = await fetch_files(repo_url, paths, branch=tree["repo"].get("branch"))

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    imports_by_file: dict[str, list[str]] = {}
    for it in sample:
        path = it["path"]
        text = contents.get(path, "")
        seen: set[str] = set()
        for pat in IMPORT_PATTERNS:
            for m in pat.finditer(text):
                tgt = m.group(1)
                if tgt and tgt not in seen:
                    seen.add(tgt)
        imports_by_file[path] = sorted(seen)[:30]
        nodes.append({"path": path, "size": it["size"], "imports": imports_by_file[path]})

    # Build edges: file -> file when imported module path matches another file's path.
    path_set = {p for p in paths}
    short_index: dict[str, str] = {}
    for p in paths:
        stem = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        short_index.setdefault(stem, p)
    for src, imps in imports_by_file.items():
        for imp in imps:
            target = None
            # Try direct path match
            for cand in (imp, imp + ".py", imp.replace(".", "/") + ".py", imp + ".ts", imp + ".tsx", imp + ".js"):
                if cand in path_set:
                    target = cand
                    break
            if not target:
                stem = imp.rsplit("/", 1)[-1].rsplit(".", 1)[-1]
                if stem in short_index and short_index[stem] != src:
                    target = short_index[stem]
            if target:
                edges.append({"from": src, "to": target, "kind": "import"})

    # Reverse-dependency index: for each file, who imports it?
    dependents: dict[str, list[str]] = {}
    for e in edges:
        dependents.setdefault(e["to"], []).append(e["from"])

    return {
        "ok": True,
        "agent": "code_graph_builder_agent",
        "repo": tree["repo"],
        "code_graph": {
            "nodes": nodes,
            "edges": edges,
            "dependents": dependents,
            "totals": {
                "files_sampled": len(nodes),
                "files_in_tree": tree["total"],
                "edges": len(edges),
                "truncated": tree.get("truncated", False),
            },
        },
    }
