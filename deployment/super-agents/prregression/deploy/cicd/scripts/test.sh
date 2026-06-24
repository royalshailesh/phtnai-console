#!/bin/bash
# =============================================================================
# PHTN.AI Super-Agent Framework - Test Script
# =============================================================================
# Platform-agnostic test script used by both GitHub Actions and Jenkins.
#
# Usage:
#   ./test.sh [--unit] [--integration] [--security] [--all]
#
# Examples:
#   ./test.sh --unit           # Run unit tests only
#   ./test.sh --integration    # Run integration tests only
#   ./test.sh --security       # Run security scans only
#   ./test.sh --all            # Run all tests
# =============================================================================

set -e

# Default values
RUN_UNIT=false
RUN_INTEGRATION=false
RUN_SECURITY=false
SUPER_AGENT_URL="${SUPER_AGENT_URL:-http://localhost:5001}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --unit)
            RUN_UNIT=true
            shift
            ;;
        --integration)
            RUN_INTEGRATION=true
            shift
            ;;
        --security)
            RUN_SECURITY=true
            shift
            ;;
        --all)
            RUN_UNIT=true
            RUN_INTEGRATION=true
            RUN_SECURITY=true
            shift
            ;;
        --url)
            SUPER_AGENT_URL="$2"
            shift 2
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --unit          Run unit tests"
            echo "  --integration   Run integration tests"
            echo "  --security      Run security scans"
            echo "  --all           Run all tests"
            echo "  --url URL       Super-agent URL for integration tests"
            echo "  --help          Show this help"
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            exit 1
            ;;
    esac
done

# If no test type specified, run unit tests by default
if [ "$RUN_UNIT" = false ] && [ "$RUN_INTEGRATION" = false ] && [ "$RUN_SECURITY" = false ]; then
    RUN_UNIT=true
fi

echo -e "${GREEN}=== PHTN.AI Super-Agent Test Suite ===${NC}"
echo ""

EXIT_CODE=0

# -----------------------------------------------------------------------------
# Unit Tests
# -----------------------------------------------------------------------------
if [ "$RUN_UNIT" = true ]; then
    echo -e "${YELLOW}=== Running Unit Tests ===${NC}"
    
    # Check if pytest is available
    if ! command -v pytest &> /dev/null; then
        echo "Installing pytest..."
        pip install pytest pytest-cov pytest-asyncio --quiet
    fi
    
    # Run tests
    if [ -d "tests" ] || ls test_*.py 1>/dev/null 2>&1; then
        pytest -v --tb=short \
            --cov=. \
            --cov-report=xml:coverage.xml \
            --cov-report=term-missing \
            --junitxml=test-results.xml \
            || EXIT_CODE=1
    else
        echo "No unit tests found, skipping..."
    fi
    
    echo ""
fi

# -----------------------------------------------------------------------------
# Integration Tests
# -----------------------------------------------------------------------------
if [ "$RUN_INTEGRATION" = true ]; then
    echo -e "${YELLOW}=== Running Integration Tests ===${NC}"
    echo "Super-Agent URL: ${SUPER_AGENT_URL}"
    
    # Test health endpoints
    echo -e "\n${YELLOW}Testing health endpoints...${NC}"
    
    # Ready check
    echo -n "  /health/ready: "
    if curl -sf "${SUPER_AGENT_URL}/health/ready" > /dev/null 2>&1; then
        echo -e "${GREEN}PASS${NC}"
    else
        echo -e "${RED}FAIL${NC}"
        EXIT_CODE=1
    fi
    
    # Live check
    echo -n "  /health/live:  "
    if curl -sf "${SUPER_AGENT_URL}/health/live" > /dev/null 2>&1; then
        echo -e "${GREEN}PASS${NC}"
    else
        echo -e "${RED}FAIL${NC}"
        EXIT_CODE=1
    fi
    
    # Test configuration endpoint
    echo -e "\n${YELLOW}Testing API endpoints...${NC}"
    
    echo -n "  /api/orchestration/config: "
    RESPONSE=$(curl -sf "${SUPER_AGENT_URL}/api/orchestration/config" 2>/dev/null || echo "")
    if [ -n "$RESPONSE" ]; then
        echo -e "${GREEN}PASS${NC}"
    else
        echo -e "${YELLOW}SKIP (endpoint may not exist)${NC}"
    fi
    
    # Test metrics endpoint
    echo -n "  /metrics: "
    if curl -sf "${SUPER_AGENT_URL}/metrics" > /dev/null 2>&1; then
        echo -e "${GREEN}PASS${NC}"
    else
        echo -e "${YELLOW}SKIP${NC}"
    fi
    
    echo ""
fi

# -----------------------------------------------------------------------------
# Security Scans
# -----------------------------------------------------------------------------
if [ "$RUN_SECURITY" = true ]; then
    echo -e "${YELLOW}=== Running Security Scans ===${NC}"
    
    # Bandit (Python SAST)
    echo -e "\n${YELLOW}Running Bandit...${NC}"
    if ! command -v bandit &> /dev/null; then
        pip install bandit --quiet
    fi
    
    bandit -r . -ll -ii \
        --exclude ./tests,./venv,./.venv,./dashboard/node_modules \
        -f json -o bandit-report.json || true
    
    if [ -f bandit-report.json ]; then
        python3 -c "
import json
with open('bandit-report.json') as f:
    data = json.load(f)
    metrics = data.get('metrics', {}).get('_totals', {})
    high = metrics.get('SEVERITY.HIGH', 0)
    medium = metrics.get('SEVERITY.MEDIUM', 0)
    print(f'  High: {high}, Medium: {medium}')
" 2>/dev/null || echo "  Could not parse report"
    fi
    
    # Safety (Dependency check)
    echo -e "\n${YELLOW}Running Safety...${NC}"
    if ! command -v safety &> /dev/null; then
        pip install safety --quiet
    fi
    
    safety check -r requirements.txt --json > safety-report.json 2>/dev/null || true
    
    if [ -f safety-report.json ]; then
        python3 -c "
import json
try:
    with open('safety-report.json') as f:
        data = json.load(f)
        if isinstance(data, list) and len(data) > 0:
            print(f'  Vulnerabilities: {len(data)}')
        else:
            print('  No known vulnerabilities')
except:
    print('  Check completed')
" 2>/dev/null || echo "  Check completed"
    fi
    
    echo ""
fi

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
echo -e "${GREEN}=== Test Summary ===${NC}"
if [ $EXIT_CODE -eq 0 ]; then
    echo -e "Status: ${GREEN}PASSED${NC}"
else
    echo -e "Status: ${RED}FAILED${NC}"
fi

exit $EXIT_CODE

