"""feature_graph_builder_agent — real impl.

Uses an LLM to extract user-facing features from the repo's file tree and
key documentation (README, docs/), and maps each feature → owning files.
"""
from __future__ import annotations

import json
import re
from typing import Any

from github_api import fetch_files, fetch_tree
from llm import complete

DOC_CANDIDATES = ["README.md", "readme.md", "docs/README.md", "docs/index.md", "docs/architecture.md"]


def _safe_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return None


async def handle_feature_graph(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input") if isinstance(params.get("input"), dict) else {}
    repo_url = params.get("repo_url") or inp.get("repo_url")
    if not repo_url:
        return {"ok": False, "agent": "feature_graph_builder_agent", "error": "repo_url is required"}

    tree = await fetch_tree(repo_url, max_items=400)
    if not tree.get("ok"):
        return {"ok": False, "agent": "feature_graph_builder_agent", "error": tree.get("error")}

    file_list = [it["path"] for it in tree["items"]]
    docs = await fetch_files(repo_url, DOC_CANDIDATES, branch=tree["repo"].get("branch"))
    doc_blob = "\n\n".join(f"### {p}\n{t[:3000]}" for p, t in docs.items()) or "(no docs found)"

    sys_prompt = (
        "You analyse software repositories to extract a feature graph. Given a repo file tree and "
        "key docs, identify 4-10 user-facing features. For each feature, list the source files "
        "(from the provided tree) that implement it. Return STRICT JSON only:\n"
        '{"features": [{"id": "feat_login", "name": "User login", "summary": "...", "files": ["path/a.py", ...]}]}'
    )
    user_prompt = (
        f"Repo: {tree['repo']['owner']}/{tree['repo']['repo']}\n\n"
        f"--- DOCS ---\n{doc_blob[:6000]}\n\n"
        f"--- FILE TREE ({len(file_list)} files, first 200 shown) ---\n"
        + "\n".join(file_list[:200])
    )
    resp = await complete(sys_prompt, user_prompt, max_tokens=2500)
    parsed = _safe_json(resp.get("text", "")) or {"features": []}
    features = parsed.get("features", []) if isinstance(parsed, dict) else []

    # Build reverse map: file → [feature ids]
    file_to_features: dict[str, list[str]] = {}
    for f in features:
        for p in f.get("files", []) or []:
            file_to_features.setdefault(p, []).append(f.get("id") or f.get("name") or "?")

    return {
        "ok": True,
        "agent": "feature_graph_builder_agent",
        "repo": tree["repo"],
        "feature_graph": {
            "features": features,
            "file_to_features": file_to_features,
            "totals": {"features": len(features), "files_mapped": len(file_to_features)},
        },
        "llm_ok": bool(resp.get("ok")),
        "llm_error": resp.get("error"),
        "parsed_ok": bool(parsed and parsed.get("features")),
        "model": resp.get("model"),
        "usage": resp.get("usage"),
    }
