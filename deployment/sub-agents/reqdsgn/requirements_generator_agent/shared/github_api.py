"""GitHub REST API helpers — PR files, tree listing, single-file fetch.

Best-effort: unauthenticated for public repos, opportunistically uses GITHUB_TOKEN
env var if present (raises rate limit 60/hr → 5000/hr).
"""
from __future__ import annotations

import os
import re
from typing import Any

import httpx

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"


def _headers() -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def parse_repo(url: str) -> dict[str, str] | None:
    m = re.match(r"https?://github\.com/([^/]+)/([^/?#]+)(?:/tree/([^/?#]+))?", url)
    if not m:
        return None
    owner, repo, branch = m.group(1), m.group(2).removesuffix(".git"), m.group(3) or ""
    return {"owner": owner, "repo": repo, "branch": branch}


async def fetch_default_branch(client: httpx.AsyncClient, owner: str, repo: str) -> str:
    try:
        r = await client.get(f"{API}/repos/{owner}/{repo}", headers=_headers(), timeout=15.0)
        if r.status_code == 200:
            return r.json().get("default_branch") or "main"
    except Exception:  # noqa: BLE001
        pass
    return "main"


async def fetch_pr_files(repo_url: str, pr_number: int, max_pages: int = 10) -> dict[str, Any]:
    """List files touched by a pull request via /repos/:o/:r/pulls/:n/files (paginated)."""
    info = parse_repo(repo_url)
    if not info:
        return {"ok": False, "error": f"unparseable repo url: {repo_url}", "files": []}
    data: list[dict[str, Any]] = []
    truncated = False
    async with httpx.AsyncClient() as client:
        for page in range(1, max_pages + 1):
            url = f"{API}/repos/{info['owner']}/{info['repo']}/pulls/{pr_number}/files?per_page=100&page={page}"
            try:
                r = await client.get(url, headers=_headers(), timeout=30.0)
                if r.status_code != 200:
                    return {
                        "ok": False,
                        "error": f"github status {r.status_code}: {r.text[:200]}",
                        "files": [],
                        "repo": info,
                        "pr_number": pr_number,
                    }
                page_data = r.json()
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "error": f"{type(e).__name__}: {e}", "files": [], "repo": info}
            if not page_data:
                break
            data.extend(page_data)
            if len(page_data) < 100:
                break
            if page == max_pages:
                truncated = True
        files = [
            {
                "filename": f.get("filename"),
                "status": f.get("status"),
                "additions": f.get("additions", 0),
                "deletions": f.get("deletions", 0),
                "changes": f.get("changes", 0),
                "patch": (f.get("patch") or "")[:4000],
            }
            for f in data
        ]
        return {
            "ok": True,
            "repo": info,
            "pr_number": pr_number,
            "files": files,
            "truncated": truncated,
            "totals": {
                "files": len(files),
                "additions": sum(f["additions"] for f in files),
                "deletions": sum(f["deletions"] for f in files),
            },
        }


async def fetch_tree(repo_url: str, max_items: int = 400) -> dict[str, Any]:
    """List the full file tree of a repo (recursive). Truncated by GitHub at ~100k items."""
    info = parse_repo(repo_url)
    if not info:
        return {"ok": False, "error": f"unparseable repo url: {repo_url}", "items": []}
    async with httpx.AsyncClient() as client:
        branch = info["branch"] or await fetch_default_branch(client, info["owner"], info["repo"])
        url = f"{API}/repos/{info['owner']}/{info['repo']}/git/trees/{branch}?recursive=1"
        try:
            r = await client.get(url, headers=_headers(), timeout=30.0)
            if r.status_code != 200:
                return {"ok": False, "error": f"github status {r.status_code}", "items": [], "repo": info}
            data = r.json()
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"{type(e).__name__}: {e}", "items": [], "repo": info}
        items = [
            {"path": t.get("path"), "type": t.get("type"), "size": t.get("size", 0)}
            for t in (data.get("tree") or [])
            if t.get("type") == "blob"
        ][:max_items]
        return {
            "ok": True,
            "repo": {**info, "branch": branch},
            "items": items,
            "truncated": bool(data.get("truncated")),
            "total": len(items),
        }


async def fetch_files(repo_url: str, paths: list[str], branch: str | None = None) -> dict[str, str]:
    """Fetch raw text for each given path; returns {path: text}. Missing files skipped."""
    info = parse_repo(repo_url)
    if not info:
        return {}
    out: dict[str, str] = {}
    async with httpx.AsyncClient() as client:
        br = branch or info["branch"] or await fetch_default_branch(client, info["owner"], info["repo"])
        for p in paths:
            try:
                r = await client.get(
                    f"{RAW}/{info['owner']}/{info['repo']}/{br}/{p.lstrip('/')}",
                    timeout=15.0,
                    follow_redirects=True,
                )
                if r.status_code == 200 and len(r.text) < 200_000:
                    out[p] = r.text
            except Exception:  # noqa: BLE001
                continue
    return out
