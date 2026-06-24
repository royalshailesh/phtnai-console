"""Test-case generator — LLM-backed.

Implements Stage 3 of the PHTN.AI Req→Design→Test pipeline: reads requirements.md + design.md + openapi.json,
loads templates/qa-validation.template.md as the system prompt, and produces
tests/functional/<svc>/Test-<feature>.md with Gherkin scenarios.
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from llm import complete, load_spec


# --- Codebase per-file generation tuning ---
PERFILE_CONCURRENCY = 5
PERFILE_MAX_TOKENS = 1600


PERFILE_SYSTEM = """You are the Test-Case sub-agent of the PHTN.AI pipeline, running in
CODEBASE mode. You are given the actual source of ONE file from a web application
and must produce a concise, human-readable test-case document for it.

Rules:
- Output ONLY the markdown document. No preamble, no code fences around the whole thing.
- Start with `# Test Cases — <relative/source/path>`.
- Then a one-sentence summary of what this file does (from the real code).
- Then 3-8 test cases. Each test case MUST be:
  - `## TC-NN: <short title>`
  - a single ```gherkin``` fenced block with a Scenario using Given / When / Then
    (And/But allowed) describing observable user-facing behavior.
- Cover the meaningful behaviors visible in the code: rendering, user interactions
  (clicks, form input, navigation), validation, conditional/empty/error states.
- Be CONCRETE and grounded in THIS file's real symbols (component names, routes,
  button labels, props). Do NOT invent endpoints or behavior not implied by the code.
- Every test case traces back to this source file.
"""


def _safe_slug(path: str) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "-", path).strip("-")
    return base or "file"


async def _per_file_testcases(
    scanned_files: list[dict[str, Any]], feature_name: str
) -> tuple[list[dict[str, Any]], list[str]]:
    """Generate one Given/When/Then test-case doc per scanned source file,
    bounded by a concurrency semaphore. Returns (docs, errors)."""
    sem = asyncio.Semaphore(PERFILE_CONCURRENCY)
    errors: list[str] = []

    async def one(f: dict[str, Any]) -> dict[str, Any] | None:
        path = f.get("path", "file")
        lang = f.get("language", "text")
        content = f.get("content", "")
        user = (
            f"Source file: {path}\nLanguage: {lang}\n\n"
            f"```{lang}\n{content[:14000]}\n```\n\n"
            f"Produce the Test Cases markdown for this file now."
        )
        async with sem:
            res = await complete(system=PERFILE_SYSTEM, user=user, max_tokens=PERFILE_MAX_TOKENS)
        if not res["ok"]:
            errors.append(f"{path}: {res.get('error', 'LLM failed')}")
            return None
        return {
            "source_file": path,
            "filename": f"Test-{_safe_slug(path)}.md",
            "content": res["text"],
        }

    results = await asyncio.gather(*(one(f) for f in scanned_files))
    docs = [r for r in results if r]
    return docs, errors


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
    mode = (params.get("scan_mode") or inp.get("mode") or params.get("mode") or "feature").lower()
    scanned_files = params.get("scanned_files") or inp.get("scanned_files") or []

    # Codebase mode: generate one test-case document per scanned source file.
    if mode == "codebase":
        if not scanned_files:
            return {
                "ok": False,
                "error": "codebase testcase generation requires scanned_files from the code scanner",
                "stage": "testcase",
            }
        docs, errors = await _per_file_testcases(scanned_files, feature_name)
        if not docs:
            return {
                "ok": False,
                "error": "per-file test-case generation produced nothing: " + "; ".join(errors[:3]),
                "stage": "testcase",
            }
        combined = (
            f"# Test Cases — {feature_name}\n\n"
            f"Generated from {len(docs)} source file(s) of the scanned codebase.\n\n"
            + "\n\n---\n\n".join(d["content"] for d in docs)
        )
        return {
            "ok": True,
            "stage": "testcase",
            "scan_mode": "codebase",
            "feature_name": feature_name,
            "per_file_testcases": docs,
            "per_file_count": len(docs),
            "testcases_md": combined,
            "filename": f"Test-{feature_name}.md",
            "errors": errors or None,
        }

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
