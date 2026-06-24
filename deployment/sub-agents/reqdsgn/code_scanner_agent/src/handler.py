"""code_scanner_agent — LLM-backed repo structural inventory.

Given a feature brief (and optionally a repo URL), fetches the repo's top-level
manifest files via the existing repo_fetch helper, infers module/route/schema/test
landmarks, and asks the LLM to produce a structured markdown inventory that
downstream stages (requirements/design/testcase/automation/gap) can cite.

Output keys merged into the run state:
    code_scan_md            (markdown inventory + scan notes)
    code_scan_inventory     (structured dict — modules/routes/schemas/tests)
    code_scan_repo          (repo metadata if a repo_url was provided)
"""
from __future__ import annotations

import json
import re
from typing import Any

import httpx

from llm import complete
from repo_fetch import parse_repo_url


SYSTEM_PROMPT = """You are the Code Scanner sub-agent of the PHTN.AI Req→Design→Test pipeline.
Your job is to read a feature brief plus (when available) a repository inventory and
produce a `code_scan.md` markdown document that downstream agents will use as
prior art.

Rules:
- Output ONLY the markdown document. No preamble, no explanations.
- Sections REQUIRED, in this order:
  1. `# Code Scan — <feature-name>`
  2. `## Repository Overview` (one short paragraph)
  3. `## Modules` (bulleted list, one line each: path + 1-line responsibility)
  4. `## Routes / Endpoints` (bulleted: HTTP method + path + handler module)
  5. `## Data Models / Schemas` (bulleted: name + storage + key fields)
  6. `## Existing Tests` (bulleted: file path + what it covers)
  7. `## Notable Gaps & Risks` (bulleted, factual; what's missing for the brief)
- Be CONCRETE. Cite real filenames, real paths, real symbol names from the
  inventory below. If something is unknown, say so explicitly — do NOT invent.
- Limit each section to at most 12 bullets. Bias toward signal over volume.
"""


_TOP_LEVEL_FILES = (
    "README.md",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "tsconfig.json",
    "openapi.json",
    "openapi.yaml",
    "pnpm-workspace.yaml",
)


async def _fetch_root_inventory(repo_url: str) -> dict[str, Any]:
    """Best-effort: pull GitHub root contents listing + a few manifest files."""
    parsed = parse_repo_url(repo_url)
    if not parsed:
        return {"ok": False, "error": "could not parse repo_url"}
    owner, repo, branch = parsed["owner"], parsed["repo"], parsed["branch"]
    out: dict[str, Any] = {
        "ok": True,
        "owner": owner,
        "repo": repo,
        "branch": branch,
        "tree": [],
        "manifests": {},
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        # GitHub tree listing (truncated up to 100k items by GitHub).
        # Try the parsed branch first, then fall back to master/main so we
        # don't silently return an empty inventory for repos that don't use the default.
        candidates = [branch] + [b for b in ("main", "master") if b != branch]
        r = None
        used_branch = branch
        try:
            for b in candidates:
                rr = await client.get(
                    f"https://api.github.com/repos/{owner}/{repo}/git/trees/{b}?recursive=1"
                )
                if rr.status_code == 200:
                    r, used_branch = rr, b
                    break
            if r is not None and r.status_code == 200:
                out["branch"] = used_branch
                branch = used_branch
                data = r.json()
                # Keep just the path + type, filter out node_modules etc.
                pruned = [
                    {"path": n["path"], "type": n.get("type", "blob")}
                    for n in data.get("tree", [])[:4000]
                    if not any(
                        seg in n["path"].split("/")
                        for seg in ("node_modules", ".git", "dist", "build", ".next", ".turbo")
                    )
                ]
                out["tree"] = pruned[:1500]
                out["tree_truncated"] = data.get("truncated", False)
        except Exception as e:  # noqa: BLE001
            out["tree_error"] = f"{type(e).__name__}: {e}"

        # Fetch known top-level manifests (raw.githubusercontent.com).
        for fname in _TOP_LEVEL_FILES:
            try:
                rr = await client.get(
                    f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{fname}"
                )
                if rr.status_code == 200 and rr.text.strip():
                    out["manifests"][fname] = rr.text[:8000]
            except Exception:  # noqa: BLE001
                pass
    return out


def _summarize_tree(tree: list[dict[str, str]]) -> dict[str, list[str]]:
    """Group the file tree into rough buckets for the LLM."""
    buckets: dict[str, list[str]] = {
        "modules": [],
        "routes": [],
        "schemas": [],
        "tests": [],
        "configs": [],
        "docs": [],
    }
    for entry in tree:
        if entry.get("type") != "blob":
            continue
        path = entry["path"]
        lower = path.lower()
        if re.search(r"(^|/)tests?/|_test\.|\.test\.|\.spec\.|tests?\.py$", lower):
            buckets["tests"].append(path)
        elif re.search(r"(routes?|controllers?|handlers?|endpoints?|api)/", lower):
            buckets["routes"].append(path)
        elif re.search(r"(models?|schemas?|entities)/|schema\.(sql|prisma|graphql)$", lower):
            buckets["schemas"].append(path)
        elif lower.endswith((".md", ".rst", ".adoc")):
            buckets["docs"].append(path)
        elif lower.endswith((".json", ".yaml", ".yml", ".toml", ".ini", ".env.example")):
            buckets["configs"].append(path)
        elif lower.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt")):
            buckets["modules"].append(path)
    # Cap each bucket so the LLM prompt stays small.
    return {k: v[:40] for k, v in buckets.items()}


async def handle_reqdsgn_code_scan(
    method: str, params: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    inp = params.get("input", params)
    repo_url = inp.get("repo_url") or params.get("repo_url") or ""
    brief = inp.get("feature_brief") or inp.get("brief") or params.get("feature_brief") or ""
    feature_name = inp.get("feature_name") or params.get("feature_name") or "new-feature"

    if not brief and not repo_url:
        return {
            "ok": False,
            "error": "code_scanner needs at least a feature_brief or a repo_url",
            "stage": "code_scan",
        }

    inventory: dict[str, Any] = {
        "modules": [],
        "routes": [],
        "schemas": [],
        "tests": [],
        "configs": [],
        "docs": [],
    }
    repo_info: dict[str, Any] | None = None
    repo_inv: dict[str, Any] | None = None
    manifests_block = "(no repo manifests fetched)"
    if repo_url:
        repo_inv = await _fetch_root_inventory(repo_url)
        if repo_inv.get("ok"):
            inventory = _summarize_tree(repo_inv["tree"])
            repo_info = {
                "owner": repo_inv["owner"],
                "repo": repo_inv["repo"],
                "branch": repo_inv["branch"],
                "file_count": len(repo_inv["tree"]),
                "truncated": repo_inv.get("tree_truncated", False),
            }
            manifests_block = "\n\n".join(
                f"### {name}\n```\n{body[:2000]}\n```"
                for name, body in repo_inv["manifests"].items()
            ) or "(no recognised manifest files found at repo root)"
        else:
            manifests_block = f"(repo fetch failed: {repo_inv.get('error') or repo_inv.get('tree_error') or 'unknown'})"

    inv_block = json.dumps(inventory, indent=2)[:6000]
    user = f"""Feature name: {feature_name}

Feature brief:
{brief or "(none — derive what's needed purely from the repo inventory below)"}

Repository structural inventory (grouped paths, capped to 40 per group):
```json
{inv_block}
```

Top-level repo manifests (truncated):
{manifests_block}

Produce the final code_scan.md document now, following the rules in the system prompt."""

    res = await complete(system=SYSTEM_PROMPT, user=user, max_tokens=2048)
    if not res["ok"]:
        return {
            "ok": False,
            "error": res.get("error", "LLM failed"),
            "stage": "code_scan",
        }

    return {
        "ok": True,
        "stage": "code_scan",
        "feature_name": feature_name,
        "code_scan_md": res["text"],
        "code_scan_inventory": inventory,
        "code_scan_repo": repo_info,
        "filename": "code_scan.md",
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
