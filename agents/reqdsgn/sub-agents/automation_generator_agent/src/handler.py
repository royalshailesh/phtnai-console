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


PLAYWRIGHT_SYSTEM = """You are the Automation sub-agent of the PHTN.AI pipeline, running in
CODEBASE mode. From real source files of a web app plus per-file test cases, you produce a
small, RUNNABLE Playwright (TypeScript) end-to-end test suite covering the main user journeys.

Output format — a `playwright.config.ts` first, then 2-5 spec files, using these EXACT delimiters:

===CONFIG===
```ts
import { defineConfig, devices } from '@playwright/test';
export default defineConfig({ /* ... */ });
```

===SPEC: tests/e2e/<name>.spec.ts===
```ts
import { test, expect } from '@playwright/test';
// ...
```

===SPEC: tests/e2e/<another>.spec.ts===
```ts
// ...
```

Rules:
- Output REAL, runnable TypeScript. No pseudo-code, no placeholders like "// TODO add steps".
- `playwright.config.ts` MUST be valid: import from '@playwright/test', set testDir to 'tests/e2e',
  a baseURL from `process.env.BASE_URL ?? 'http://localhost:3000'`, and at least one chromium project.
- Each spec uses `import { test, expect } from '@playwright/test';` and real Playwright APIs
  (page.goto, getByRole, getByText, getByLabel, click, fill, expect(...).toBeVisible(), etc.).
- Derive journeys from the actual routes/components/pages in the provided source — navigate to real
  paths, interact with real labels/roles, assert real visible text. Do NOT invent backend endpoints.
- Group each journey into one spec file with a descriptive name. Keep the suite focused (2-5 files).
- Use relative navigation (`page.goto('/')`, `page.goto('/login')`) so baseURL drives the host.
"""


def _strip_fence(block: str) -> str:
    if not block:
        return ""
    m = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", block, re.DOTALL)
    return (m.group(1).strip() if m else block.strip())


def _parse_playwright(text: str) -> tuple[str, list[dict[str, str]]]:
    """Parse the ===CONFIG=== + ===SPEC: path=== delimited output into
    (config_ts, [{filename, content}])."""
    config = ""
    specs: list[dict[str, str]] = []
    # Split on the SPEC markers, keeping the path captured.
    parts = re.split(r"===SPEC:\s*(.+?)\s*===", text)
    # parts[0] holds everything before the first SPEC marker (incl. CONFIG).
    head = parts[0]
    if "===CONFIG===" in head:
        config = _strip_fence(head.split("===CONFIG===", 1)[1])
    # Remaining come in (path, body) pairs.
    for i in range(1, len(parts) - 1, 2):
        path = parts[i].strip()
        body = _strip_fence(parts[i + 1])
        if path and body:
            if not path.startswith("tests/"):
                path = f"tests/e2e/{path.lstrip('/')}"
            specs.append({"filename": path, "content": body})
    return config, specs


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


_DEFAULT_PW_CONFIG = """import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  reporter: 'list',
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:3000',
    trace: 'on-first-retry',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
});
"""


async def _generate_playwright(
    feature_name: str, scanned_files: list[dict[str, Any]], testcases_md: str
) -> dict[str, Any]:
    if not scanned_files and not testcases_md:
        return {
            "ok": False,
            "error": "Playwright generation requires scanned_files or testcases_md from upstream",
            "stage": "automation",
        }

    # Build a bounded source context from the scanned files.
    src_blocks = []
    budget = 36000
    for f in scanned_files:
        body = f.get("content", "")[:6000]
        block = f"### {f.get('path')} ({f.get('language')})\n```{f.get('language')}\n{body}\n```"
        if budget - len(block) < 0:
            break
        budget -= len(block)
        src_blocks.append(block)
    src_context = "\n\n".join(src_blocks) or "(no source files were fetched)"

    user = f"""Application: {feature_name}

Real source files from the repository:

{src_context}

Per-file test cases (Given/When/Then) already derived from the code:

{testcases_md[:12000] or "(none)"}

Produce playwright.config.ts and the spec files now, using the exact ===CONFIG=== / ===SPEC: path=== delimiters."""

    res = await complete(system=PLAYWRIGHT_SYSTEM, user=user, max_tokens=6000)
    if not res["ok"]:
        return {"ok": False, "error": res.get("error", "LLM failed"), "stage": "automation"}

    config, specs = _parse_playwright(res["text"])
    if not config:
        config = _DEFAULT_PW_CONFIG
    if not specs:
        return {
            "ok": False,
            "error": "Playwright generation produced no spec files",
            "stage": "automation",
        }

    return {
        "ok": True,
        "stage": "automation",
        "scan_mode": "codebase",
        "feature_name": feature_name,
        "playwright_config": config,
        "playwright_config_filename": "playwright.config.ts",
        "playwright_specs": specs,
        "playwright_spec_count": len(specs),
        "usage": res.get("usage"),
        "model": res.get("model"),
    }


async def handle_reqdsgn_automation(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    inp = params.get("input", params)
    testcases_md = params.get("testcases_md") or inp.get("testcases_md", "")
    design_md = params.get("design_md") or inp.get("design_md", "")
    openapi_json = params.get("openapi_json") or inp.get("openapi_json") or {}
    feature_name = params.get("feature_name") or inp.get("feature_name") or "new-feature"
    mode = (params.get("scan_mode") or inp.get("mode") or params.get("mode") or "feature").lower()
    scanned_files = params.get("scanned_files") or inp.get("scanned_files") or []

    # Codebase mode: emit a runnable Playwright suite instead of JMeter/SoapUI.
    if mode == "codebase":
        return await _generate_playwright(feature_name, scanned_files, testcases_md)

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
