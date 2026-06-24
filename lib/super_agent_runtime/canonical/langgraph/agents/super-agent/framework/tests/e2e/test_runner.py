#!/usr/bin/env python3
"""
PHTN.AI Super-Agent Schema-Driven Test Runner
===============================================
Reads test cases from PHTN-SCHEMA.json (schema object) and executes them
against the running super-agent. Produces HTML/JSON reports.

Zero external dependencies - uses only Python standard library.

Usage:
    python3 test_runner.py
    python3 test_runner.py --schema /path/to/PHTN-SCHEMA.json
    python3 test_runner.py --suite SUITE-SMOKE
    python3 test_runner.py --tag smoke
    python3 test_runner.py --html report.html --json results.json
"""

import argparse
import json
import math
import os
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCRIPT_DIR = Path(__file__).parent
DEFAULT_SCHEMA_PATH = SCRIPT_DIR.parent.parent / ".phtnai" / "PHTN-SCHEMA.json"


class TestResult:
    def __init__(self, test_id: str, name: str, status: str, duration_ms: float,
                 assertions_passed: int = 0, assertions_failed: int = 0,
                 error: Optional[str] = None, response: Optional[dict] = None):
        self.test_id = test_id
        self.name = name
        self.status = status  # PASSED, FAILED, SKIPPED, ERROR
        self.duration_ms = duration_ms
        self.assertions_passed = assertions_passed
        self.assertions_failed = assertions_failed
        self.error = error
        self.response = response
        self.assertion_details: List[Dict[str, Any]] = []

    def to_dict(self) -> dict:
        return {
            "test_id": self.test_id,
            "name": self.name,
            "status": self.status,
            "duration_ms": round(self.duration_ms, 2),
            "assertions_passed": self.assertions_passed,
            "assertions_failed": self.assertions_failed,
            "error": self.error,
            "assertion_details": self.assertion_details,
        }


def load_schema(schema_path: str) -> dict:
    """Load and parse the PHTN-SCHEMA.json file."""
    with open(schema_path) as f:
        return json.load(f)


def evaluate_assertion(response_data: Any, assertion: dict) -> Tuple[bool, str]:
    """Evaluate a single assertion against response data."""
    field = assertion.get("field", "")
    operator = assertion.get("operator", "").upper()
    expected = assertion.get("expected")
    message = assertion.get("message", "")

    # Navigate dot-notation field path
    value = response_data
    try:
        for part in field.split("."):
            if isinstance(value, dict):
                value = value.get(part)
            elif isinstance(value, list) and part.isdigit():
                value = value[int(part)]
            else:
                value = None
                break
    except (KeyError, IndexError, TypeError):
        value = None

    result = False
    detail = ""

    if operator == "EQUALS":
        result = value == expected
        detail = f"{field} == {expected} (got: {value})"
    elif operator == "NOT_EQUALS":
        result = value != expected
        detail = f"{field} != {expected} (got: {value})"
    elif operator == "CONTAINS":
        result = expected in str(value) if value else False
        detail = f"{field} contains '{expected}' (got: {value})"
    elif operator == "NOT_CONTAINS":
        result = expected not in str(value) if value else True
        detail = f"{field} not contains '{expected}'"
    elif operator == "GREATER_THAN":
        result = value is not None and value > expected
        detail = f"{field} > {expected} (got: {value})"
    elif operator == "LESS_THAN":
        result = value is not None and value < expected
        detail = f"{field} < {expected} (got: {value})"
    elif operator == "MATCHES_REGEX":
        import re
        result = bool(re.match(expected, str(value))) if value else False
        detail = f"{field} matches /{expected}/"
    elif operator == "JSON_PATH_EXISTS":
        result = value is not None
        detail = f"{field} exists: {result}"
    elif operator == "JSON_PATH_NOT_EXISTS":
        result = value is None
        detail = f"{field} not exists: {result}"
    elif operator == "ARRAY_CONTAINS":
        result = isinstance(value, list) and expected in value
        detail = f"{field} array contains {expected}"
    elif operator == "TYPE_CHECK":
        type_map = {"string": str, "int": int, "float": float, "bool": bool, "list": list, "dict": dict}
        result = isinstance(value, type_map.get(expected, object))
        detail = f"{field} is type {expected}"
    elif operator == "IS_NULL":
        result = value is None
        detail = f"{field} is null: {result}"
    elif operator == "IS_NOT_NULL":
        result = value is not None
        detail = f"{field} is not null: {result} (got: {type(value).__name__})"
    elif operator == "IN_RANGE":
        result = value in expected if isinstance(expected, list) else False
        detail = f"{field} in {expected} (got: {value})"
    else:
        detail = f"Unknown operator: {operator}"
        result = False

    if not result and message:
        detail = f"{message} | {detail}"

    return result, detail


def execute_test_case(test_case: dict, base_url: str) -> TestResult:
    """Execute a single test case."""
    test_id = test_case["testId"]
    name = test_case["name"]
    timeout = test_case.get("timeout", 30000) / 1000  # convert to seconds

    input_config = test_case.get("input", {})
    method = input_config.get("method", "POST").upper()
    endpoint = input_config.get("endpoint", "/")
    payload = input_config.get("payload", {})

    url = f"{base_url.rstrip('/')}{endpoint}"

    start = time.perf_counter()
    try:
        if method == "GET":
            req = urllib.request.Request(url, method="GET")
        else:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("Content-Type", "application/json")

        # Add custom headers
        for k, v in input_config.get("headers", {}).items():
            req.add_header(k, v)

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            status_code = resp.status
            try:
                response_data = json.loads(body)
            except json.JSONDecodeError:
                response_data = {"_raw": body.decode("utf-8", errors="replace")}

    except urllib.error.HTTPError as e:
        duration_ms = (time.perf_counter() - start) * 1000
        status_code = e.code
        try:
            response_data = json.loads(e.read())
        except Exception:
            response_data = {"_error": f"HTTP {e.code}"}
    except urllib.error.URLError as e:
        duration_ms = (time.perf_counter() - start) * 1000
        return TestResult(test_id, name, "ERROR", duration_ms, error=f"Connection error: {e.reason}")
    except TimeoutError:
        duration_ms = (time.perf_counter() - start) * 1000
        return TestResult(test_id, name, "ERROR", duration_ms, error="Request timed out")
    except Exception as e:
        duration_ms = (time.perf_counter() - start) * 1000
        return TestResult(test_id, name, "ERROR", duration_ms, error=str(e))

    duration_ms = (time.perf_counter() - start) * 1000

    # Validate expected output
    expected = test_case.get("expectedOutput", {})
    assertions_passed = 0
    assertions_failed = 0
    assertion_details = []

    # Check status code
    expected_status = expected.get("statusCode")
    if expected_status:
        if status_code == expected_status:
            assertions_passed += 1
            assertion_details.append({"assertion": f"statusCode == {expected_status}", "passed": True})
        else:
            assertions_failed += 1
            assertion_details.append({"assertion": f"statusCode == {expected_status} (got {status_code})", "passed": False})

    # Check field assertions
    for assertion in expected.get("assertions", []):
        passed, detail = evaluate_assertion(response_data, assertion)
        if passed:
            assertions_passed += 1
        else:
            assertions_failed += 1
        assertion_details.append({"assertion": detail, "passed": passed})

    # Check SLA
    sla = test_case.get("sla", {})
    max_latency = sla.get("maxLatencyMs")
    if max_latency and duration_ms > max_latency:
        assertions_failed += 1
        assertion_details.append({
            "assertion": f"SLA: latency {duration_ms:.0f}ms <= {max_latency}ms",
            "passed": False
        })
    elif max_latency:
        assertions_passed += 1
        assertion_details.append({
            "assertion": f"SLA: latency {duration_ms:.0f}ms <= {max_latency}ms",
            "passed": True
        })

    status = "PASSED" if assertions_failed == 0 else "FAILED"

    result = TestResult(test_id, name, status, duration_ms,
                       assertions_passed, assertions_failed, response=response_data)
    result.assertion_details = assertion_details
    return result


def run_test_suite(schema: dict, suite_id: Optional[str] = None,
                   tags: Optional[List[str]] = None, base_url: str = "http://localhost:5001") -> List[TestResult]:
    """Run test cases from the schema object."""
    test_cases_config = schema.get("testCases", {})
    if not test_cases_config.get("enabled", False):
        print("  WARNING: testCases.enabled is false in schema object. Running anyway...")

    all_cases = test_cases_config.get("cases", [])

    # Filter by suite
    if suite_id:
        suites = test_cases_config.get("suites", [])
        suite = next((s for s in suites if s["suiteId"] == suite_id), None)
        if not suite:
            print(f"  ERROR: Suite '{suite_id}' not found")
            sys.exit(1)
        case_ids = suite["testCaseIds"]
        all_cases = [c for c in all_cases if c["testId"] in case_ids]
        print(f"  Running suite: {suite['name']} ({len(all_cases)} tests)")

    # Filter by tags
    if tags:
        all_cases = [c for c in all_cases if any(t in c.get("tags", []) for t in tags)]

    # Filter enabled only
    all_cases = [c for c in all_cases if c.get("enabled", True)]

    if not all_cases:
        print("  No test cases to run.")
        return []

    print(f"  Executing {len(all_cases)} test cases against {base_url}\n")

    results = []
    for i, tc in enumerate(all_cases, 1):
        sys.stdout.write(f"  [{i}/{len(all_cases)}] {tc['testId']}: {tc['name']}...")
        sys.stdout.flush()

        result = execute_test_case(tc, base_url)
        results.append(result)

        status_icon = "PASS" if result.status == "PASSED" else "FAIL" if result.status == "FAILED" else "ERR "
        print(f" {status_icon} ({result.duration_ms:.0f}ms)")

        if result.status != "PASSED":
            for detail in result.assertion_details:
                if not detail["passed"]:
                    print(f"         -> {detail['assertion']}")
            if result.error:
                print(f"         -> Error: {result.error}")

    return results


def print_summary(results: List[TestResult]) -> None:
    """Print test execution summary."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "PASSED")
    failed = sum(1 for r in results if r.status == "FAILED")
    errors = sum(1 for r in results if r.status == "ERROR")
    durations = [r.duration_ms for r in results]

    print("\n" + "=" * 70)
    print("  TEST EXECUTION SUMMARY")
    print("=" * 70)
    print(f"  Total:     {total}")
    print(f"  Passed:    {passed} ({(passed/total*100) if total else 0:.0f}%)")
    print(f"  Failed:    {failed}")
    print(f"  Errors:    {errors}")
    print(f"  Duration:  {sum(durations):.0f}ms total")
    if durations:
        print(f"  Avg:       {sum(durations)/len(durations):.0f}ms")
        print(f"  Max:       {max(durations):.0f}ms")
    print("=" * 70)

    if failed + errors == 0:
        print("  RESULT: ALL TESTS PASSED")
    else:
        print("  RESULT: TESTS FAILED")
    print("=" * 70)


def generate_json_report(results: List[TestResult], output_path: str) -> None:
    """Save JSON report."""
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "passed": sum(1 for r in results if r.status == "PASSED"),
        "failed": sum(1 for r in results if r.status == "FAILED"),
        "errors": sum(1 for r in results if r.status == "ERROR"),
        "results": [r.to_dict() for r in results],
    }
    Path(output_path).write_text(json.dumps(report, indent=2))
    print(f"  JSON report: {output_path}")


def generate_html_report(results: List[TestResult], output_path: str) -> None:
    """Generate HTML test report."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "PASSED")
    failed = sum(1 for r in results if r.status == "FAILED")
    errors = sum(1 for r in results if r.status == "ERROR")
    pass_rate = (passed / total * 100) if total else 0

    rows = ""
    for r in results:
        color = "#34d399" if r.status == "PASSED" else "#f87171" if r.status == "FAILED" else "#fbbf24"
        details = "<br>".join(
            f"{'&#10003;' if d['passed'] else '&#10007;'} {d['assertion']}"
            for d in r.assertion_details
        )
        if r.error:
            details += f"<br><strong>Error:</strong> {r.error}"
        rows += f"""<tr>
            <td>{r.test_id}</td>
            <td>{r.name}</td>
            <td style="color:{color};font-weight:600">{r.status}</td>
            <td>{r.duration_ms:.0f}ms</td>
            <td>{r.assertions_passed}/{r.assertions_passed + r.assertions_failed}</td>
            <td class="details">{details}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>PHTN.AI Test Report</title>
    <style>
        * {{ margin:0; padding:0; box-sizing:border-box; }}
        body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:#0f1419; color:#e8eaed; padding:2rem; }}
        .container {{ max-width:1400px; margin:0 auto; }}
        h1 {{ font-size:1.6rem; margin-bottom:0.5rem; background:linear-gradient(135deg,#00d4aa,#7c3aed); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
        .subtitle {{ color:#9aa0a6; margin-bottom:2rem; }}
        .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:1rem; margin-bottom:2rem; }}
        .card {{ background:#1a2332; border:1px solid #2d3748; border-radius:12px; padding:1.2rem; text-align:center; }}
        .card-value {{ font-size:1.8rem; font-weight:700; color:#00d4aa; }}
        .card-value.fail {{ color:#f87171; }}
        .card-value.warn {{ color:#fbbf24; }}
        .card-label {{ font-size:0.75rem; color:#9aa0a6; text-transform:uppercase; margin-top:0.25rem; }}
        table {{ width:100%; border-collapse:collapse; background:#1a2332; border-radius:12px; overflow:hidden; }}
        th,td {{ padding:0.75rem 1rem; text-align:left; border-bottom:1px solid #2d3748; font-size:0.85rem; }}
        th {{ color:#9aa0a6; text-transform:uppercase; font-size:0.7rem; }}
        .details {{ font-size:0.75rem; color:#9aa0a6; max-width:400px; }}
        footer {{ text-align:center; margin-top:2rem; color:#6b7280; font-size:0.7rem; }}
    </style>
</head>
<body>
<div class="container">
    <h1>PHTN.AI Super-Agent Test Report</h1>
    <p class="subtitle">Generated: {datetime.now(timezone.utc).isoformat()} | Schema-driven test execution</p>
    <div class="grid">
        <div class="card"><div class="card-value">{total}</div><div class="card-label">Total</div></div>
        <div class="card"><div class="card-value">{passed}</div><div class="card-label">Passed</div></div>
        <div class="card"><div class="card-value fail">{failed}</div><div class="card-label">Failed</div></div>
        <div class="card"><div class="card-value warn">{errors}</div><div class="card-label">Errors</div></div>
        <div class="card"><div class="card-value{' fail' if pass_rate < 95 else ''}">{pass_rate:.0f}%</div><div class="card-label">Pass Rate</div></div>
    </div>
    <table>
        <tr><th>ID</th><th>Name</th><th>Status</th><th>Duration</th><th>Assertions</th><th>Details</th></tr>
        {rows}
    </table>
    <footer>PHTN.AI Super-Agent Framework | Schema-Driven Test Runner v1.0</footer>
</div>
</body>
</html>"""

    Path(output_path).write_text(html)
    print(f"  HTML report: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="PHTN.AI Super-Agent Schema-Driven Test Runner")
    parser.add_argument("--schema", type=str, default=str(DEFAULT_SCHEMA_PATH),
                       help="Path to PHTN-SCHEMA.json")
    parser.add_argument("--base-url", type=str, default="http://localhost:5001",
                       help="Super-agent base URL")
    parser.add_argument("--suite", type=str, default=None,
                       help="Run specific test suite by ID")
    parser.add_argument("--tag", type=str, nargs="*", default=None,
                       help="Filter by tags")
    parser.add_argument("--json", type=str, default=None,
                       help="Save JSON report")
    parser.add_argument("--html", type=str, default=None,
                       help="Save HTML report")

    args = parser.parse_args()

    print("\n" + "=" * 70)
    print("  PHTN.AI SUPER-AGENT SCHEMA-DRIVEN TEST RUNNER")
    print("=" * 70)
    print(f"  Schema:    {args.schema}")
    print(f"  Base URL:  {args.base_url}")
    if args.suite:
        print(f"  Suite:     {args.suite}")
    if args.tag:
        print(f"  Tags:      {args.tag}")
    print("=" * 70 + "\n")

    schema = load_schema(args.schema)
    results = run_test_suite(schema, suite_id=args.suite, tags=args.tag, base_url=args.base_url)

    if not results:
        return

    print_summary(results)

    output_dir = SCRIPT_DIR / "results"
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if args.json:
        generate_json_report(results, args.json)
    else:
        generate_json_report(results, str(output_dir / f"results_{timestamp}.json"))

    if args.html:
        generate_html_report(results, args.html)
    else:
        generate_html_report(results, str(output_dir / f"report_{timestamp}.html"))

    # Exit with non-zero if any tests failed
    failed_count = sum(1 for r in results if r.status != "PASSED")
    sys.exit(1 if failed_count > 0 else 0)


if __name__ == "__main__":
    main()
