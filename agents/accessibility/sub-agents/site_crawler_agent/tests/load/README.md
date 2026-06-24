# PHTN.AI Super-Agent Load Test

Load testing tool for the PHTN.AI Super-Agent orchestration endpoint. Zero external dependencies — uses only Python standard library.

## Files

| File | Description |
|------|-------------|
| `load_test.py` | Main load test script |
| `run_load_test.sh` | Convenience shell wrapper (auto-saves timestamped reports) |

## Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `-n`, `--requests` | Yes | — | Total number of requests to send |
| `-c`, `--concurrency` | No | 10 | Number of concurrent requests |
| `--url` | No | `http://localhost:5001/` | Super-agent target URL |
| `--payload` | No | `{"input": "Load test orchestration input"}` | Custom JSON payload |
| `--timeout` | No | 30 | Request timeout in seconds |
| `--output` | No | — | Save JSON report to file |
| `--html` | No | — | Save HTML report to file |

> If neither `--output` nor `--html` is specified, an HTML report is auto-generated in the script directory.

## Metrics Reported

- Total requests (successful / failed)
- Throughput (requests per second)
- Latency: Min, Max, Avg, Median (P50), P90, P95, P99
- Error breakdown by type

## Usage

```bash
# Quick test: 100 requests, 10 concurrent
python3 load_test.py -n 100 -c 10

# Medium load with HTML report
python3 load_test.py -n 500 -c 50 --html report.html

# Heavy load with both JSON and HTML output
python3 load_test.py -n 1000 -c 100 --output results.json --html report.html

# Custom payload and URL
python3 load_test.py -n 200 -c 20 --url http://localhost:5001/orchestrate \
    --payload '{"input": "custom test data"}'

# Using the shell wrapper (saves timestamped JSON + HTML to results/ folder)
./run_load_test.sh 500 20
./run_load_test.sh 1000 50 http://localhost:5001/orchestrate
```

## HTML Report

The generated HTML report includes:

- Summary cards (total requests, req/s, success rate, P95, concurrency, duration)
- Latency distribution table
- Visual histogram bar chart
- Results summary with success/failure counts
- Error breakdown (if any)

Dark-themed, responsive, opens in any browser.
