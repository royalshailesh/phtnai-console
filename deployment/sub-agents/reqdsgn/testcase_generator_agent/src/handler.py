"""Test-case generator — LLM-backed.

Implements Stage 3 of the PHTN.AI Req→Design→Test pipeline: reads requirements.md + design.md + openapi.json,
loads templates/qa-validation.template.md as the system prompt, and produces
tests/functional/<svc>/Test-<feature>.md with Gherkin scenarios.
"""
from __future__ import annotations

import json
from typing import Any

from llm import complete, load_spec


SYSTEM_PREAMBLE = """You are the Test-Case sub-agent (Stage 3) of the PHTN.AI Req→Design→Test pipeline.
You produce a single Test-<feature>.md document with rigorous Gherkin acceptance criteria,
following the PHTN.AI qa-validation template shown below exactly.

Rules:
- Output ONLY the final markdown file. No preamble, no explanation.
- Each test case (TC-001, TC-002, …) MUST include a Gherkin scenario (Given/When/Then) inside a ```gherkin``` fenced block.
- Cover: happy path, negative cases, edge cases, NFRs (perf, security, observability), error responses from the OpenAPI.
- Tag scenarios for traceability: @<feature-tag> @US-### or @REQ-### @smoke|@regression|@nfr.
- Reference requirement IDs and OpenAPI operationIds explicitly.
- Aim for 8-15 test cases covering all acceptance criteria.

Below is the qa-validation template you must conform to:

---
"""


async def handle_reqdsgn_testcase(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input", params)
    requirements_md = params.get("requirements_md") or inp.get("requirements_md", "")
    design_md = params.get("design_md") or inp.get("design_md", "")
    openapi_json = params.get("openapi_json") or inp.get("openapi_json") or {}
    feature_name = params.get("feature_name") or inp.get("feature_name") or "new-feature"

    if not requirements_md or not design_md:
        return {
            "ok": False,
            "error": "testcase_agent requires upstream requirements_md and design_md",
            "stage": "testcase",
        }

    template = load_spec("qa-validation.template.md")
    system = SYSTEM_PREAMBLE + template

    oa_str = json.dumps(openapi_json, indent=2)[:6000] if openapi_json else "(no OpenAPI provided)"

    user = f"""Feature: {feature_name}

REQUIREMENTS.MD:

{requirements_md[:8000]}

DESIGN.MD:

{design_md[:8000]}

OPENAPI.JSON:

```json
{oa_str}
```

Produce the final Test-{feature_name}.md now."""

    res = await complete(system=system, user=user, max_tokens=6144)
    if not res["ok"]:
        return {"ok": False, "error": res.get("error", "LLM failed"), "stage": "testcase"}

    return {
        "ok": True,
        "stage": "testcase",
        "feature_name": feature_name,
        "testcases_md": res["text"],
        "filename": f"Test-{feature_name}.md",
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
