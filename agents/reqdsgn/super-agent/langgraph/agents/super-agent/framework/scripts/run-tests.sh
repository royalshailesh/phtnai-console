#!/bin/bash

###############################################################################
# PHTN.AI Super-Agent Framework  -  Test Runner
###############################################################################

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_DIR="$(dirname "$SCRIPT_DIR")"
TESTS_DIR="$FRAMEWORK_DIR/tests"
REPORT_DIR="$FRAMEWORK_DIR/test-reports"
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
REPORT_FILE="$REPORT_DIR/test-report-${TIMESTAMP}.txt"

mkdir -p "$REPORT_DIR"

divider() {
    echo -e "${DIM}────────────────────────────────────────────────────────────────${NC}"
}

echo ""
echo -e "${BLUE}${BOLD}================================================================${NC}"
echo -e "${BLUE}${BOLD}  PHTN.AI Super-Agent Framework  -  Unit Test Runner${NC}"
echo -e "${BLUE}${BOLD}================================================================${NC}"
echo -e "${DIM}  $(date '+%Y-%m-%d %H:%M:%S')${NC}"
echo ""

if [ ! -d "$TESTS_DIR" ]; then
    echo -e "${RED}  Tests directory not found: $TESTS_DIR${NC}"
    exit 1
fi

cd "$FRAMEWORK_DIR" || exit 1

# Set PYTHONPATH so imports resolve from src/
export PYTHONPATH="$FRAMEWORK_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

# Activate venv if available
if [ -z "$VIRTUAL_ENV" ]; then
    for venv_path in "$FRAMEWORK_DIR/venv" "$FRAMEWORK_DIR/../venv"; do
        if [ -f "$venv_path/bin/activate" ]; then
            source "$venv_path/bin/activate"
            break
        fi
    done
fi

# Verify pytest
if ! python3 -m pytest --version >/dev/null 2>&1; then
    echo -e "${RED}  pytest not found. Install: pip install pytest pytest-asyncio${NC}"
    exit 1
fi

# Default to unit tests; pass "all" as first arg to include integration
TEST_TARGET="${1:-tests/unit/}"
PYTEST_ARGS=( "$TEST_TARGET" -v --tb=short --no-header )
if python3 -c "import pytest_cov" 2>/dev/null; then
    PYTEST_ARGS+=( "--cov=$FRAMEWORK_DIR" "--cov-report=term-missing:skip-covered" )
    echo -e "${CYAN}  Coverage: enabled (pytest-cov)${NC}"
else
    echo -e "${YELLOW}  Coverage: skipped (install pytest-cov to enable)${NC}"
fi

divider
echo -e "${BLUE}  Running tests ...${NC}"
echo ""

python3 -m pytest "${PYTEST_ARGS[@]}" 2>&1 | tee "$REPORT_FILE"
EXIT_CODE=${PIPESTATUS[0]}

echo ""
divider

# Parse counts from the pytest summary line, e.g. "65 passed, 2 failed"
SUMMARY_LINE=$(grep -E '[0-9]+ passed' "$REPORT_FILE" | tail -1)
PASS_COUNT=$(echo "$SUMMARY_LINE"  | grep -oE '[0-9]+ passed'  | grep -oE '[0-9]+' || echo 0)
FAIL_COUNT=$(echo "$SUMMARY_LINE"  | grep -oE '[0-9]+ failed'  | grep -oE '[0-9]+' || echo 0)
SKIP_COUNT=$(echo "$SUMMARY_LINE"  | grep -oE '[0-9]+ skipped' | grep -oE '[0-9]+' || echo 0)
WARN_COUNT=$(echo "$SUMMARY_LINE"  | grep -oE '[0-9]+ warning' | grep -oE '[0-9]+' || echo 0)

: "${PASS_COUNT:=0}"
: "${FAIL_COUNT:=0}"
: "${SKIP_COUNT:=0}"

echo ""
echo -e "${BOLD}  SUMMARY${NC}"
divider
printf "  ${GREEN}Passed  : %s${NC}\n" "$PASS_COUNT"
printf "  ${RED}Failed  : %s${NC}\n" "$FAIL_COUNT"
printf "  ${YELLOW}Skipped : %s${NC}\n" "$SKIP_COUNT"
printf "  ${DIM}Warnings: %s${NC}\n" "${WARN_COUNT:-0}"
divider

if [ -n "$FAIL_COUNT" ] && [ "$FAIL_COUNT" -gt 0 ] 2>/dev/null; then
    echo ""
    echo -e "${RED}${BOLD}  FAILURES:${NC}"
    grep -E "^FAILED" "$REPORT_FILE" | while IFS= read -r line; do
        echo -e "  ${RED}  $line${NC}"
    done
    divider
fi

echo -e "${DIM}  Report: ${REPORT_FILE}${NC}"
echo ""

if [ "$EXIT_CODE" -eq 0 ]; then
    echo -e "${GREEN}${BOLD}  ALL TESTS PASSED${NC}"
else
    echo -e "${RED}${BOLD}  TESTS FAILED (exit code: $EXIT_CODE)${NC}"
fi
echo ""
exit "$EXIT_CODE"
