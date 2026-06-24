# PHTN.AI Sub-Agent Playwright Verification Tests

Single sub-agent verification using Playwright — tests each sub-agent independently via parameterized projects.

## Prerequisites

- Node.js 18+
- Sub-agents running on ports `5002`, `5003`, `5004`

## Setup

```bash
cd tests/playwright
npm install
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright install chromium
```

## Run All Tests (all 3 agents)

```bash
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright test
```

## Run by Agent

| Command | Target |
|---------|--------|
| `npm run test:fetcher` | data_fetcher_agent (port 5002) |
| `npm run test:validator` | data_validator_agent (port 5003) |
| `npm run test:processor` | data_processor_agent (port 5004) |

## Run by Category (all agents)

| Command | What |
|---------|------|
| `npm run test:smoke` | Health, agent card, probes, RPC health |
| `npm run test:execution` | JSON-RPC execute, message/send, skill routing |
| `npm run test:error` | Invalid methods, malformed requests, resilience |
| `npm run test:performance` | Latency SLAs, throughput, concurrent requests |

## Run with Custom URLs

```bash
DATA_FETCHER_URL=https://az-dev.phtn.ai/fetcher \
DATA_VALIDATOR_URL=https://az-dev.phtn.ai/validator \
DATA_PROCESSOR_URL=https://az-dev.phtn.ai/processor \
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright test
```

## View HTML Report

```bash
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright show-report
```

## Test Inventory

Each test runs 3 times (once per sub-agent project).

### smoke.spec.ts (8 tests x 3 agents = 24)

| ID | Test |
|----|------|
| SUB-SMOKE-001 | Health endpoint is healthy |
| SUB-SMOKE-002 | Health includes component details |
| SUB-SMOKE-003 | Agent card is valid |
| SUB-SMOKE-004 | Liveness probe responds |
| SUB-SMOKE-005 | Readiness probe responds |
| SUB-SMOKE-006 | Status endpoint returns agent info |
| SUB-SMOKE-007 | RPC health.check method works |
| SUB-SMOKE-008 | RPC a2a.describe returns agent card |

### execution.spec.ts (5 tests x 3 agents = 15)

| ID | Test |
|----|------|
| SUB-EXEC-001 | agent.execute completes successfully |
| SUB-EXEC-002 | agent.execute with skill routing |
| SUB-EXEC-003 | agent.execute returns context |
| SUB-EXEC-004 | agent.execute preserves request ID |
| SUB-EXEC-005 | Multiple sequential executions succeed |

### error-handling.spec.ts (7 tests x 3 agents = 21)

| ID | Test |
|----|------|
| SUB-ERR-001 | Invalid RPC method returns -32601 |
| SUB-ERR-002 | Missing method field returns error |
| SUB-ERR-003 | Empty params on agent.execute |
| SUB-ERR-004 | Non-existent REST endpoint returns 404 |
| SUB-ERR-005 | Large payload handled without crash |
| SUB-ERR-006 | Multiple rapid requests do not crash |
| SUB-ERR-007 | Concurrent agent.execute requests handled |

### performance.spec.ts (7 tests x 3 agents = 21)

| ID | Test |
|----|------|
| SUB-PERF-001 | Health endpoint under 500ms |
| SUB-PERF-002 | Agent card under 500ms |
| SUB-PERF-003 | RPC health.check under 200ms |
| SUB-PERF-004 | agent.execute under 10s |
| SUB-PERF-005 | 5 concurrent RPC requests under 5s |
| SUB-PERF-006 | Response times are consistent |
| SUB-PERF-007 | Throughput: 20 health requests in 5s |

## Total: 27 tests x 3 agents = 81 test executions

## Output

- HTML Report: `playwright-report/index.html`
- JSON Results: `results/results.json`
- Artifacts: `results/artifacts/`

## Architecture

```
Playwright Test Runner
    │
    ├── Project: data-fetcher  → http://localhost:5002
    ├── Project: data-validator → http://localhost:5003
    └── Project: data-processor → http://localhost:5004
         │
         ├── smoke.spec.ts     → GET /health, /livez, /readyz, /status, /capabilities
         ├── execution.spec.ts → POST /rpc (agent.execute, message/send)
         ├── error.spec.ts     → POST /rpc (invalid methods, edge cases)
         └── perf.spec.ts      → Latency, throughput, concurrency
```
