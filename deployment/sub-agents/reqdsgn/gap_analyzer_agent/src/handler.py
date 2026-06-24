"""gap_analyzer_agent — LLM-backed coverage + gap analysis across upstream artifacts.

Reads everything the earlier reqdsgn stages produced in the run state
(requirements_md, design_md, openapi_json, testcases_md, jmx, code_scan_md/inventory)
and asks the LLM to produce a `gap_analysis.md` document that:
  - cross-checks the test cases against the requirements (REQ-### coverage)
  - cross-checks the test cases against the OpenAPI paths
  - identifies missing requirements implied by the code_scan but not covered
  - flags risky areas (low test coverage / missing NFRs / mock-data gaps)

Output keys merged into state:
    gap_analysis_md
    gap_coverage   {"requirements": pct, "openapi_paths": pct, "testcases": pct}
"""
from __future__ import annotations

import json
import re
from typing import Any

from llm import complete


SYSTEM_PROMPT = """You are the Gap Analyzer sub-agent of the PHTN.AI Req→Design→Test pipeline.
Your job is to ingest every artifact produced upstream and produce a
`gap_analysis.md` markdown report that an engineering reviewer can act on.

Rules:
- Output ONLY the markdown document. No preamble.
- Sections REQUIRED, in this order:
  1. `# Gap Analysis — <feature-name>`
  2. `## Coverage Summary` — a markdown table with columns
     | Dimension | Covered | Total | % |
     covering at least: Requirements (REQ-###), User Stories (US-###),
     OpenAPI Paths, Test Cases (TC-###), Gherkin Scenarios.
  3. `## Requirement-by-Requirement Traceability` — for EACH REQ-###
     list which TC-### / Gherkin scenarios cover it, or `MISSING`.
  4. `## OpenAPI Endpoint Coverage` — for each OpenAPI path/method,
     which TC-### exercises it (or `MISSING`).
  5. `## Findings & Gaps` — bulleted, prefixed by severity:
     `[Blocker]`, `[High]`, `[Medium]`, `[Low]`, `[Info]`.
     Cover: missing NFR coverage, missing negative paths, mocks vs real data,
     orphan requirements, orphan tests, schema drift signals from code_scan.
  6. `## Recommended Next Actions` — short numbered list, max 8 items.

Be factual. Cite REQ-/US-/TC-/path IDs verbatim. If an artifact is missing,
mark it clearly in the coverage table (`n/a`) and call it out in Findings.
"""


def _count(pattern: str, text: str) -> int:
    return len(re.findall(pattern, text or "", flags=re.MULTILINE))


def _coverage(req_md: str, tc_md: str, openapi: dict | None) -> dict[str, Any]:
    reqs = sorted(set(re.findall(r"REQ-\d{3,}", req_md or "")))
    uss = sorted(set(re.findall(r"US-\d{3,}", req_md or "")))
    tcs = sorted(set(re.findall(r"TC-\d{3,}", tc_md or "")))
    refs_in_tc = set(re.findall(r"REQ-\d{3,}|US-\d{3,}", tc_md or ""))
    covered_reqs = [r for r in reqs if r in refs_in_tc]
    covered_uss = [u for u in uss if u in refs_in_tc]
    paths: list[str] = []
    op_ids: dict[str, str] = {}  # "METHOD path" -> operationId (when present)
    if isinstance(openapi, dict) and isinstance(openapi.get("paths"), dict):
        for path, methods in openapi["paths"].items():
            if isinstance(methods, dict):
                for m, op in methods.items():
                    if m.lower() in ("get", "post", "put", "patch", "delete", "head", "options"):
                        key = f"{m.upper()} {path}"
                        paths.append(key)
                        if isinstance(op, dict) and op.get("operationId"):
                            op_ids[key] = str(op["operationId"])
    # Endpoint counts as covered only when the test-cases markdown mentions BOTH the
    # method and the path on the same line, or references the operationId verbatim.
    tc_lines = (tc_md or "").splitlines()
    covered_paths: list[str] = []
    for key in paths:
        method, path = key.split(" ", 1)
        op = op_ids.get(key)
        if op and op in (tc_md or ""):
            covered_paths.append(key); continue
        if any(path in ln and method in ln.upper() for ln in tc_lines):
            covered_paths.append(key)

    def _pct(n: int, d: int) -> float:
        return round(100.0 * n / d, 1) if d else 0.0

    return {
        "requirements": {"covered": len(covered_reqs), "total": len(reqs), "pct": _pct(len(covered_reqs), len(reqs))},
        "user_stories": {"covered": len(covered_uss), "total": len(uss), "pct": _pct(len(covered_uss), len(uss))},
        "openapi_paths": {"covered": len(covered_paths), "total": len(paths), "pct": _pct(len(covered_paths), len(paths))},
        "testcases": {"total": len(tcs)},
        "gherkin_scenarios": {"total": _count(r"```gherkin", tc_md or "")},
    }


async def handle_reqdsgn_gap(
    method: str, params: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    inp = params.get("input", params)
    feature_name = (
        params.get("feature_name")
        or inp.get("feature_name")
        or "new-feature"
    )

    req_md = params.get("requirements_md") or inp.get("requirements_md") or ""
    design_md = params.get("design_md") or inp.get("design_md") or ""
    openapi_json = params.get("openapi_json") or inp.get("openapi_json") or {}
    tc_md = params.get("testcases_md") or inp.get("testcases_md") or ""
    jmx = params.get("jmx") or inp.get("jmx") or ""
    code_scan_md = params.get("code_scan_md") or inp.get("code_scan_md") or ""

    available = {
        "requirements_md": bool(req_md),
        "design_md": bool(design_md),
        "openapi_json": bool(openapi_json),
        "testcases_md": bool(tc_md),
        "jmx": bool(jmx),
        "code_scan_md": bool(code_scan_md),
    }
    if not any(available.values()):
        return {
            "ok": False,
            "error": "gap_analyzer has no upstream artifacts to analyze",
            "stage": "gap_analysis",
        }

    coverage = _coverage(req_md, tc_md, openapi_json if isinstance(openapi_json, dict) else None)
    oa_brief = ""
    if isinstance(openapi_json, dict) and openapi_json.get("paths"):
        paths = list(openapi_json["paths"].keys())[:20]
        oa_brief = json.dumps({"paths": paths, "info": openapi_json.get("info", {})}, indent=2)

    user = f"""Feature: {feature_name}

Computed coverage stats (use these verbatim in your Coverage Summary table):
```json
{json.dumps(coverage, indent=2)}
```

Available artifacts: {json.dumps(available)}

--- CODE_SCAN.MD ---
{code_scan_md[:5000] or "(missing)"}

--- REQUIREMENTS.MD ---
{req_md[:7000] or "(missing)"}

--- DESIGN.MD ---
{design_md[:5000] or "(missing)"}

--- OPENAPI (paths + info only) ---
```json
{oa_brief or "(missing)"}
```

--- TESTCASES.MD ---
{tc_md[:8000] or "(missing)"}

--- JMX (first 2000 chars) ---
{jmx[:2000] or "(missing)"}

Produce the final gap_analysis.md document now, following the rules in the system prompt."""

    res = await complete(system=SYSTEM_PROMPT, user=user, max_tokens=3072)
    if not res["ok"]:
        return {
            "ok": False,
            "error": res.get("error", "LLM failed"),
            "stage": "gap_analysis",
        }

    return {
        "ok": True,
        "stage": "gap_analysis",
        "feature_name": feature_name,
        "gap_analysis_md": res["text"],
        "gap_coverage": coverage,
        "gap_inputs": available,
        "filename": "gap_analysis.md",
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
