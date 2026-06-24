#!/bin/bash
# =============================================================================
# PHTN.AI Super-Agent Framework - Load Test Runner
# =============================================================================
# 
# Usage:
#   ./run-load-test.sh [scenario] [options]
# 
# Scenarios:
#   ramp     - Gradual ramp up to 1000 users (default)
#   spike    - Burst test with 5000 users
#   endurance - Sustained 500 users for 30 minutes
#   quick    - Quick smoke test (100 users, 1 minute)
# 
# Options:
#   -h, --host HOST   Super-agent host (default: localhost)
#   -p, --port PORT   Super-agent port (default: 5001)
#   -u, --users N     Override number of users
#   -d, --duration S  Override duration in seconds
#   --report          Generate HTML report
# 
# Examples:
#   ./run-load-test.sh quick                    # Quick smoke test
#   ./run-load-test.sh ramp --report            # Ramp test with HTML report
#   ./run-load-test.sh spike -u 10000           # Spike test with 10k users
# =============================================================================

set -e

# Defaults
SCENARIO="ramp"
HOST="localhost"
PORT="5001"
USERS=""
DURATION=""
GENERATE_REPORT=false
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
JMETER_HOME="${JMETER_HOME:-}"
RESULTS_DIR="${SCRIPT_DIR}/results/$(date +%Y%m%d-%H%M%S)"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        ramp|spike|endurance|quick)
            SCENARIO="$1"
            shift
            ;;
        -h|--host)
            HOST="$2"
            shift 2
            ;;
        -p|--port)
            PORT="$2"
            shift 2
            ;;
        -u|--users)
            USERS="$2"
            shift 2
            ;;
        -d|--duration)
            DURATION="$2"
            shift 2
            ;;
        --report)
            GENERATE_REPORT=true
            shift
            ;;
        --help)
            head -35 "$0" | tail -30
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Check for JMeter
if [ -z "$JMETER_HOME" ]; then
    if command -v jmeter &> /dev/null; then
        JMETER_CMD="jmeter"
    else
        log_error "JMeter not found. Set JMETER_HOME or install JMeter."
        log_info "Install with: brew install jmeter (macOS) or apt install jmeter (Ubuntu)"
        exit 1
    fi
else
    JMETER_CMD="${JMETER_HOME}/bin/jmeter"
fi

# Scenario configurations
case $SCENARIO in
    quick)
        USERS="${USERS:-100}"
        DURATION="${DURATION:-60}"
        RAMP_TIME="10"
        log_info "Running QUICK smoke test"
        ;;
    ramp)
        USERS="${USERS:-1000}"
        DURATION="${DURATION:-900}"
        RAMP_TIME="300"
        log_info "Running RAMP UP test"
        ;;
    spike)
        USERS="${USERS:-5000}"
        DURATION="${DURATION:-180}"
        RAMP_TIME="60"
        log_info "Running SPIKE test"
        ;;
    endurance)
        USERS="${USERS:-500}"
        DURATION="${DURATION:-1800}"
        RAMP_TIME="60"
        log_info "Running ENDURANCE test"
        ;;
esac

# Create results directory
mkdir -p "$RESULTS_DIR"

log_info "Configuration:"
log_info "  Host: ${HOST}:${PORT}"
log_info "  Users: ${USERS}"
log_info "  Duration: ${DURATION}s"
log_info "  Ramp Time: ${RAMP_TIME}s"
log_info "  Results: ${RESULTS_DIR}"

# Check if super-agent is running
log_info "Checking super-agent health..."
if ! curl -sf "http://${HOST}:${PORT}/rpc" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","method":"health.check","id":"pre-test"}' > /dev/null 2>&1; then
    log_error "Super-agent not responding at http://${HOST}:${PORT}"
    log_error "Please start the super-agent first."
    exit 1
fi
log_info "Super-agent is healthy ✓"

# Build JMeter command
JMETER_ARGS=(
    -n
    -t "${SCRIPT_DIR}/super-agent-load-test.jmx"
    -l "${RESULTS_DIR}/results.jtl"
    -JHOST="${HOST}"
    -JPORT="${PORT}"
    -Jthreads="${USERS}"
    -Jramp_time="${RAMP_TIME}"
    -Jduration="${DURATION}"
)

if [ "$GENERATE_REPORT" = true ]; then
    JMETER_ARGS+=( -e -o "${RESULTS_DIR}/report" )
fi

# Run load test
log_info "Starting load test..."
log_info "Command: ${JMETER_CMD} ${JMETER_ARGS[*]}"
SCENARIO_UPPER=$(echo "$SCENARIO" | tr '[:lower:]' '[:upper:]')
echo ""
echo "============================================================"
echo "  PHTN.AI Super-Agent Load Test - ${SCENARIO_UPPER}"
echo "  ${USERS} users over ${DURATION} seconds"
echo "============================================================"
echo ""

START_TIME=$(date +%s)

"${JMETER_CMD}" "${JMETER_ARGS[@]}" 2>&1 | tee "${RESULTS_DIR}/console.log"

END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

echo ""
echo "============================================================"
echo "  Load Test Complete"
echo "  Duration: ${ELAPSED} seconds"
echo "============================================================"

# Generate summary
log_info "Generating summary..."

if [ -f "${RESULTS_DIR}/results.jtl" ]; then
    TOTAL=$(wc -l < "${RESULTS_DIR}/results.jtl" | tr -d ' ')
    ERRORS=$(grep -c ",false," "${RESULTS_DIR}/results.jtl" 2>/dev/null || echo "0")
    SUCCESS=$((TOTAL - ERRORS - 1))  # -1 for header
    ERROR_RATE=$(echo "scale=2; $ERRORS * 100 / $TOTAL" | bc 2>/dev/null || echo "N/A")
    
    echo ""
    echo "============================================================"
    echo "  SUMMARY"
    echo "============================================================"
    echo "  Total Requests:  ${TOTAL}"
    echo "  Successful:      ${SUCCESS}"
    echo "  Errors:          ${ERRORS}"
    echo "  Error Rate:      ${ERROR_RATE}%"
    echo "  Results:         ${RESULTS_DIR}/results.jtl"
    if [ "$GENERATE_REPORT" = true ]; then
        echo "  HTML Report:     ${RESULTS_DIR}/report/index.html"
    fi
    echo "============================================================"
fi

# Open report if generated
if [ "$GENERATE_REPORT" = true ] && [ -f "${RESULTS_DIR}/report/index.html" ]; then
    log_info "Opening HTML report..."
    if command -v open &> /dev/null; then
        open "${RESULTS_DIR}/report/index.html"
    elif command -v xdg-open &> /dev/null; then
        xdg-open "${RESULTS_DIR}/report/index.html"
    fi
fi

log_info "Done!"

