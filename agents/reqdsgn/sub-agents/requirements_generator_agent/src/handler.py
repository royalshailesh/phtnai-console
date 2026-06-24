"""Requirements generator — LLM-backed.

Loads the PHTN.AI requirements.template.md as the system prompt and asks the LLM to
produce a fully-filled requirements.md for the given feature brief. If the input
includes a repo_url, existing requirements.md (if any) is included as prior art.
"""
from __future__ import annotations

from typing import Any

from llm import complete, load_spec
from repo_fetch import fetch_repo_artifacts


SYSTEM_PREAMBLE = """You are the Requirements sub-agent of the PHTN.AI Req→Design→Test pipeline.
You write production-grade requirements.md documents following the exact PHTN.AI requirements template structure shown below.

Rules:
- Output ONLY the final markdown file — no explanations, no preamble, no code fences around the whole doc.
- Fill every bracketed placeholder with concrete, plausible content derived from the feature brief.
- Include explicit, numbered acceptance criteria (REQ-001, REQ-002, …) and user stories (US-001, …).
- Be specific. Prefer concrete examples over hand-waving.
- Keep the markdown render-clean.

Below is the PHTN.AI requirements template you must conform to:

---
"""


async def handle_reqdsgn_requirements(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input", params)
    brief = inp.get("feature_brief") or inp.get("brief") or ""
    repo_url = inp.get("repo_url")
    feature_name = inp.get("feature_name") or "new-feature"

    existing = ""
    repo_info: dict[str, Any] | None = None
    if repo_url:
        fetched = await fetch_repo_artifacts(repo_url, feat=feature_name)
        if fetched.get("ok"):
            repo_info = {"repo": fetched["repo"], "summary": fetched["summary"]}
            req_txt = fetched["found"].get("requirements")
            if req_txt:
                existing = f"\n\nExisting requirements.md in the repo (use as prior art; supersede or extend):\n\n```markdown\n{req_txt[:6000]}\n```"

    if not brief and not existing:
        return {"ok": False, "error": "requirements_agent needs a feature_brief or a repo_url with discoverable requirements.md"}

    template = load_spec("requirements.template.md")
    system = SYSTEM_PREAMBLE + template

    user = f"""Feature name: {feature_name}

Feature brief:
{brief or '(none — derive from existing repo artifacts)'}{existing}

Produce the final requirements.md now."""

    res = await complete(system=system, user=user, max_tokens=4096)
    if not res["ok"]:
        return {"ok": False, "error": res.get("error", "LLM failed"), "stage": "requirements"}

    # Propagate any other repo-fetched artifacts (design.md, openapi.json) downstream
    # so design_agent / testcase_agent can use them as prior art. The super-agent
    # merges every key in this dict into the shared state map.
    out = {
        "ok": True,
        "stage": "requirements",
        "feature_name": feature_name,
        "requirements_md": res["text"],
        "repo": repo_info,
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
    if repo_url:
        fetched_found = (fetched.get("found") if 'fetched' in locals() else {}) or {}
        if fetched_found.get("design"):
            out["repo_design_md"] = fetched_found["design"]
        if fetched_found.get("openapi"):
            import json as _json
            raw = fetched_found["openapi"]
            try:
                out["repo_openapi_json"] = _json.loads(raw)
            except Exception:
                out["repo_openapi_raw"] = raw[:8000]
    return out
