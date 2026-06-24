"""pr_diff_analyzer_agent — real impl.

Pulls the PR file list from GitHub, computes per-language churn, classifies
files (source/test/config/doc), and asks an LLM to summarize the risk profile.
"""
from __future__ import annotations

import os
from typing import Any

from github_api import fetch_pr_files
from llm import complete


def _classify(path: str) -> str:
    p = path.lower()
    if any(seg in p for seg in ("test_", "/tests/", ".test.", ".spec.", "__tests__")):
        return "test"
    if p.endswith((".md", ".rst", ".txt")) or "/docs/" in p:
        return "doc"
    if p.endswith((".yaml", ".yml", ".json", ".toml", ".ini", ".cfg")) or "config" in p:
        return "config"
    if p.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".rb", ".php", ".c", ".cpp", ".h")):
        return "source"
    return "other"


def _language(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return {
        ".py": "python", ".ts": "typescript", ".tsx": "typescript", ".js": "javascript",
        ".jsx": "javascript", ".go": "go", ".rs": "rust", ".java": "java", ".rb": "ruby",
        ".php": "php", ".c": "c", ".cpp": "c++", ".h": "c", ".md": "markdown",
        ".yaml": "yaml", ".yml": "yaml", ".json": "json", ".toml": "toml",
    }.get(ext, "other")


async def handle_pr_diff(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input") if isinstance(params.get("input"), dict) else {}
    repo_url = params.get("repo_url") or inp.get("repo_url")
    pr_number = params.get("pr_number") or inp.get("pr_number")
    if not repo_url or pr_number is None:
        return {
            "ok": False,
            "agent": "pr_diff_analyzer_agent",
            "error": "repo_url and pr_number are required",
        }
    try:
        pr_number = int(pr_number)
    except (TypeError, ValueError):
        return {"ok": False, "agent": "pr_diff_analyzer_agent", "error": f"pr_number not an int: {pr_number!r}"}

    fetched = await fetch_pr_files(repo_url, pr_number)
    if not fetched.get("ok"):
        return {"ok": False, "agent": "pr_diff_analyzer_agent", "error": fetched.get("error"), "github": fetched}

    files = fetched["files"]
    classified = [{**f, "kind": _classify(f["filename"]), "language": _language(f["filename"])} for f in files]
    by_kind: dict[str, int] = {}
    by_lang: dict[str, int] = {}
    for f in classified:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        by_lang[f["language"]] = by_lang.get(f["language"], 0) + 1

    changed_paths = [f["filename"] for f in classified if f["kind"] in ("source", "config")]
    test_paths = [f["filename"] for f in classified if f["kind"] == "test"]

    # LLM risk summary
    prompt_lines = [f"- {f['filename']} (+{f['additions']}/-{f['deletions']}, {f['status']}, {f['kind']})"
                    for f in classified[:60]]
    summary = await complete(
        system=(
            "You are a senior code-reviewer. Given a list of files changed in a pull request, "
            "produce a concise risk summary (3-6 bullets) covering: blast radius, hotspots, "
            "test coverage gap, suggested manual checks. Output plain markdown, no preamble."
        ),
        user=(
            f"Repo: {fetched['repo']['owner']}/{fetched['repo']['repo']} PR #{pr_number}\n"
            f"Totals: {fetched['totals']}\n"
            f"By kind: {by_kind}\n"
            f"Files:\n" + "\n".join(prompt_lines)
        ),
        max_tokens=800,
    )

    return {
        "ok": True,
        "agent": "pr_diff_analyzer_agent",
        "repo": fetched["repo"],
        "pr_number": pr_number,
        "totals": fetched["totals"],
        "by_kind": by_kind,
        "by_language": by_lang,
        "changed_files": changed_paths,
        "changed_test_files": test_paths,
        "files": classified,
        "risk_summary_md": summary.get("text", ""),
        "llm_ok": bool(summary.get("ok")),
        "llm_error": summary.get("error"),
        "github_truncated": fetched.get("truncated", False),
        "model": summary.get("model"),
        "usage": summary.get("usage"),
    }
