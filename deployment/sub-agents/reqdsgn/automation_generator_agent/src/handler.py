"""Automation generator — LLM-backed.

Implements Stage 4 of the PHTN.AI Req→Design→Test pipeline: from the Test-<feature>.md doc, produce a
JMeter .jmx test plan, test-data fixtures, and a SoapUI MockAPI scaffold.

Outputs three artifacts in one call:
  - jmx          (XML JMeter test plan)
  - test_data    ({filename: csv_or_json_text})
  - mock_api     (SoapUI XML or minimal stub)
"""
from __future__ import annotations

import re
from typing import Any

from llm import complete, load_spec


SYSTEM_PREAMBLE = """You are the Automation sub-agent (Stage 4) of the PHTN.AI Req→Design→Test pipeline.
You convert a Test-<feature>.md (Gherkin test cases) into three concrete deliverables:

1. A JMeter 5.x test plan as **valid XML** (.jmx). One ThreadGroup per logical test suite (smoke / functional / regression),
   one HTTPSamplerProxy per TC, response assertions matching the Gherkin Then clauses, CSVDataSet for fixtures.
2. Test data fixtures (CSV, one row per scenario variation) for the happy-path + edge cases the JMX references.
3. A SoapUI MockService XML that stubs every external dependency listed in the design/OpenAPI so the JMX can run offline.

Output format — exactly three sections, in this order:

===JMX===
```xml
<?xml version="1.0" encoding="UTF-8"?>
<jmeterTestPlan ...>
...
</jmeterTestPlan>
```

===TEST_DATA===
```
[filename: customers.csv]
email,mobile,expected_status
alice@example.com,+15550001,200
...

[filename: invalid_inputs.csv]
...
```

===MOCK_API===
```xml
<soapui-project ...>
...
</soapui-project>
```

Rules:
- The JMX MUST be parseable XML. Use real JMeter element names (TestPlan, ThreadGroup, HTTPSamplerProxy, HeaderManager, ResponseAssertion, CSVDataSet, etc.).
- HTTP base URL: pull from the OpenAPI servers[0].url, or use ${{__P(base_url,http://localhost:8080)}} as fallback.
- For every TC with `@negative`, add a ResponseAssertion expecting the documented error status/body.
- Keep CSV column names matching the JMX CSVDataSet variableNames.
- The MockAPI must respond with status codes and body shapes that satisfy every happy-path assertion in the JMX.
"""


def _extract_section(text: str, marker: str, end_marker: str | None) -> str:
    if marker not in text:
        return ""
    after = text.split(marker, 1)[1]
    if end_marker and end_marker in after:
        after = after.split(end_marker, 1)[0]
    return after.strip()


def _parse_test_data(block: str) -> dict[str, str]:
    """Parse [filename: foo.csv]\\n<content>\\n\\n[filename: ...] sections."""
    if not block:
        return {}
    # Strip fence
    m = re.search(r"```[a-z]*\n(.*?)```", block, re.DOTALL)
    inner = m.group(1) if m else block
    files: dict[str, str] = {}
    current: str | None = None
    current_lines: list[str] = []
    for line in inner.splitlines():
        fm = re.match(r"\s*\[filename:\s*(.+?)\s*\]\s*$", line)
        if fm:
            if current:
                files[current] = "\n".join(current_lines).strip() + "\n"
            current = fm.group(1)
            current_lines = []
        elif current:
            current_lines.append(line)
    if current:
        files[current] = "\n".join(current_lines).strip() + "\n"
    return files


def _extract_xml(block: str) -> str:
    if not block:
        return ""
    m = re.search(r"```xml\s*(.*?)```", block, re.DOTALL)
    return (m.group(1).strip() if m else block.strip())


async def handle_reqdsgn_automation(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input", params)
    testcases_md = params.get("testcases_md") or inp.get("testcases_md", "")
    design_md = params.get("design_md") or inp.get("design_md", "")
    openapi_json = params.get("openapi_json") or inp.get("openapi_json") or {}
    feature_name = params.get("feature_name") or inp.get("feature_name") or "new-feature"

    if not testcases_md:
        return {
            "ok": False,
            "error": "automation_agent requires upstream testcases_md",
            "stage": "automation",
        }

    import json
    oa_str = json.dumps(openapi_json, indent=2)[:5000] if openapi_json else "{}"

    user = f"""Feature: {feature_name}

TEST CASES (Gherkin):

{testcases_md[:10000]}

DESIGN.MD (context):

{design_md[:4000]}

OPENAPI.JSON (for endpoints + payloads + mock responses):

```json
{oa_str}
```

Produce the three deliverables (JMX, TEST_DATA, MOCK_API) using the exact delimiters."""

    # Fold the copied PHTN.AI QA specs into the system prompt so the generator
    # faithfully follows the source jmx/csv/mock templates rather than improvising.
    jmx_spec = load_spec("qa-jmx-template.md")
    csv_spec = load_spec("qa-csv-mapping.md")
    mock_spec = load_spec("qa-soapui-mock.md")
    test_spec = load_spec("qa-test-generation.md")
    system = (
        SYSTEM_PREAMBLE
        + "\n\n--- qa-jmx-template.md (authoritative JMX structure) ---\n" + jmx_spec[:6000]
        + "\n\n--- qa-csv-mapping.md (CSV fixture conventions) ---\n" + csv_spec[:3000]
        + "\n\n--- qa-soapui-mock.md (SoapUI mock conventions) ---\n" + mock_spec[:3000]
        + "\n\n--- qa-test-generation.md (Stage 4 source spec) ---\n" + test_spec[:4000]
    )

    res = await complete(system=system, user=user, max_tokens=5000)
    if not res["ok"]:
        return {"ok": False, "error": res.get("error", "LLM failed"), "stage": "automation"}

    full = res["text"]
    jmx = _extract_xml(_extract_section(full, "===JMX===", "===TEST_DATA==="))
    td_block = _extract_section(full, "===TEST_DATA===", "===MOCK_API===")
    mock = _extract_xml(_extract_section(full, "===MOCK_API===", None))

    return {
        "ok": True,
        "stage": "automation",
        "feature_name": feature_name,
        "jmx": jmx,
        "jmx_filename": f"{feature_name}-functional.jmx",
        "test_data": _parse_test_data(td_block),
        "mock_api": mock,
        "mock_api_filename": f"{feature_name}-mock.xml",
        "usage": res.get("usage"),
        "model": res.get("model"),
    }
