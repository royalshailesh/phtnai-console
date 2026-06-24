# PHTN.AI Super-Agent Schema-Driven Test Runner

Reads test cases defined in the schema object (`PHTN-SCHEMA.json`) and executes them against the running super-agent. Produces HTML and JSON reports.

Zero external dependencies — uses only Python standard library.

## How It Works

1. Users define test cases in the platform UI (Agent Studio > Orchestration > Super Agent > Test Cases)
2. Test cases are stored in the schema object (`PHTN-SCHEMA.json` → `testCases.cases`)
3. This runner reads those definitions and executes them against the live super-agent
4. Results are reported in HTML/JSON with pass/fail, latency, and assertion details

## Commands

```bash
cd /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-superagent-framework/langgraph/agents/super-agent/framework/tests/e2e
```

### Run All Tests

```bash
python3 test_runner.py
```

### Run Specific Suite

```bash
# Smoke tests only (health check + sub-agent connectivity)
python3 test_runner.py --suite SUITE-SMOKE

# Full orchestration suite
python3 test_runner.py --suite SUITE-ORCHESTRATION

# Performance suite
python3 test_runner.py --suite SUITE-PERFORMANCE
```

### Filter by Tags

```bash
python3 test_runner.py --tag smoke
python3 test_runner.py --tag orchestration
python3 test_runner.py --tag e2e
python3 test_runner.py --tag negative
```

### Custom Schema Object Path

```bash
python3 test_runner.py --schema /path/to/PHTN-SCHEMA.json
```

### Custom Base URL

```bash
python3 test_runner.py --base-url http://localhost:5001
python3 test_runner.py --base-url http://staging-super-agent:5001
```

### Custom Report Output

```bash
python3 test_runner.py --html report.html --json results.json
```

### Combined Example

```bash
python3 test_runner.py --suite SUITE-SMOKE --base-url http://localhost:5001 --html smoke-report.html
```

## Test Cases Defined (in PHTN-SCHEMA.json)

| ID | Name | Type | Category |
|----|------|------|----------|
| TC-SA-001 | Health Check | UNIT | SMOKE |
| TC-SA-002 | Full Orchestration Flow | ORCHESTRATION | FUNCTIONAL |
| TC-SA-003 | Sub-Agent Health Verification | INTEGRATION | SMOKE |
| TC-SA-004 | Timeout Handling | ORCHESTRATION | NEGATIVE |
| TC-SA-005 | Load Test 100 Concurrent | PERFORMANCE | SLA |
| TC-SA-006 | Dashboard Accessibility | E2E | SMOKE |

## Test Suites

| Suite ID | Name | Tests |
|----------|------|-------|
| SUITE-SMOKE | Smoke Test Suite | TC-SA-001, TC-SA-003 |
| SUITE-ORCHESTRATION | Orchestration Test Suite | TC-SA-001, TC-SA-003, TC-SA-002, TC-SA-004 |
| SUITE-PERFORMANCE | Performance Test Suite | TC-SA-001, TC-SA-005 |

## Output

- Reports auto-saved to `tests/e2e/results/` with timestamps
- HTML report: dark-themed visual report with pass/fail per test case
- JSON report: machine-readable results for CI/CD integration
- Exit code: `0` if all pass, `1` if any fail (CI-friendly)
