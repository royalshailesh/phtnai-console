#!/usr/bin/env python3
"""
PHTN.AI Sub-Agent Schema-Driven Test Runner
=============================================
Reads test cases from PHTN-AGENT.json (schema object) and executes them
against the running sub-agent. Supports JSON-RPC and REST endpoints.

Zero external dependencies - uses only Python standard library.

Usage:
    python3 test_runner.py
    python3 test_runner.py --config /path/to/PHTN-AGENT.json
    python3 test_runner.py --suite SUITE-DATA-FETCHER-SMOKE
    python3 test_runner.py --tag smoke
    python3 test_runner.py --port 5002
    python3 test_runner.py --all-agents   # Run tests for all sub-agents in phtnai-sub-agents/
"""

import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCRIPT_DIR = Path(__file__).parent
DEFAULT_CONFIG_PATH = SCRIPT_DIR.parent.parent / ".phtnai" / "PHTN-AGENT.json"
SUB_AGENTS_DIR = Path(__file__).resolve().parents[5] / "phtnai-sub-agents" / "sub-agents"


class TestResult:
    def __init__(self, test_id: str, name: str, status: str, duration_ms: float,
                 assertions_passed: int = 0, assertions_failed: int = 0,
                 error: Optional[str] = None):
        self.test_id = test_id
        self.name = name
        self.status = status
        self.duration_ms = duration_ms
        self.assertions_passed = assertions_passed
        self.assertions_failed = assertions_failed
        self.error = error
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


def load_config(config_path: str) -> dict:
    """Load and parse the PHTN-AGENT.json file."""
    with open(config_path) as f:
        return json.load(f)


def evaluate_assertion(response_data: Any, assertion: dict) -> Tuple[bool, str]:
    """Evaluate a single assertion against response data."""
    field = assertion.get("field", "")
    operator = assertion.get("operator", "").lower()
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

    if operator == "equals":
        result = value == expected
        detail = f"{field} == {expected} (got: {value})"
    elif operator == "not_equals":
        result = value != expected
        detail = f"{field} != {expected} (got: {value})"
    elif operator == "contains":
        result = expected in str(value) if value else False
        detail = f"{field} contains '{expected}'"
    elif operator == "not_contains":
        result = expected not in str(value) if value else True
        detail = f"{field} not contains '{expected}'"
    elif operator == "greater_than":
        result = value is not None and value > expected
        detail = f"{field} > {expected} (got: {value})"
    elif operator == "less_than":
        result = value is not None and value < expected
        detail = f"{field} < {expected} (got: {value})"
    elif operator == "matches_regex":
        import re
        result = bool(re.match(expected, str(value))) if value else False
        detail = f"{field} matches /{expected}/"
    elif operator == "json_path_exists":
        result = value is not None
        detail = f"{field} exists: {result}"
    elif operator == "array_contains":
        result = isinstance(value, list) and expected in value
        detail = f"{field} array contains {expected}"
    elif operator == "type_check":
        type_map = {"string": str, "int": int, "float": float, "bool": bool, "list": list, "dict": dict}
        result = isinstance(value, type_map.get(expected, object))
        detail = f"{field} is type {expected}"
    elif operator == "is_null":
        result = value is None
        detail = f"{field} is null: {result}"
    elif operator == "is_not_null":
        result = value is not None
        detail = f"{field} is not null: {result}"
    else:
        detail = f"Unknown operator: {operator}"
        result = False

    if not result and message:
        detail = f"{message} | {detail}"

    return result, detail


def execute_test_case(test_case: dict, base_url: str) -> TestResult:
    """Execute a single test case against the sub-agent."""
    test_id = test_case["test_id"]
    name = test_case["name"]
    timeout = test_case.get("timeout_ms", 30000) / 1000

    input_config = test_case.get("input", {})
    method_type = input_config.get("method", "rest")
    endpoint = input_config.get("endpoint", "/rpc")
    payload = input_config.get("payload", {})

    url = f"{base_url.rstrip('/')}{endpoint}"

    start = time.perf_counter()
    try:
        if method_type == "rest" and endpoint in ["/health", "/.well-known/agent-card.json"]:
            req = urllib.request.Request(url, method="GET")
        else:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=data, method="POST")
            req.add_header("Content-Type", "application/json")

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
    expected = test_case.get("expected_output", {})
    assertions_passed = 0
    assertions_failed = 0
    assertion_details = []

    # Check status code
    expected_status = expected.get("status_code")
    if expected_status:
        if status_code == expected_status:
            assertions_passed += 1
            assertion_details.append({"assertion": f"status_code == {expected_status}", "passed": True})
        else:
            assertions_failed += 1
            assertion_details.append({"assertion": f"status_code == {expected_status} (got {status_code})", "passed": False})

    # Check RPC success
    rpc_success = expected.get("rpc_success")
    if rpc_success is not None:
        has_result = "result" in response_data if isinstance(response_data, dict) else False
        has_error = "error" in response_data if isinstance(response_data, dict) else False
        if rpc_success and has_result and not has_error:
            assertions_passed += 1
            assertion_details.append({"assertion": "JSON-RPC success (has result, no error)", "passed": True})
        elif not rpc_success and has_error:
            assertions_passed += 1
            assertion_details.append({"assertion": "JSON-RPC error expected", "passed": True})
        else:
            assertions_failed += 1
            assertion_details.append({"assertion": f"JSON-RPC success={rpc_success} (result={has_result}, error={has_error})", "passed": False})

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
    max_latency = sla.get("max_latency_ms")
    if max_latency and duration_ms > max_latency:
        assertions_failed += 1
        assertion_details.append({"assertion": f"SLA: {duration_ms:.0f}ms <= {max_latency}ms", "passed": False})
    elif max_latency:
        assertions_passed += 1
        assertion_details.append({"assertion": f"SLA: {duration_ms:.0f}ms <= {max_latency}ms", "passed": True})

    status = "PASSED" if assertions_failed == 0 else "FAILED"
    result = TestResult(test_id, name, status, duration_ms, assertions_passed, assertions_failed)
    result.assertion_details = assertion_details
    return result


def run_agent_tests(config: dict, suite_id: Optional[str] = None,
                    tags: Optional[List[str]] = None, base_url: str = "http://localhost:5002") -> List[TestResult]:
    """Run test cases from the agent config."""
    test_config = config.get("test_config", {})
    all_cases = test_config.get("test_cases", [])

    if not all_cases:
        print("  No test_cases found in config.")
        return []

    # Filter by suite
    if suite_id:
        suites = test_config.get("test_suites", [])
        suite = next((s for s in suites if s["suite_id"] == suite_id), None)
        if not suite:
            print(f"  ERROR: Suite '{suite_id}' not found")
            return []
        case_ids = suite["test_case_ids"]
        all_cases = [c for c in all_cases if c["test_id"] in case_ids]
        print(f"  Running suite: {suite['name']} ({len(all_cases)} tests)")

    # Filter by tags
    if tags:
        all_cases = [c for c in all_cases if any(t in c.get("tags", []) for t in tags)]

    # Filter enabled only
    all_cases = [c for c in all_cases if c.get("enabled", True)]

    if not all_cases:
        print("  No matching test cases.")
        return []

    print(f"  Executing {len(all_cases)} test cases against {base_url}\n")

    results = []
    for i, tc in enumerate(all_cases, 1):
        sys.stdout.write(f"  [{i}/{len(all_cases)}] {tc['test_id']}: {tc['name']}...")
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


def print_summary(results: List[TestResult], agent_name: str = "") -> None:
    """Print test execution summary."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "PASSED")
    failed = sum(1 for r in results if r.status == "FAILED")
    errors = sum(1 for r in results if r.status == "ERROR")

    title = f"  {agent_name} " if agent_name else "  "
    print(f"\n  {'─' * 50}")
    print(f"{title}Results: {passed}/{total} passed | {failed} failed | {errors} errors")
    print(f"  {'─' * 50}")


def generate_html_report(all_results: Dict[str, List[TestResult]], output_path: str) -> None:
    """Generate combined HTML report for all agents."""
    total = sum(len(r) for r in all_results.values())
    passed = sum(sum(1 for r in results if r.status == "PASSED") for results in all_results.values())
    failed = sum(sum(1 for r in results if r.status == "FAILED") for results in all_results.values())
    errors = sum(sum(1 for r in results if r.status == "ERROR") for results in all_results.values())
    pass_rate = (passed / total * 100) if total else 0

    agent_sections = ""
    for agent_name, results in all_results.items():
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
                <td>{r.test_id}</td><td>{r.name}</td>
                <td style="color:{color};font-weight:600">{r.status}</td>
                <td>{r.duration_ms:.0f}ms</td>
                <td class="details">{details}</td>
            </tr>"""

        a_total = len(results)
        a_passed = sum(1 for r in results if r.status == "PASSED")
        agent_sections += f"""
        <div class="section">
            <h2>{agent_name} <span class="badge">{a_passed}/{a_total}</span></h2>
            <table><tr><th>ID</th><th>Name</th><th>Status</th><th>Duration</th><th>Details</th></tr>{rows}</table>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>PHTN.AI Sub-Agent Test Report</title>
    <style>
        *{{margin:0;padding:0;box-sizing:border-box}}
        body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f1419;color:#e8eaed;padding:2rem}}
        .container{{max-width:1400px;margin:0 auto}}
        h1{{font-size:1.6rem;margin-bottom:0.5rem;background:linear-gradient(135deg,#00d4aa,#7c3aed);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
        .subtitle{{color:#9aa0a6;margin-bottom:2rem}}
        .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1rem;margin-bottom:2rem}}
        .card{{background:#1a2332;border:1px solid #2d3748;border-radius:12px;padding:1.2rem;text-align:center}}
        .card-value{{font-size:1.8rem;font-weight:700;color:#00d4aa}}
        .card-value.fail{{color:#f87171}}
        .card-value.warn{{color:#fbbf24}}
        .card-label{{font-size:0.75rem;color:#9aa0a6;text-transform:uppercase;margin-top:0.25rem}}
        .section{{background:#1a2332;border:1px solid #2d3748;border-radius:12px;padding:1.5rem;margin-bottom:1.5rem}}
        .section h2{{font-size:1.1rem;margin-bottom:1rem}}
        .badge{{font-size:0.8rem;color:#9aa0a6;font-weight:400}}
        table{{width:100%;border-collapse:collapse}}
        th,td{{padding:0.6rem 0.8rem;text-align:left;border-bottom:1px solid #2d3748;font-size:0.8rem}}
        th{{color:#9aa0a6;text-transform:uppercase;font-size:0.65rem}}
        .details{{font-size:0.7rem;color:#9aa0a6;max-width:400px}}
        footer{{text-align:center;margin-top:2rem;color:#6b7280;font-size:0.7rem}}
    </style>
</head>
<body>
<div class="container">
    <h1>PHTN.AI Sub-Agent Test Report</h1>
    <p class="subtitle">Generated: {datetime.now(timezone.utc).isoformat()} | Schema-driven test execution</p>
    <div class="grid">
        <div class="card"><div class="card-value">{total}</div><div class="card-label">Total</div></div>
        <div class="card"><div class="card-value">{passed}</div><div class="card-label">Passed</div></div>
        <div class="card"><div class="card-value fail">{failed}</div><div class="card-label">Failed</div></div>
        <div class="card"><div class="card-value warn">{errors}</div><div class="card-label">Errors</div></div>
        <div class="card"><div class="card-value{' fail' if pass_rate < 95 else ''}">{pass_rate:.0f}%</div><div class="card-label">Pass Rate</div></div>
    </div>
    {agent_sections}
    <footer>PHTN.AI Sub-Agent Framework | Schema-Driven Test Runner v1.0</footer>
</div>
</body>
</html>"""

    Path(output_path).write_text(html)
    print(f"\n  HTML report: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="PHTN.AI Sub-Agent Schema-Driven Test Runner")
    parser.add_argument("--config", type=str, default=None,
                       help="Path to PHTN-AGENT.json (single agent)")
    parser.add_argument("--port", type=int, default=None,
                       help="Override agent port")
    parser.add_argument("--base-url", type=str, default=None,
                       help="Override base URL")
    parser.add_argument("--suite", type=str, default=None,
                       help="Run specific test suite")
    parser.add_argument("--tag", type=str, nargs="*", default=None,
                       help="Filter by tags")
    parser.add_argument("--all-agents", action="store_true",
                       help="Run tests for all sub-agents in phtnai-sub-agents/")
    parser.add_argument("--json", type=str, default=None, help="Save JSON report")
    parser.add_argument("--html", type=str, default=None, help="Save HTML report")

    args = parser.parse_args()

    print("\n" + "=" * 70)
    print("  PHTN.AI SUB-AGENT SCHEMA-DRIVEN TEST RUNNER")
    print("=" * 70)

    all_results: Dict[str, List[TestResult]] = {}

    if args.all_agents:
        # Find all sub-agent configs
        if not SUB_AGENTS_DIR.exists():
            print(f"  ERROR: Sub-agents directory not found: {SUB_AGENTS_DIR}")
            sys.exit(1)

        for agent_dir in sorted(SUB_AGENTS_DIR.iterdir()):
            config_path = agent_dir / "framework" / ".phtnai" / "PHTN-AGENT.json"
            if config_path.exists():
                config = load_config(str(config_path))
                port = config.get("deployment_metadata", {}).get("port", 5002)
                base_url = f"http://localhost:{port}"
                agent_name = config.get("name", agent_dir.name)

                print(f"\n  --- {agent_name} ({base_url}) ---")
                results = run_agent_tests(config, suite_id=args.suite, tags=args.tag, base_url=base_url)
                if results:
                    all_results[agent_name] = results
                    print_summary(results, agent_name)
    else:
        config_path = args.config or str(DEFAULT_CONFIG_PATH)
        print(f"  Config:    {config_path}")

        config = load_config(config_path)
        port = args.port or config.get("deployment_metadata", {}).get("port", 5002)
        base_url = args.base_url or f"http://localhost:{port}"
        agent_name = config.get("name", "sub-agent")

        print(f"  Agent:     {agent_name}")
        print(f"  Base URL:  {base_url}")
        if args.suite:
            print(f"  Suite:     {args.suite}")
        if args.tag:
            print(f"  Tags:      {args.tag}")
        print("=" * 70 + "\n")

        results = run_agent_tests(config, suite_id=args.suite, tags=args.tag, base_url=base_url)
        if results:
            all_results[agent_name] = results
            print_summary(results, agent_name)

    if not all_results:
        print("\n  No test results.")
        return

    # Summary
    total = sum(len(r) for r in all_results.values())
    passed = sum(sum(1 for r in results if r.status == "PASSED") for results in all_results.values())
    failed = sum(sum(1 for r in results if r.status == "FAILED") for results in all_results.values())

    print(f"\n{'=' * 70}")
    print(f"  OVERALL: {passed}/{total} passed | {failed} failed")
    print(f"  RESULT: {'ALL TESTS PASSED' if failed == 0 else 'TESTS FAILED'}")
    print(f"{'=' * 70}")

    # Reports
    output_dir = SCRIPT_DIR / "results"
    output_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = args.json or str(output_dir / f"results_{timestamp}.json")
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "agents": {name: [r.to_dict() for r in results] for name, results in all_results.items()},
        "summary": {"total": total, "passed": passed, "failed": failed},
    }
    Path(json_path).write_text(json.dumps(report, indent=2))
    print(f"\n  JSON report: {json_path}")

    html_path = args.html or str(output_dir / f"report_{timestamp}.html")
    generate_html_report(all_results, html_path)

    sys.exit(1 if failed > 0 else 0)


if __name__ == "__main__":
    main()
