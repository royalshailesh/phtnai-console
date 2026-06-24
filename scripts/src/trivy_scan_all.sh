#!/usr/bin/env bash
# trivy_scan_all.sh — Build all 19 PHTN.AI images and scan each with Trivy.
#
# Fails (exit 1) if any image has a CRITICAL, HIGH, or MEDIUM CVE.
# A scan-results summary is written to trivy-results/ in the repo root.
#
# Usage:
#   bash scripts/src/trivy_scan_all.sh                  # build then scan
#   bash scripts/src/trivy_scan_all.sh --scan-only      # skip docker build
#   bash scripts/src/trivy_scan_all.sh --no-cache       # force clean build
#   bash scripts/src/trivy_scan_all.sh --image oreilly-backend  # single image
#   bash scripts/src/trivy_scan_all.sh --help
#
# Prerequisites:
#   - docker       (>= 20.x) in PATH and daemon running
#   - trivy        (>= 0.50) in PATH  — https://aquasecurity.github.io/trivy/
#     Install:  brew install aquasecurity/trivy/trivy   (macOS)
#               sudo snap install trivy                  (Ubuntu)
#               or download from GitHub Releases
#
# Environment variables:
#   TRIVY_SEVERITY  Override severity filter (default: CRITICAL,HIGH,MEDIUM)
#   TRIVY_FORMAT    Override output format   (default: table)
#   TRIVY_TIMEOUT   Per-image scan timeout   (default: 10m)

set -euo pipefail

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY="$REPO_ROOT/deployment"
RESULTS_DIR="$REPO_ROOT/trivy-results"

SEVERITY="${TRIVY_SEVERITY:-CRITICAL,HIGH,MEDIUM}"
FORMAT="${TRIVY_FORMAT:-table}"
SCAN_TIMEOUT="${TRIVY_TIMEOUT:-10m}"

SCAN_ONLY=false
NO_CACHE=""
FILTER_IMAGE=""

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
usage() {
    grep '^#' "$0" | head -20 | sed 's/^# \{0,1\}//'
    exit 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
while [[ $# -gt 0 ]]; do
    case "$1" in
        --scan-only)  SCAN_ONLY=true; shift ;;
        --no-cache)   NO_CACHE="--no-cache"; shift ;;
        --image)      FILTER_IMAGE="$2"; shift 2 ;;
        --help|-h)    usage ;;
        *) echo "[ERROR] Unknown argument: $1"; exit 1 ;;
    esac
done

# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GRN='\033[0;32m'
YLW='\033[0;33m'
BLU='\033[0;34m'
RST='\033[0m'

info()  { echo -e "${BLU}[INFO]${RST}  $*"; }
ok()    { echo -e "${GRN}[PASS]${RST}  $*"; }
warn()  { echo -e "${YLW}[WARN]${RST}  $*"; }
fail()  { echo -e "${RED}[FAIL]${RST}  $*"; }
hr()    { printf '%0.s─' {1..72}; echo; }

# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------
hr
info "PHTN.AI Trivy CVE scan — severity filter: $SEVERITY"
hr

for tool in docker trivy; do
    if ! command -v "$tool" &>/dev/null; then
        fail "$tool not found in PATH."
        case "$tool" in
            docker) echo "   Install Docker: https://docs.docker.com/get-docker/" ;;
            trivy)  echo "   Install Trivy:  https://aquasecurity.github.io/trivy/latest/getting-started/installation/" ;;
        esac
        exit 1
    fi
    info "$tool : $(${tool} --version 2>&1 | head -1)"
done

if ! docker info &>/dev/null; then
    fail "Docker daemon is not running. Start it and retry."
    exit 1
fi

if [[ ! -d "$DEPLOY" ]]; then
    fail "deployment/ not found at $DEPLOY"
    echo "   Run: python3 scripts/src/generate_deployment.py"
    exit 1
fi

mkdir -p "$RESULTS_DIR"

# ---------------------------------------------------------------------------
# Image → deployment directory mapping (same order as push_to_bitbucket.sh)
# ---------------------------------------------------------------------------
declare -A IMAGE_TO_DIR=(
    ["oreilly-frontend"]="$DEPLOY/frontend"
    ["oreilly-backend"]="$DEPLOY/backend"
    ["oreilly-accessibility-super-agent"]="$DEPLOY/super-agents/accessibility"
    ["oreilly-accessibility-site-crawler"]="$DEPLOY/sub-agents/accessibility/site_crawler_agent"
    ["oreilly-accessibility-site-auditor"]="$DEPLOY/sub-agents/accessibility/site_auditor_agent"
    ["oreilly-accessibility-a11y-reporter"]="$DEPLOY/sub-agents/accessibility/a11y_reporter_agent"
    ["oreilly-reqdsgn-super-agent"]="$DEPLOY/super-agents/reqdsgn"
    ["oreilly-reqdsgn-code-scanner"]="$DEPLOY/sub-agents/reqdsgn/code_scanner_agent"
    ["oreilly-reqdsgn-requirements-generator"]="$DEPLOY/sub-agents/reqdsgn/requirements_generator_agent"
    ["oreilly-reqdsgn-design-generator"]="$DEPLOY/sub-agents/reqdsgn/design_generator_agent"
    ["oreilly-reqdsgn-testcase-generator"]="$DEPLOY/sub-agents/reqdsgn/testcase_generator_agent"
    ["oreilly-reqdsgn-automation-generator"]="$DEPLOY/sub-agents/reqdsgn/automation_generator_agent"
    ["oreilly-reqdsgn-gap-analyzer"]="$DEPLOY/sub-agents/reqdsgn/gap_analyzer_agent"
    ["oreilly-prregression-super-agent"]="$DEPLOY/super-agents/prregression"
    ["oreilly-prregression-pr-diff-analyzer"]="$DEPLOY/sub-agents/prregression/pr_diff_analyzer_agent"
    ["oreilly-prregression-code-graph-builder"]="$DEPLOY/sub-agents/prregression/code_graph_builder_agent"
    ["oreilly-prregression-feature-graph-builder"]="$DEPLOY/sub-agents/prregression/feature_graph_builder_agent"
    ["oreilly-prregression-test-bank-builder"]="$DEPLOY/sub-agents/prregression/test_bank_builder_agent"
    ["oreilly-prregression-regression-selector"]="$DEPLOY/sub-agents/prregression/regression_selector_agent"
)

# Ordered list — deterministic output.
ALL_IMAGES=(
    oreilly-frontend
    oreilly-backend
    oreilly-accessibility-super-agent
    oreilly-accessibility-site-crawler
    oreilly-accessibility-site-auditor
    oreilly-accessibility-a11y-reporter
    oreilly-reqdsgn-super-agent
    oreilly-reqdsgn-code-scanner
    oreilly-reqdsgn-requirements-generator
    oreilly-reqdsgn-design-generator
    oreilly-reqdsgn-testcase-generator
    oreilly-reqdsgn-automation-generator
    oreilly-reqdsgn-gap-analyzer
    oreilly-prregression-super-agent
    oreilly-prregression-pr-diff-analyzer
    oreilly-prregression-code-graph-builder
    oreilly-prregression-feature-graph-builder
    oreilly-prregression-test-bank-builder
    oreilly-prregression-regression-selector
)

# Apply --image filter if given.
if [[ -n "$FILTER_IMAGE" ]]; then
    if [[ -z "${IMAGE_TO_DIR[$FILTER_IMAGE]+_}" ]]; then
        fail "Unknown image name: $FILTER_IMAGE"
        echo "   Valid names: ${ALL_IMAGES[*]}"
        exit 1
    fi
    ALL_IMAGES=("$FILTER_IMAGE")
    info "Single-image mode: $FILTER_IMAGE"
fi

# ---------------------------------------------------------------------------
# Counters
# ---------------------------------------------------------------------------
TOTAL=${#ALL_IMAGES[@]}
BUILT=0
BUILD_FAILED=0
SCANNED=0
CLEAN=0
CVE_FOUND=0
SCAN_FAILED=0

FAILED_IMAGES=()

# ---------------------------------------------------------------------------
# Timestamp for this run (used in result filenames).
# ---------------------------------------------------------------------------
RUN_TS="$(date -u '+%Y%m%dT%H%M%SZ')"

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
hr
info "Processing $TOTAL image(s) ..."
hr

for image in "${ALL_IMAGES[@]}"; do
    src="${IMAGE_TO_DIR[$image]}"
    log_file="$RESULTS_DIR/${image}.${RUN_TS}.txt"

    echo ""
    echo -e "${BLU}━━━ $image ${RST}"
    echo "    Context : $src"
    echo "    Report  : $log_file"

    # ------------------------------------------------------------------
    # 1. Build
    # ------------------------------------------------------------------
    if [[ "$SCAN_ONLY" == "false" ]]; then
        if [[ ! -d "$src" ]]; then
            fail "Source directory missing: $src"
            echo "    Run: python3 scripts/src/generate_deployment.py"
            FAILED_IMAGES+=("$image (missing source dir)")
            (( BUILD_FAILED++ )) || true
            continue
        fi

        info "Building $image ..."
        # shellcheck disable=SC2086
        if docker build $NO_CACHE -t "$image:trivy-scan" "$src" \
               --label "trivy-scan=true" \
               --label "phtnai-image=$image" \
               -q &>/dev/null; then
            info "Build OK"
            (( BUILT++ )) || true
        else
            fail "docker build failed for $image"
            FAILED_IMAGES+=("$image (build failed)")
            (( BUILD_FAILED++ )) || true
            continue
        fi
    else
        # Verify the image tag exists locally.
        if ! docker image inspect "$image:trivy-scan" &>/dev/null; then
            warn "$image:trivy-scan not found locally — skipping scan."
            warn "  Run without --scan-only to build first."
            FAILED_IMAGES+=("$image (image not found — run without --scan-only)")
            (( BUILD_FAILED++ )) || true
            continue
        fi
    fi

    # ------------------------------------------------------------------
    # 2. Scan
    # ------------------------------------------------------------------
    info "Scanning $image:trivy-scan (severity: $SEVERITY) ..."
    (( SCANNED++ )) || true

    {
        echo "# Trivy CVE scan — $image"
        echo "# Image tag   : $image:trivy-scan"
        echo "# Severity    : $SEVERITY"
        echo "# Scanned at  : $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
        echo "# Trivy ver   : $(trivy --version 2>&1 | head -1)"
        echo ""
    } > "$log_file"

    # Run Trivy; capture exit code without triggering set -e.
    trivy image \
        --exit-code 1 \
        --severity "$SEVERITY" \
        --format "$FORMAT" \
        --timeout "$SCAN_TIMEOUT" \
        --no-progress \
        "$image:trivy-scan" \
        >> "$log_file" 2>&1 \
        && trivy_exit=0 || trivy_exit=$?

    case "$trivy_exit" in
        0)
            ok "$image — CLEAN (zero $SEVERITY CVEs)"
            (( CLEAN++ )) || true
            ;;
        1)
            fail "$image — CVEs found (see $log_file)"
            FAILED_IMAGES+=("$image (CVEs found — see $(basename "$log_file"))")
            (( CVE_FOUND++ )) || true
            # Print the relevant lines to stdout for immediate visibility.
            grep -E '(CRITICAL|HIGH|MEDIUM|Total:|CVE-)' "$log_file" | head -40 || true
            ;;
        *)
            fail "$image — trivy exited with code $trivy_exit (scan error)"
            FAILED_IMAGES+=("$image (trivy error — exit $trivy_exit)")
            (( SCAN_FAILED++ )) || true
            tail -5 "$log_file" || true
            ;;
    esac
done

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
hr
info "SCAN SUMMARY"
hr
echo "  Total images  : $TOTAL"
echo "  Built         : $BUILT"
if (( BUILD_FAILED > 0 )); then
    echo -e "  Build errors  : ${RED}$BUILD_FAILED${RST}"
fi
echo "  Scanned       : $SCANNED"
echo -e "  Clean         : ${GRN}$CLEAN${RST}"
if (( CVE_FOUND > 0 )); then
    echo -e "  CVEs found    : ${RED}$CVE_FOUND${RST}"
fi
if (( SCAN_FAILED > 0 )); then
    echo -e "  Scan errors   : ${YLW}$SCAN_FAILED${RST}"
fi
echo "  Reports dir   : $RESULTS_DIR"
hr

if (( ${#FAILED_IMAGES[@]} > 0 )); then
    echo ""
    fail "Images with issues:"
    for img in "${FAILED_IMAGES[@]}"; do
        echo "    • $img"
    done
    echo ""
    # Print remediation guidance for CVE failures.
    if (( CVE_FOUND > 0 )); then
        echo ""
        echo "━━━ REMEDIATION GUIDANCE ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo ""
        echo "  Python images (python:3.12-slim base)"
        echo "  ────────────────────────────────────"
        echo "  1. Pin to the latest digest to pull in upstream OS patches:"
        echo "       FROM python:3.12-slim@sha256:<current-digest>"
        echo "     Find the digest: docker pull python:3.12-slim && docker inspect python:3.12-slim | grep RepoDigests"
        echo ""
        echo "  2. For CVEs in apt packages installed in the Dockerfile (e.g. curl):"
        echo "       RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends curl \\"
        echo "           && rm -rf /var/lib/apt/lists/*"
        echo ""
        echo "  3. For CVEs in Python packages:"
        echo "       pip install --upgrade <package>  # bump the pinned version in requirements.txt"
        echo "     then re-run: bash scripts/src/trivy_scan_all.sh --no-cache"
        echo ""
        echo "  Frontend image (node:20-alpine + nginx:1.27-alpine base)"
        echo "  ──────────────────────────────────────────────────────────"
        echo "  1. Pin the nginx stage to the latest alpine digest:"
        echo "       FROM nginx:1.27-alpine@sha256:<current-digest>"
        echo ""
        echo "  2. For CVEs in Node packages bundled into the image:"
        echo "       pnpm audit --fix        # then commit package.json / pnpm-lock.yaml"
        echo ""
        echo "  3. node:20-alpine build stage is scratch-equivalent at runtime (only"
        echo "     the dist/ folder is copied). CVEs in the build stage only affect"
        echo "     build-time security — consider using node:20-alpine --platform to"
        echo "     pull the latest patch release."
        echo ""
        echo "  After fixing, rebuild and re-scan:"
        echo "    bash scripts/src/trivy_scan_all.sh [--no-cache] [--image <name>]"
        echo ""
        echo "  Trivy ignore file:"
        echo "    Create .trivyignore at the repo root to suppress accepted-risk CVEs:"
        echo "      # CVE-YYYY-NNNNN: accepted risk — rationale here"
        echo "      CVE-YYYY-NNNNN"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    fi
    echo ""
    exit 1
fi

echo ""
ok "All $SCANNED image(s) passed the CVE scan. Zero $SEVERITY vulnerabilities."
echo ""
exit 0
