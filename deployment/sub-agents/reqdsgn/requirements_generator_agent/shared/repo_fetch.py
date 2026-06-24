"""Best-effort fetcher for a GitHub repo URL → existing spec artifacts.

Given a repo URL like https://github.com/<org>/<repo> (optionally with /tree/<branch>/<path>),
fetch candidate spec files (requirements.md, design.md, openapi.json) via the raw.githubusercontent.com
CDN. Returns whatever it can find; missing files are simply omitted.
"""
from __future__ import annotations

import re
from typing import Any

import httpx

CANDIDATES_REQUIREMENTS = [
    "specs/features/{feat}/requirements.md",
    "{feat}/requirements.md",
    "requirements.md",
    "REQUIREMENTS.md",
    "docs/requirements.md",
]
CANDIDATES_DESIGN = [
    "specs/features/{feat}/design.md",
    "{feat}/design.md",
    "design.md",
    "DESIGN.md",
    "docs/design.md",
]
CANDIDATES_OPENAPI = [
    "specs/features/{feat}/openapi.json",
    "openapi.json",
    "openapi.yaml",
    "docs/openapi.json",
]


def parse_repo_url(url: str) -> dict[str, Any] | None:
    """Return {owner, repo, branch, subpath, feat} or None if not a github url."""
    m = re.match(r"https?://github\.com/([^/]+)/([^/?#]+)(?:/tree/([^/?#]+)(/.*)?)?", url)
    if not m:
        return None
    owner, repo, branch, subpath = m.group(1), m.group(2).removesuffix(".git"), m.group(3), m.group(4)
    feat = (subpath or "").strip("/").split("/")[-1] if subpath else ""
    return {
        "owner": owner,
        "repo": repo,
        "branch": branch or "main",
        "subpath": (subpath or "").strip("/"),
        "feat": feat,
    }


async def _try_fetch(client: httpx.AsyncClient, owner: str, repo: str, branch: str, path: str) -> str | None:
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path.lstrip('/')}"
    try:
        r = await client.get(url, timeout=10.0, follow_redirects=True)
        if r.status_code == 200 and r.text.strip():
            return r.text
    except Exception:  # noqa: BLE001
        pass
    return None


async def fetch_repo_artifacts(repo_url: str, feat: str | None = None) -> dict[str, Any]:
    """Returns {ok, repo, found: {requirements, design, openapi}, attempted: [...]}"""
    info = parse_repo_url(repo_url)
    if not info:
        return {"ok": False, "error": f"not a parseable github URL: {repo_url}"}
    feat = feat or info["feat"] or ""
    found: dict[str, str] = {}
    attempted: list[str] = []

    async with httpx.AsyncClient() as client:
        for key, paths in (
            ("requirements", CANDIDATES_REQUIREMENTS),
            ("design", CANDIDATES_DESIGN),
            ("openapi", CANDIDATES_OPENAPI),
        ):
            for tmpl in paths:
                rel = tmpl.format(feat=feat)
                if info["subpath"]:
                    rel = f"{info['subpath']}/{rel}" if not rel.startswith(info["subpath"]) else rel
                attempted.append(rel)
                txt = await _try_fetch(client, info["owner"], info["repo"], info["branch"], rel)
                if txt:
                    found[key] = txt
                    break
    return {
        "ok": True,
        "repo": info,
        "found": found,
        "attempted": attempted,
        "summary": f"{len(found)}/3 artifacts found in {info['owner']}/{info['repo']}@{info['branch']}",
    }
