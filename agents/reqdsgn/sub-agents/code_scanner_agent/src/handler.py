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

import asyncio
import json
import re
from typing import Any

import httpx

from llm import complete
from repo_fetch import fetch_repo_artifacts, gh_headers, parse_repo_url


# --- Deep-scan tuning (bounded so unauthenticated GitHub rate limits survive) ---
MAX_SCAN_FILES = 12          # how many UI-relevant source files to fetch contents for
MAX_FILE_CHARS = 16000       # per-file content cap
MAX_TOTAL_CHARS = 120000     # aggregate content cap across all scanned files
SCAN_CONCURRENCY = 6

_UI_EXT = (".tsx", ".jsx", ".vue", ".svelte", ".ts", ".js", ".astro", ".mjs", ".cjs")
_UI_DIR_SEGMENTS = (
    "pages", "page", "routes", "route", "views", "view",
    "screens", "screen", "components", "component", "app", "src",
)
_EXCLUDE_FILE_RE = re.compile(
    r"(\.d\.ts$|\.test\.|\.spec\.|\.stories\.|\.config\.|"
    r"vite-env|setuptests|/__mocks__/|/__tests__/|\.min\.js$)",
    re.IGNORECASE,
)


def _lang_for(path: str) -> str:
    p = path.lower()
    if p.endswith((".tsx", ".jsx")):
        return "tsx"
    if p.endswith((".ts", ".mts", ".cts")):
        return "ts"
    if p.endswith((".js", ".mjs", ".cjs")):
        return "js"
    if p.endswith(".vue"):
        return "vue"
    if p.endswith(".svelte"):
        return "svelte"
    if p.endswith(".astro"):
        return "astro"
    return "text"


def _ui_score(path: str) -> int:
    """Higher = more likely a meaningful UI surface worth generating tests for.
    Returns -1 for files that should be skipped entirely."""
    lower = path.lower()
    if not lower.endswith(_UI_EXT):
        return -1
    if _EXCLUDE_FILE_RE.search("/" + lower):
        return -1
    segs = lower.split("/")
    base = segs[-1]
    score = 0
    # Pages / routes are the strongest user-journey signals.
    if any(s in segs for s in ("pages", "page", "routes", "route", "views", "view", "screens", "screen")):
        score += 100
    if any(s in segs for s in ("components", "component")):
        score += 40
    # Top-level app entry points.
    if base in ("app.tsx", "app.jsx", "app.ts", "app.js", "app.vue", "app.svelte",
                "index.tsx", "main.tsx", "main.ts", "routes.tsx", "router.tsx"):
        score += 60
    if "src" in segs:
        score += 10
    # Prefer shallower files (closer to the surface).
    score -= len(segs)
    return score


def _select_ui_files(tree: list[dict[str, str]], limit: int) -> list[str]:
    scored: list[tuple[int, str]] = []
    for entry in tree:
        if entry.get("type") != "blob":
            continue
        path = entry["path"]
        s = _ui_score(path)
        if s >= 0:
            scored.append((s, path))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [p for _, p in scored[:limit]]


async def _fetch_file_contents(
    owner: str, repo: str, branch: str, paths: list[str]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Fetch raw file contents for the selected paths, bounded by size + rate
    limits. Returns (scanned_files, notes). Degrades gracefully: on a 403/429
    (rate limit) it stops early and records a note rather than failing the run."""
    scanned: list[dict[str, Any]] = []
    notes: list[str] = []
    total = 0
    headers = gh_headers()
    sem = asyncio.Semaphore(SCAN_CONCURRENCY)
    rate_limited = {"hit": False}

    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, headers=headers) as client:
        async def fetch_one(path: str) -> dict[str, Any] | None:
            if rate_limited["hit"]:
                return None
            url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
            try:
                async with sem:
                    rr = await client.get(url)
            except Exception as e:  # noqa: BLE001
                notes.append(f"fetch error for {path}: {type(e).__name__}")
                return None
            if rr.status_code in (403, 429):
                rate_limited["hit"] = True
                notes.append(f"rate-limited fetching {path} (HTTP {rr.status_code}); scan truncated")
                return None
            if rr.status_code != 200 or not rr.text.strip():
                return None
            text = rr.text
            return {
                "path": path,
                "language": _lang_for(path),
                "content": text[:MAX_FILE_CHARS],
                "bytes": len(text),
                "truncated": len(text) > MAX_FILE_CHARS,
            }

        results = await asyncio.gather(*(fetch_one(p) for p in paths))

    for item in results:
        if not item:
            continue
        if total + len(item["content"]) > MAX_TOTAL_CHARS:
            notes.append(f"aggregate content cap reached; skipped {item['path']}")
            continue
        total += len(item["content"])
        scanned.append(item)
    return scanned, notes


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


async def _fetch_root_inventory(repo_url: str, branch_override: str = "") -> dict[str, Any]:
    """Best-effort: pull GitHub root contents listing + a few manifest files.

    An explicit ``branch_override`` (from the run input) takes precedence over
    any branch embedded in the URL; the master/main fallback still applies.
    """
    parsed = parse_repo_url(repo_url)
    if not parsed:
        return {"ok": False, "error": "could not parse repo_url"}
    owner, repo, branch = parsed["owner"], parsed["repo"], parsed["branch"]
    if branch_override.strip():
        branch = branch_override.strip()
    out: dict[str, Any] = {
        "ok": True,
        "owner": owner,
        "repo": repo,
        "branch": branch,
        "tree": [],
        "manifests": {},
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=gh_headers()) as client:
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
    branch_input = inp.get("branch") or params.get("branch") or ""
    mode = (inp.get("mode") or params.get("mode") or "feature").lower()
    is_codebase = mode == "codebase"

    if is_codebase and not repo_url:
        return {
            "ok": False,
            "error": "codebase scan mode requires a repo_url",
            "stage": "code_scan",
        }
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
    scanned_files: list[dict[str, Any]] = []
    scan_notes: list[str] = []
    prior_art: dict[str, str] = {}
    if repo_url:
        repo_inv = await _fetch_root_inventory(repo_url, branch_override=branch_input)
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

            # Codebase mode: fetch actual UI-relevant source contents so the
            # downstream stages can generate per-file test cases + Playwright.
            if is_codebase:
                # Derive a feature_name from the repo when the caller didn't set one.
                if feature_name in ("", "new-feature"):
                    feature_name = repo_inv["repo"]
                candidates = _select_ui_files(repo_inv["tree"], MAX_SCAN_FILES)
                if candidates:
                    scanned_files, scan_notes = await _fetch_file_contents(
                        repo_inv["owner"], repo_inv["repo"], repo_inv["branch"], candidates
                    )
                if not scanned_files:
                    scan_notes.append(
                        "no UI source files could be fetched (empty repo, "
                        "non-UI project, or rate-limited)"
                    )

                # Load any existing design.md / openapi.json (and requirements.md)
                # in the target repo as prior-art so downstream stages build on
                # the repo's own intended design instead of re-deriving it.
                try:
                    art = await fetch_repo_artifacts(
                        repo_url, branch=repo_inv["branch"]
                    )
                    if art.get("ok"):
                        for key in ("requirements", "design", "openapi"):
                            body = art.get("found", {}).get(key)
                            if body and body.strip():
                                prior_art[key] = body
                    if prior_art:
                        scan_notes.append(
                            "loaded prior-art from repo: " + ", ".join(sorted(prior_art))
                        )
                except Exception as e:  # noqa: BLE001
                    scan_notes.append(f"prior-art fetch failed: {type(e).__name__}: {e}")
        else:
            manifests_block = f"(repo fetch failed: {repo_inv.get('error') or repo_inv.get('tree_error') or 'unknown'})"
            if is_codebase:
                return {
                    "ok": False,
                    "error": f"could not read repo: {repo_inv.get('error') or repo_inv.get('tree_error') or 'unknown'}",
                    "stage": "code_scan",
                }

    # Codebase mode summarizes the actual files it pulled so the inventory the LLM
    # sees reflects real fetched source, not just the tree.
    if is_codebase and scanned_files:
        manifests_block = (manifests_block + "\n\n" if manifests_block else "") + "\n\n".join(
            f"### {f['path']} ({f['language']})\n```{f['language']}\n{f['content'][:1800]}\n```"
            for f in scanned_files[:6]
        )

    inv_block = json.dumps(inventory, indent=2)[:6000]
    # Prior-art is a codebase-mode-only concern; feature mode's prompt stays
    # exactly as before (no extra section injected).
    prior_art_section = ""
    if is_codebase:
        prior_art_block = "\n\n".join(
            f"### existing {name} (prior-art from the repo)\n```\n{body[:3000]}\n```"
            for name, body in prior_art.items()
        ) or "(no existing requirements/design/openapi prior-art found in the repo)"
        prior_art_section = (
            "\n\nExisting design/requirements/openapi documents already in the repo "
            "(treat as authoritative prior-art — align the inventory with them rather "
            f"than contradicting):\n{prior_art_block}"
        )
    user = f"""Feature name: {feature_name}

Feature brief:
{brief or "(none — derive what's needed purely from the repo inventory below)"}

Repository structural inventory (grouped paths, capped to 40 per group):
```json
{inv_block}
```

Top-level repo manifests (truncated):
{manifests_block}{prior_art_section}

Produce the final code_scan.md document now, following the rules in the system prompt."""

    res = await complete(system=SYSTEM_PROMPT, user=user, max_tokens=2048)
    if not res["ok"]:
        return {
            "ok": False,
            "error": res.get("error", "LLM failed"),
            "stage": "code_scan",
        }

    out: dict[str, Any] = {
        "ok": True,
        "stage": "code_scan",
        "scan_mode": mode,
        "feature_name": feature_name,
        "code_scan_md": res["text"],
        "code_scan_inventory": inventory,
        "code_scan_repo": repo_info,
        "filename": "code_scan.md",
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
    if is_codebase:
        out["scanned_files"] = scanned_files
        out["scanned_file_count"] = len(scanned_files)
        out["scan_notes"] = scan_notes
        out["prior_art"] = prior_art
        out["prior_art_found"] = sorted(prior_art)
    return out
