# PHTN.AI Sub-Agent Schema-Driven Test Runner

Reads test cases defined in the schema object (`PHTN-AGENT.json`) and executes them against running sub-agents. Supports JSON-RPC and REST endpoints. Produces HTML and JSON reports.

Zero external dependencies — uses only Python standard library.

## How It Works

1. Users define test cases in the platform UI (Agent Studio > Sub Agents > Test Cases)
2. Test cases are stored in the schema object (`PHTN-AGENT.json` → `test_config.test_cases`)
3. This runner reads those definitions and executes them against the live sub-agent(s)
4. Results are reported in HTML/JSON with pass/fail, latency, and assertion details

## Commands

```bash
cd /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-subagent-framework/agents/sub_agent/framework/tests/e2e
```

### Run Framework Tests (Default)

```bash
python3 test_runner.py
```

### Run ALL Sub-Agents (data_fetcher, data_validator, data_processor, human_approval)

```bash
python3 test_runner.py --all-agents
```

### Run Specific Sub-Agent

```bash
# Data Fetcher Agent (port 5002)
python3 test_runner.py --config /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-sub-agents/sub-agents/data_fetcher_agent/framework/.phtnai/PHTN-AGENT.json

# Data Validator Agent (port 5003)
python3 test_runner.py --config /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-sub-agents/sub-agents/data_validator_agent/framework/.phtnai/PHTN-AGENT.json

# Data Processor Agent (port 5004)
python3 test_runner.py --config /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-sub-agents/sub-agents/data_processor_agent/framework/.phtnai/PHTN-AGENT.json

# Human Approval Agent (port 5005)
python3 test_runner.py --config /Users/senthilkumar.shanmugam/Downloads/PHTN/platform/phtnai-platform/phtnai-framework/phtnai-sub-agents/sub-agents/human_approval_agent/framework/.phtnai/PHTN-AGENT.json
```

### Override Port or Base URL

```bash
python3 test_runner.py --port 5003
python3 test_runner.py --base-url http://localhost:5004
```

### Filter by Suite

```bash
# Smoke tests only
python3 test_runner.py --all-agents --suite SUITE-DATA-FETCHER-SMOKE

# Full suite
python3 test_runner.py --suite SUITE-FW-FULL
```

### Filter by Tags

```bash
python3 test_runner.py --all-agents --tag smoke
python3 test_runner.py --all-agents --tag rpc
python3 test_runner.py --tag security
python3 test_runner.py --tag negative
```

### Custom Report Output

```bash
python3 test_runner.py --all-agents --html report.html --json results.json
```

### Combined Example

```bash
python3 test_runner.py --all-agents --tag smoke --html smoke-report.html
```

## Test Cases Per Agent

Each sub-agent has 4 test cases:

| ID Pattern | Name | Type | Category |
|------------|------|------|----------|
| TC-{AGENT}-001 | Health Check | API | smoke |
| TC-{AGENT}-002 | Agent Card | API | smoke |
| TC-{AGENT}-003 | JSON-RPC Execute | CAPABILITY | functional |
| TC-{AGENT}-004 | Invalid RPC Method | API | negative |

## Sub-Agent Framework Tests

| ID | Name | Type | Category |
|----|------|------|----------|
| TC-FW-001 | Health Check | API | smoke |
| TC-FW-002 | Agent Card Endpoint | API | smoke |
| TC-FW-003 | JSON-RPC Execute | CAPABILITY | functional |
| TC-FW-004 | Guardrails Input Validation | UNIT | security |

## Test Suites

| Suite ID | Tests |
|----------|-------|
| SUITE-{AGENT}-SMOKE | Health + Agent Card |
| SUITE-{AGENT}-FULL | All 4 tests |
| SUITE-FW-SMOKE | Framework smoke tests |
| SUITE-FW-FULL | Framework full suite |

## Output

- Reports auto-saved to `tests/e2e/results/` with timestamps
- HTML report: dark-themed visual report grouped by agent
- JSON report: machine-readable results for CI/CD integration
- Exit code: `0` if all pass, `1` if any fail (CI-friendly)

## Port Reference

| Agent | Port |
|-------|------|
| data_fetcher_agent | 5002 |
| data_validator_agent | 5003 |
| data_processor_agent | 5004 |
| human_approval_agent | 5005 |
