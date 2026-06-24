"""Design generator — LLM-backed.

Reads requirements_md from upstream state + PHTN.AI design.template.md + relevant global
specs (API, PYTHON, TYPESCRIPT, CODING) and produces a design.md plus an OpenAPI
JSON skeleton when the feature has an API surface.
"""
from __future__ import annotations

import json
import re
from typing import Any

from llm import complete, load_spec


SYSTEM_PREAMBLE = """You are the Design sub-agent of the PHTN.AI Req→Design→Test pipeline.
You produce a complete design.md document AND an OpenAPI 3.0 JSON spec (when the feature has an HTTP API),
strictly following the PHTN.AI design template and the relevant global engineering specs included below.

Rules:
- Output a single response with TWO clearly delimited sections:
  1. `===DESIGN.MD===` followed by the markdown design doc
  2. `===OPENAPI.JSON===` followed by a fenced ```json``` block containing a valid OpenAPI 3.0 document
- If the feature does not expose an HTTP API, still emit the OPENAPI.JSON section with `{"openapi": "3.0.3", "paths": {}}` and a note in the design doc.
- Cite REQ-/US- ids from the requirements in your design.
- Include sequence diagrams (as mermaid code blocks) for any non-trivial flow.
- Be concrete with data shapes, error responses, idempotency, authn, observability hooks.

Below is the PHTN.AI design template you must conform to, then the relevant global specs:

---
"""


def _split_response(text: str) -> tuple[str, dict[str, Any] | None, str]:
    """Returns (design_md, openapi_obj_or_none, openapi_raw)."""
    design_part = text
    openapi_obj = None
    openapi_raw = ""
    if "===OPENAPI.JSON===" in text:
        design_part, _, oa = text.partition("===OPENAPI.JSON===")
        design_part = design_part.replace("===DESIGN.MD===", "").strip()
        m = re.search(r"```json\s*(.*?)```", oa, re.DOTALL)
        openapi_raw = (m.group(1).strip() if m else oa.strip())
        try:
            openapi_obj = json.loads(openapi_raw)
        except Exception:  # noqa: BLE001
            openapi_obj = None
    else:
        design_part = text.replace("===DESIGN.MD===", "").strip()
    return design_part, openapi_obj, openapi_raw


async def handle_reqdsgn_design(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input", params)
    requirements_md = params.get("requirements_md") or inp.get("requirements_md", "")
    feature_name = params.get("feature_name") or inp.get("feature_name") or "new-feature"
    repo_design_md = params.get("repo_design_md") or inp.get("repo_design_md", "")
    repo_openapi_json = params.get("repo_openapi_json") or inp.get("repo_openapi_json")

    if not requirements_md:
        return {"ok": False, "error": "design_agent requires upstream requirements_md", "stage": "design"}

    template = load_spec("design.template.md")
    api_spec = load_spec("global/API-SPEC.md")
    python_spec = load_spec("global/PYTHON-SPEC.md")
    coding_spec = load_spec("global/DUTCHSPEC.md")  # upstream filename retained; in-prompt label is CODING-SPEC

    system = (
        SYSTEM_PREAMBLE
        + template
        + "\n\n--- API-SPEC.md ---\n" + api_spec[:4000]
        + "\n\n--- CODING-SPEC.md ---\n" + coding_spec[:4000]
        + "\n\n--- PYTHON-SPEC.md ---\n" + python_spec[:3000]
    )

    prior_art = ""
    if repo_design_md:
        prior_art += f"\n\nExisting design.md in the repo (prior art — extend/supersede; do not silently drop existing decisions):\n\n```markdown\n{repo_design_md[:6000]}\n```"
    if repo_openapi_json:
        import json as _json
        prior_art += f"\n\nExisting openapi.json in the repo (prior art — keep operationIds stable when extending):\n\n```json\n{_json.dumps(repo_openapi_json, indent=2)[:4000]}\n```"

    user = f"""Feature: {feature_name}

Approved requirements.md:

{requirements_md}{prior_art}

Produce the design.md and OpenAPI JSON now, using the delimiters specified above."""

    res = await complete(system=system, user=user, max_tokens=6144)
    if not res["ok"]:
        return {"ok": False, "error": res.get("error", "LLM failed"), "stage": "design"}

    design_md, openapi_obj, openapi_raw = _split_response(res["text"])

    return {
        "ok": True,
        "stage": "design",
        "feature_name": feature_name,
        "design_md": design_md,
        "openapi_json": openapi_obj or {"openapi": "3.0.3", "paths": {}, "_unparsed": openapi_raw[:2000]},
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
