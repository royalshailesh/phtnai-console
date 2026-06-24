#!/bin/bash
#
# PHTN.AI Super-Agent Load Test Runner
# =====================================
# Convenience wrapper for the load test script.
#
# Usage:
#   ./run_load_test.sh 100           # 100 requests, 10 concurrency
#   ./run_load_test.sh 500 50        # 500 requests, 50 concurrency
#   ./run_load_test.sh 1000 20 http://localhost:5001/orchestrate  # custom URL
#

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REQUESTS=${1:-100}
CONCURRENCY=${2:-10}
URL=${3:-"http://localhost:5001/"}
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT_DIR="${SCRIPT_DIR}/results"

mkdir -p "$OUTPUT_DIR"

echo ""
echo "  Starting load test: ${REQUESTS} requests @ ${CONCURRENCY} concurrency"
echo "  Results will be saved to: ${OUTPUT_DIR}/"
echo ""

python3 "${SCRIPT_DIR}/load_test.py" \
    -n "$REQUESTS" \
    -c "$CONCURRENCY" \
    --url "$URL" \
    --output "${OUTPUT_DIR}/result_${TIMESTAMP}.json" \
    --html "${OUTPUT_DIR}/report_${TIMESTAMP}.html"

echo ""
echo "  Done. Open the HTML report:"
echo "    open ${OUTPUT_DIR}/report_${TIMESTAMP}.html"
echo ""
