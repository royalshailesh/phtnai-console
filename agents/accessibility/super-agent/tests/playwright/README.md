# PHTN.AI Super-Agent Playwright Verification Tests

Multi-Agent Orchestration verification using Playwright — tests the running super-agent and its sub-agents end-to-end.

## Prerequisites

- Node.js 18+
- Super-agent running on `http://localhost:5001`
- Sub-agents running on ports `5002`, `5003`, `5004`

## Setup

```bash
cd tests/playwright
npm install
npx playwright install chromium
```

## Run All Tests

```bash
npx playwright test
```

## Run by Category

| Command | What |
|---------|------|
| `npm run test:smoke` | Health, agent card, liveness, readiness |
| `npm run test:orchestration` | Full orchestration flow, delegation |
| `npm run test:error` | Invalid payloads, timeouts, resilience |
| `npm run test:dashboard` | Dashboard UI loads and renders |
| `npm run test:performance` | SLA compliance, throughput, concurrency |

## Run with Custom URL

```bash
SUPER_AGENT_URL=https://az-dev.phtn.ai/super-kys npx playwright test
```

## View HTML Report

```bash
npx playwright show-report
```

## Test Inventory

### smoke.spec.ts (10 tests)

| ID | Test |
|----|------|
| SA-SMOKE-001 | Super-agent is online |
| SA-SMOKE-002 | Agent card is valid |
| SA-SMOKE-003 | Liveness probe responds |
| SA-SMOKE-004 | Readiness probe responds |
| SA-SMOKE-005 | Orchestration config accessible |
| SA-SMOKE-006 | Sub-agents health endpoint |
| SA-SMOKE-007 | Metrics endpoint accessible |
| SA-SMOKE-008 | Sub-agents list matches schema |
| SA-SMOKE-009 | Individual sub-agent ports reachable |
| SA-SMOKE-010 | Individual sub-agent cards valid |

### orchestration.spec.ts (8 tests)

| ID | Test |
|----|------|
| SA-ORCH-001 | Full parallel-sequential orchestration completes |
| SA-ORCH-002 | Orchestration result contains output |
| SA-ORCH-003 | Orchestration handles JSON-RPC format |
| SA-ORCH-004 | Workflow config matches schema |
| SA-ORCH-005 | Orchestration preserves agent metadata |
| SA-ORCH-006 | Multiple orchestrations maintain state isolation |
| SA-ORCH-007 | Sub-agent delegation happens for all agents |
| SA-ORCH-008 | Orchestration returns within SLA (30s) |

### error-handling.spec.ts (10 tests)

| ID | Test |
|----|------|
| SA-ERR-001 | Empty payload returns graceful error |
| SA-ERR-002 | Invalid JSON-RPC method returns error |
| SA-ERR-003 | Invalid JSON-RPC format returns parse error |
| SA-ERR-004 | Non-existent endpoint returns 404 |
| SA-ERR-005 | Large payload handled without crash |
| SA-ERR-006 | Unavailable sub-agent degrades gracefully |
| SA-ERR-007 | Circuit breaker state is queryable |
| SA-ERR-008 | Kill switch / orchestration controller responds |
| SA-ERR-009 | Concurrent requests no race conditions |
| SA-ERR-010 | Concurrency limits endpoint reflects state |

### dashboard.spec.ts (8 tests)

| ID | Test |
|----|------|
| SA-DASH-001 | Dashboard page loads successfully |
| SA-DASH-002 | Dashboard contains root element |
| SA-DASH-003 | Dashboard renders React app content |
| SA-DASH-004 | Dashboard shows agent status information |
| SA-DASH-005 | Dashboard makes API calls to backend |
| SA-DASH-006 | Dashboard SSE stream connects |
| SA-DASH-007 | Dashboard is responsive (no JS errors) |
| SA-DASH-008 | Dashboard screenshot captures state |

### performance.spec.ts (9 tests)

| ID | Test |
|----|------|
| SA-PERF-001 | Root endpoint responds under 500ms |
| SA-PERF-002 | Agent card responds under 500ms |
| SA-PERF-003 | Health probes respond under 200ms |
| SA-PERF-004 | Single orchestration under 30s |
| SA-PERF-005 | 10 concurrent orchestrations under 60s |
| SA-PERF-006 | Response times are consistent |
| SA-PERF-007 | API metadata endpoints under 1s |
| SA-PERF-008 | Dashboard loads under 5s |
| SA-PERF-009 | Throughput: 20 requests in 10s window |

## Output

- HTML Report: `playwright-report/index.html`
- JSON Results: `results/results.json`
- Screenshots: `results/artifacts/`
- Traces: `results/artifacts/` (on retry)

## Architecture

```
Playwright Test Runner
    │
    ├── API Context (smoke, orchestration, error, performance)
    │       └── HTTP requests → Super-Agent (localhost:5001)
    │                               └── Delegates → Sub-Agents (5002-5004)
    │
    └── Browser Context (dashboard)
            └── Loads dashboard UI → Verifies rendering, API calls, SSE
```
