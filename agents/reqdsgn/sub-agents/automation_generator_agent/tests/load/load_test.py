#!/usr/bin/env python3
"""
PHTN.AI Super-Agent Load Test
==============================
Sends concurrent requests to the super-agent orchestration endpoint
and produces latency/throughput metrics with optional HTML report.

Zero external dependencies - uses only Python standard library.

Usage:
    python3 load_test.py -n 100 -c 10
    python3 load_test.py -n 500 -c 50 --url http://localhost:5001/
    python3 load_test.py -n 1000 -c 20 --output results.json --html report.html
"""

import argparse
import json
import math
import os
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class RequestResult:
    status: int
    latency_ms: float
    success: bool
    error: Optional[str] = None
    response_size: int = 0


@dataclass
class LoadTestReport:
    url: str
    total_requests: int
    concurrency: int
    start_time: str = ""
    end_time: str = ""
    duration_seconds: float = 0.0
    successful: int = 0
    failed: int = 0
    error_breakdown: Dict[str, int] = field(default_factory=dict)
    latencies_ms: List[float] = field(default_factory=list)

    @property
    def requests_per_second(self) -> float:
        if self.duration_seconds == 0:
            return 0.0
        return self.total_requests / self.duration_seconds

    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return (self.successful / self.total_requests) * 100

    @property
    def min_latency(self) -> float:
        return min(self.latencies_ms) if self.latencies_ms else 0.0

    @property
    def max_latency(self) -> float:
        return max(self.latencies_ms) if self.latencies_ms else 0.0

    @property
    def avg_latency(self) -> float:
        return sum(self.latencies_ms) / len(self.latencies_ms) if self.latencies_ms else 0.0

    @property
    def median_latency(self) -> float:
        return self._percentile(50)

    @property
    def p90_latency(self) -> float:
        return self._percentile(90)

    @property
    def p95_latency(self) -> float:
        return self._percentile(95)

    @property
    def p99_latency(self) -> float:
        return self._percentile(99)

    def _percentile(self, p: float) -> float:
        if not self.latencies_ms:
            return 0.0
        sorted_latencies = sorted(self.latencies_ms)
        idx = math.ceil(len(sorted_latencies) * p / 100) - 1
        return sorted_latencies[max(0, idx)]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "url": self.url,
            "total_requests": self.total_requests,
            "concurrency": self.concurrency,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": round(self.duration_seconds, 3),
            "successful": self.successful,
            "failed": self.failed,
            "success_rate_percent": round(self.success_rate, 2),
            "requests_per_second": round(self.requests_per_second, 2),
            "latency_ms": {
                "min": round(self.min_latency, 2),
                "max": round(self.max_latency, 2),
                "avg": round(self.avg_latency, 2),
                "median": round(self.median_latency, 2),
                "p90": round(self.p90_latency, 2),
                "p95": round(self.p95_latency, 2),
                "p99": round(self.p99_latency, 2),
            },
            "error_breakdown": self.error_breakdown,
        }


def send_request(url: str, payload_bytes: bytes, timeout: int, request_id: int) -> RequestResult:
    """Send a single POST request and record the result."""
    req = urllib.request.Request(
        url,
        data=payload_bytes,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            latency = (time.perf_counter() - start) * 1000
            status = resp.status
            success = 200 <= status < 400
            return RequestResult(
                status=status,
                latency_ms=latency,
                success=success,
                response_size=len(body),
            )
    except urllib.error.HTTPError as e:
        latency = (time.perf_counter() - start) * 1000
        error_msg = f"HTTP {e.code}"
        try:
            err_body = json.loads(e.read())
            error_msg = err_body.get("error", err_body.get("detail", error_msg))
        except Exception:
            pass
        return RequestResult(status=e.code, latency_ms=latency, success=False, error=error_msg)
    except urllib.error.URLError as e:
        latency = (time.perf_counter() - start) * 1000
        return RequestResult(status=0, latency_ms=latency, success=False, error=str(e.reason))
    except TimeoutError:
        latency = (time.perf_counter() - start) * 1000
        return RequestResult(status=0, latency_ms=latency, success=False, error="Timeout")
    except Exception as e:
        latency = (time.perf_counter() - start) * 1000
        return RequestResult(status=0, latency_ms=latency, success=False, error=str(e))


def run_load_test(
    url: str,
    payload: dict,
    num_requests: int,
    concurrency: int,
    timeout: int,
) -> LoadTestReport:
    """Execute the load test with bounded concurrency using ThreadPoolExecutor."""
    report = LoadTestReport(url=url, total_requests=num_requests, concurrency=concurrency)
    report.start_time = datetime.now(timezone.utc).isoformat()

    payload_bytes = json.dumps(payload).encode("utf-8")
    completed = 0

    wall_start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(send_request, url, payload_bytes, timeout, i)
            for i in range(num_requests)
        ]

        for future in as_completed(futures):
            result = future.result()
            completed += 1
            pct = (completed / num_requests) * 100
            status_char = "+" if result.success else "x"
            sys.stdout.write(
                f"\r  Progress: {completed}/{num_requests} ({pct:.0f}%) "
                f"| Last: {result.latency_ms:.0f}ms {status_char}"
            )
            sys.stdout.flush()

            report.latencies_ms.append(result.latency_ms)
            if result.success:
                report.successful += 1
            else:
                report.failed += 1
                err_key = result.error or "Unknown"
                report.error_breakdown[err_key] = report.error_breakdown.get(err_key, 0) + 1

    wall_end = time.perf_counter()
    report.end_time = datetime.now(timezone.utc).isoformat()
    report.duration_seconds = wall_end - wall_start

    sys.stdout.write("\n")
    return report


def print_report(report: LoadTestReport) -> None:
    """Print a formatted report to the terminal."""
    print("\n" + "=" * 70)
    print("  PHTN.AI SUPER-AGENT LOAD TEST REPORT")
    print("=" * 70)
    print(f"  Target URL:          {report.url}")
    print(f"  Total Requests:      {report.total_requests}")
    print(f"  Concurrency:         {report.concurrency}")
    print(f"  Duration:            {report.duration_seconds:.2f}s")
    print(f"  Throughput:          {report.requests_per_second:.2f} req/s")
    print("-" * 70)
    print(f"  Successful:          {report.successful} ({report.success_rate:.1f}%)")
    print(f"  Failed:              {report.failed}")
    print("-" * 70)
    print("  LATENCY (ms)")
    print(f"    Min:               {report.min_latency:.2f}")
    print(f"    Max:               {report.max_latency:.2f}")
    print(f"    Avg:               {report.avg_latency:.2f}")
    print(f"    Median (P50):      {report.median_latency:.2f}")
    print(f"    P90:               {report.p90_latency:.2f}")
    print(f"    P95:               {report.p95_latency:.2f}")
    print(f"    P99:               {report.p99_latency:.2f}")

    if report.error_breakdown:
        print("-" * 70)
        print("  ERRORS")
        for err, count in sorted(report.error_breakdown.items(), key=lambda x: -x[1]):
            print(f"    {err}: {count}")

    print("=" * 70)


def generate_html_report(report: LoadTestReport, output_path: str) -> None:
    """Generate a visual HTML report with charts."""
    data = report.to_dict()
    latencies = sorted(report.latencies_ms)

    num_buckets = 20
    if latencies:
        bucket_size = max(1, (latencies[-1] - latencies[0]) / num_buckets)
        buckets = []
        for i in range(num_buckets):
            lower = latencies[0] + i * bucket_size
            upper = lower + bucket_size
            count = sum(1 for lat in latencies if lower <= lat < upper)
            buckets.append({"range": f"{lower:.0f}-{upper:.0f}", "count": count})
        # Ensure last bucket captures the max value
        if buckets:
            buckets[-1]["count"] += sum(1 for lat in latencies if lat == latencies[-1] and latencies[0] + (num_buckets - 1) * bucket_size <= lat)
    else:
        buckets = []

    max_bucket_count = max((b["count"] for b in buckets), default=1)

    bars_html = ""
    for b in buckets:
        height_pct = max(2, (b["count"] / max(1, max_bucket_count)) * 100)
        bars_html += (
            f'<div class="bar" style="height:{height_pct}%" '
            f'data-tooltip="{b["range"]}ms: {b["count"]} reqs"></div>\n'
        )

    labels_html = ""
    for i, b in enumerate(buckets):
        if i % 4 == 0:
            labels_html += f'<span>{b["range"].split("-")[0]}</span>'

    errors_html = ""
    if data["error_breakdown"]:
        errors_html = '<div class="section"><h2>Errors</h2><ul class="errors-list">'
        for err, cnt in data["error_breakdown"].items():
            errors_html += f'<li><span>{err}</span><span class="fail-badge">{cnt}</span></li>'
        errors_html += "</ul></div>"

    success_class = " error" if data["success_rate_percent"] < 95 else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PHTN.AI Load Test Report</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #0f1419;
            color: #e8eaed;
            padding: 2rem;
            line-height: 1.6;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{
            font-size: 1.8rem;
            margin-bottom: 0.5rem;
            background: linear-gradient(135deg, #00d4aa, #7c3aed);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .subtitle {{ color: #9aa0a6; margin-bottom: 2rem; font-size: 0.9rem; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-bottom: 2rem; }}
        .card {{
            background: #1a2332;
            border: 1px solid #2d3748;
            border-radius: 12px;
            padding: 1.5rem;
            text-align: center;
        }}
        .card-value {{
            font-size: 2rem;
            font-weight: 700;
            color: #00d4aa;
        }}
        .card-value.error {{ color: #f87171; }}
        .card-value.warn {{ color: #fbbf24; }}
        .card-label {{ font-size: 0.8rem; color: #9aa0a6; margin-top: 0.25rem; text-transform: uppercase; letter-spacing: 0.05em; }}
        .section {{
            background: #1a2332;
            border: 1px solid #2d3748;
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
        }}
        .section h2 {{ font-size: 1.1rem; margin-bottom: 1rem; color: #e8eaed; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 0.75rem 1rem; text-align: left; border-bottom: 1px solid #2d3748; }}
        th {{ color: #9aa0a6; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }}
        td {{ font-family: 'SF Mono', monospace; font-size: 0.9rem; }}
        .bar-chart {{ display: flex; align-items: flex-end; gap: 2px; height: 150px; margin-top: 1rem; }}
        .bar {{
            flex: 1;
            background: linear-gradient(180deg, #00d4aa, #065f46);
            border-radius: 3px 3px 0 0;
            min-width: 8px;
            position: relative;
            transition: opacity 0.2s;
        }}
        .bar:hover {{ opacity: 0.8; }}
        .bar:hover::after {{
            content: attr(data-tooltip);
            position: absolute;
            bottom: 100%;
            left: 50%;
            transform: translateX(-50%);
            background: #374151;
            color: #fff;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.7rem;
            white-space: nowrap;
            z-index: 10;
        }}
        .bar-labels {{ display: flex; gap: 2px; margin-top: 0.5rem; }}
        .bar-labels span {{ flex: 1; text-align: center; font-size: 0.6rem; color: #6b7280; }}
        .success-badge {{ color: #34d399; font-weight: 600; }}
        .fail-badge {{ color: #f87171; font-weight: 600; }}
        .meta {{ display: flex; gap: 2rem; flex-wrap: wrap; margin-top: 1rem; font-size: 0.8rem; color: #6b7280; }}
        .percentile-bar {{
            height: 8px;
            background: #1f2937;
            border-radius: 4px;
            position: relative;
            margin: 0.5rem 0;
        }}
        .percentile-fill {{
            height: 100%;
            border-radius: 4px;
            background: linear-gradient(90deg, #00d4aa, #fbbf24, #f87171);
        }}
        .errors-list {{ list-style: none; }}
        .errors-list li {{
            padding: 0.5rem 0;
            border-bottom: 1px solid #2d3748;
            display: flex;
            justify-content: space-between;
        }}
        .errors-list li:last-child {{ border: none; }}
        footer {{ text-align: center; margin-top: 2rem; color: #6b7280; font-size: 0.75rem; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>PHTN.AI Super-Agent Load Test Report</h1>
        <p class="subtitle">Generated: {data['end_time']} | Target: {data['url']}</p>

        <div class="grid">
            <div class="card">
                <div class="card-value">{data['total_requests']}</div>
                <div class="card-label">Total Requests</div>
            </div>
            <div class="card">
                <div class="card-value">{data['requests_per_second']}</div>
                <div class="card-label">Requests/sec</div>
            </div>
            <div class="card">
                <div class="card-value{success_class}">{data['success_rate_percent']}%</div>
                <div class="card-label">Success Rate</div>
            </div>
            <div class="card">
                <div class="card-value warn">{data['latency_ms']['p95']}</div>
                <div class="card-label">P95 Latency (ms)</div>
            </div>
            <div class="card">
                <div class="card-value">{data['concurrency']}</div>
                <div class="card-label">Concurrency</div>
            </div>
            <div class="card">
                <div class="card-value">{data['duration_seconds']}s</div>
                <div class="card-label">Duration</div>
            </div>
        </div>

        <div class="section">
            <h2>Latency Distribution</h2>
            <table>
                <tr><th>Metric</th><th>Value (ms)</th></tr>
                <tr><td>Minimum</td><td>{data['latency_ms']['min']}</td></tr>
                <tr><td>Average</td><td>{data['latency_ms']['avg']}</td></tr>
                <tr><td>Median (P50)</td><td>{data['latency_ms']['median']}</td></tr>
                <tr><td>P90</td><td>{data['latency_ms']['p90']}</td></tr>
                <tr><td>P95</td><td>{data['latency_ms']['p95']}</td></tr>
                <tr><td>P99</td><td>{data['latency_ms']['p99']}</td></tr>
                <tr><td>Maximum</td><td>{data['latency_ms']['max']}</td></tr>
            </table>
            <div class="percentile-bar">
                <div class="percentile-fill" style="width: 100%"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.7rem; color:#6b7280;">
                <span>{data['latency_ms']['min']}ms</span>
                <span>P50: {data['latency_ms']['median']}ms</span>
                <span>P95: {data['latency_ms']['p95']}ms</span>
                <span>{data['latency_ms']['max']}ms</span>
            </div>
        </div>

        <div class="section">
            <h2>Latency Histogram</h2>
            <div class="bar-chart">
                {bars_html}
            </div>
            <div class="bar-labels">
                {labels_html}
            </div>
        </div>

        <div class="section">
            <h2>Results Summary</h2>
            <table>
                <tr><td>Successful</td><td><span class="success-badge">{data['successful']}</span></td></tr>
                <tr><td>Failed</td><td><span class="fail-badge">{data['failed']}</span></td></tr>
                <tr><td>Throughput</td><td>{data['requests_per_second']} req/s</td></tr>
                <tr><td>Total Duration</td><td>{data['duration_seconds']}s</td></tr>
            </table>
        </div>

        {errors_html}

        <div class="meta">
            <span>Start: {data['start_time']}</span>
            <span>End: {data['end_time']}</span>
            <span>Concurrency: {data['concurrency']}</span>
        </div>

        <footer>
            <p>PHTN.AI Sub-Agent Framework | Load Test Tool v1.0</p>
        </footer>
    </div>
</body>
</html>"""

    Path(output_path).write_text(html)
    print(f"  HTML report saved: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="PHTN.AI Super-Agent Load Test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 load_test.py -n 100 -c 10
  python3 load_test.py -n 500 -c 50 --url http://localhost:5001/
  python3 load_test.py -n 1000 -c 20 --output results.json --html report.html
        """,
    )
    parser.add_argument("-n", "--requests", type=int, required=True, help="Number of requests to send")
    parser.add_argument("-c", "--concurrency", type=int, default=10, help="Number of concurrent requests (default: 10)")
    parser.add_argument("--url", type=str, default="http://localhost:5001/", help="Super-agent URL (default: http://localhost:5001/)")
    parser.add_argument("--payload", type=str, default=None, help='JSON payload string (default: {"input": "Load test orchestration input"})')
    parser.add_argument("--timeout", type=int, default=30, help="Request timeout in seconds (default: 30)")
    parser.add_argument("--output", type=str, default=None, help="Save JSON report to file")
    parser.add_argument("--html", type=str, default=None, help="Save HTML report to file")

    args = parser.parse_args()

    if args.payload:
        try:
            payload = json.loads(args.payload)
        except json.JSONDecodeError:
            print("ERROR: Invalid JSON payload")
            sys.exit(1)
    else:
        payload = {"input": "Load test orchestration input"}

    print("\n" + "=" * 70)
    print("  PHTN.AI SUPER-AGENT LOAD TEST")
    print("=" * 70)
    print(f"  Target:       {args.url}")
    print(f"  Requests:     {args.requests}")
    print(f"  Concurrency:  {args.concurrency}")
    print(f"  Timeout:      {args.timeout}s")
    print(f"  Payload:      {json.dumps(payload)[:80]}")
    print("=" * 70)
    print()

    report = run_load_test(
        url=args.url,
        payload=payload,
        num_requests=args.requests,
        concurrency=args.concurrency,
        timeout=args.timeout,
    )

    print_report(report)

    if args.output:
        Path(args.output).write_text(json.dumps(report.to_dict(), indent=2))
        print(f"\n  JSON report saved: {args.output}")

    if args.html:
        generate_html_report(report, args.html)

    # Auto-generate HTML if neither output specified
    if not args.output and not args.html:
        default_html = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.html")
        generate_html_report(report, default_html)


if __name__ == "__main__":
    main()
