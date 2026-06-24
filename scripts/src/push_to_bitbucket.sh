#!/usr/bin/env bash
# push_to_bitbucket.sh — Push each of the 19 PHTN.AI deployment directories
# to its own Bitbucket branch as a flat root (Dockerfile at /).
#
# Usage:
#   bash scripts/src/push_to_bitbucket.sh                         # live push
#   bash scripts/src/push_to_bitbucket.sh --dry-run               # print only, no push
#   bash scripts/src/push_to_bitbucket.sh --build-check           # build+health-check, then push
#   bash scripts/src/push_to_bitbucket.sh --build-check --dry-run # build+health-check, no push
#
# Prerequisites:
#   - git remote "origin" points at the Bitbucket monorepo
#   - You have push access to oreilly-* branches
#   - python3 is in PATH (for verify_deployment_isolation.py)
#   - docker is in PATH (for --build-check)
#
# The script:
#   1. Runs verify_deployment_isolation.py — aborts on any violation.
#   2. Validates all 19 source directories exist.
#   3. [--build-check] Builds all 19 images in parallel; health-checks each
#      container sequentially (to avoid port collisions). Services that fail
#      build or health-check are SKIPPED (not pushed), but other services
#      continue normally.
#   4. For each passing service, creates a git worktree on a new orphan
#      branch, copies the deployment directory contents flat into it, and
#      force-pushes to the oreilly-* branch.
#   5. Cleans up all worktrees afterwards.
#   6. [--build-check] Removes the test images and prunes dangling layers.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEPLOY="$REPO_ROOT/deployment"
WORKTREE_BASE="$REPO_ROOT/.git/oreilly-worktrees"

DRY_RUN=false
BUILD_CHECK=false

for arg in "$@"; do
    case "$arg" in
        --dry-run)     DRY_RUN=true ;;
        --build-check) BUILD_CHECK=true ;;
        *) echo "[WARN] Unknown argument: $arg" ;;
    esac
done

[[ "$DRY_RUN"     == "true" ]] && echo "[DRY RUN] No branches will be pushed."
[[ "$BUILD_CHECK" == "true" ]] && echo "[BUILD CHECK] Will build and health-check all 19 images before pushing."

# ---------------------------------------------------------------------------
# Branch → deployment directory mapping
# ---------------------------------------------------------------------------
declare -A BRANCH_TO_DIR=(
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

# Ordered list so output is predictable.
BRANCHES=(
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

# ---------------------------------------------------------------------------
# Pre-flight: verify deployment/ exists
# ---------------------------------------------------------------------------
if [[ ! -d "$DEPLOY" ]]; then
    echo "[ERROR] deployment/ not found at $DEPLOY"
    echo "Run: python3 scripts/src/generate_deployment.py"
    exit 1
fi

# ---------------------------------------------------------------------------
# Pre-flight: verify import isolation
# ---------------------------------------------------------------------------
echo "==> Running deployment isolation check ..."
python3 "$SCRIPT_DIR/verify_deployment_isolation.py"
echo ""

# ---------------------------------------------------------------------------
# Validate all source directories exist before touching git
# ---------------------------------------------------------------------------
echo "==> Validating source directories ..."
all_ok=true
for branch in "${BRANCHES[@]}"; do
    src="${BRANCH_TO_DIR[$branch]}"
    if [[ ! -d "$src" ]]; then
        echo "  [MISSING] $branch → $src"
        all_ok=false
    else
        echo "  [OK]      $branch → $(basename "$src")"
    fi
done
if [[ "$all_ok" != "true" ]]; then
    echo ""
    echo "[ERROR] One or more source directories are missing."
    echo "Run: python3 scripts/src/generate_deployment.py"
    exit 1
fi
echo ""

# ---------------------------------------------------------------------------
# BUILD CHECK — build all 19 images in parallel, then health-check each one
# ---------------------------------------------------------------------------
# Maps branch → true/false; populated only when BUILD_CHECK=true.
declare -A CHECK_PASSED

if [[ "$BUILD_CHECK" == "true" ]]; then
    # Verify docker is available
    if ! command -v docker >/dev/null 2>&1; then
        echo "[ERROR] --build-check requires docker in PATH."
        exit 1
    fi

    # Unique tag prefix for this run (avoids collisions with concurrent runs)
    TAG_PREFIX="phtnai-chk-$$"

    # Temp dir for build logs and in-flight container IDs
    BUILD_TMP=$(mktemp -d)

    # Extend the EXIT trap to clean up test images and temp files.
    # (Worktree cleanup added below in the push section.)
    cleanup_build() {
        echo "==> Removing test images ..."
        for b in "${BRANCHES[@]}"; do
            docker rmi "${TAG_PREFIX}-${b}" >/dev/null 2>&1 || true
        done
        echo "==> Pruning dangling image layers ..."
        docker image prune -f >/dev/null 2>&1 || true
        rm -rf "$BUILD_TMP"
    }
    trap 'cleanup_build' EXIT

    # ------------------------------------------------------------------
    # Health check path per service type
    # ------------------------------------------------------------------
    health_path_for() {
        case "$1" in
            oreilly-frontend) echo "/health" ;;
            oreilly-backend)  echo "/health" ;;
            *)                echo "/health" ;;
        esac
    }

    # ------------------------------------------------------------------
    # Stub env vars for container startup
    #
    # Secrets are replaced with syntactically valid stubs so the process
    # can start.  PHTN_MOCK_LLM_ENABLED=true prevents LLM calls.
    # INTERNAL_ALLOW_UNAUTH=1 lets the BFF skip INTERNAL_TOKEN checks.
    # BFF_URL and AGENT_URL_* point at localhost (connections will fail,
    # but only on first real request — not during startup or /health).
    # ------------------------------------------------------------------
    STUB_ENV=(
        -e DATABASE_URL=postgresql://stub:stub@127.0.0.1:5432/stub
        -e SESSION_SECRET=stub-session-secret-32chars-healthck
        -e OPENAI_API_KEY=sk-stub-build-check-only
        -e INTERNAL_TOKEN=stub-internal-token
        -e PHTN_MOCK_LLM_ENABLED=true
        -e INTERNAL_ALLOW_UNAUTH=1
        -e BFF_URL=http://127.0.0.1:19999
        -e PHTNAI_PUBLIC_HOST=localhost
    )

    # ------------------------------------------------------------------
    # Phase 1 — Parallel docker build
    # ------------------------------------------------------------------
    echo "==> Phase 1/2: Building all ${#BRANCHES[@]} images in parallel ..."
    echo ""

    declare -A BUILD_PIDS
    for branch in "${BRANCHES[@]}"; do
        src="${BRANCH_TO_DIR[$branch]}"
        tag="${TAG_PREFIX}-${branch}"
        docker build -q -t "$tag" "$src" \
            >"$BUILD_TMP/${branch}.build.log" 2>&1 &
        BUILD_PIDS[$branch]=$!
    done

    # Wait for every build job and record results
    declare -A BUILD_OK
    build_failures=0
    for branch in "${BRANCHES[@]}"; do
        if wait "${BUILD_PIDS[$branch]}"; then
            BUILD_OK[$branch]=true
            echo "  [BUILD OK  ] $branch"
        else
            BUILD_OK[$branch]=false
            build_failures=$(( build_failures + 1 ))
            echo "  [BUILD FAIL] $branch"
            echo "  --- build log ---"
            sed 's/^/    /' "$BUILD_TMP/${branch}.build.log"
            echo "  -----------------"
        fi
    done
    echo ""

    # ------------------------------------------------------------------
    # Phase 2 — Sequential health checks (avoids host-port collisions)
    # ------------------------------------------------------------------
    echo "==> Phase 2/2: Health-checking containers ..."
    echo ""

    declare -A HEALTH_OK
    health_failures=0
    for branch in "${BRANCHES[@]}"; do
        if [[ "${BUILD_OK[$branch]}" != "true" ]]; then
            HEALTH_OK[$branch]=false
            CHECK_PASSED[$branch]=false
            continue
        fi

        tag="${TAG_PREFIX}-${branch}"
        hpath=$(health_path_for "$branch")

        # Per-branch non-secret env vars derived from each service's CONFIGMAP.md.
        # These supplement the global STUB_ENV (secrets + universal flags).
        # Agent URLs for super-agents point at loopback; connections will fail on
        # actual RPC calls but the /health endpoint never makes RPC calls.
        branch_env=()
        case "$branch" in
            oreilly-accessibility-super-agent)
                branch_env=(
                    -e PHTNAI_PRODUCT=accessibility
                    -e AGENT_URL_A11Y_REPORTER_AGENT=http://127.0.0.1:19901
                    -e AGENT_URL_SITE_AUDITOR_AGENT=http://127.0.0.1:19902
                    -e AGENT_URL_SITE_CRAWLER_AGENT=http://127.0.0.1:19903
                );;
            oreilly-reqdsgn-super-agent)
                branch_env=(
                    -e PHTNAI_PRODUCT=reqdsgn
                    -e AGENT_URL_AUTOMATION_GENERATOR_AGENT=http://127.0.0.1:19811
                    -e AGENT_URL_CODE_SCANNER_AGENT=http://127.0.0.1:19812
                    -e AGENT_URL_DESIGN_GENERATOR_AGENT=http://127.0.0.1:19813
                    -e AGENT_URL_GAP_ANALYZER_AGENT=http://127.0.0.1:19814
                    -e AGENT_URL_REQUIREMENTS_GENERATOR_AGENT=http://127.0.0.1:19815
                    -e AGENT_URL_TESTCASE_GENERATOR_AGENT=http://127.0.0.1:19816
                );;
            oreilly-prregression-super-agent)
                branch_env=(
                    -e PHTNAI_PRODUCT=prregression
                    -e AGENT_URL_CODE_GRAPH_BUILDER_AGENT=http://127.0.0.1:19921
                    -e AGENT_URL_FEATURE_GRAPH_BUILDER_AGENT=http://127.0.0.1:19922
                    -e AGENT_URL_PR_DIFF_ANALYZER_AGENT=http://127.0.0.1:19923
                    -e AGENT_URL_REGRESSION_SELECTOR_AGENT=http://127.0.0.1:19924
                    -e AGENT_URL_TEST_BANK_BUILDER_AGENT=http://127.0.0.1:19925
                );;
            oreilly-backend)
                branch_env=(
                    -e SUPER_AGENT_URL_ACCESSIBILITY=http://127.0.0.1:19700
                    -e SUPER_AGENT_URL_REQDSGN=http://127.0.0.1:19800
                    -e SUPER_AGENT_URL_PRREGRESSION=http://127.0.0.1:19900
                    -e COOKIE_SECURE=0
                    -e PHTNAI_HEALTH_CHECK_MODE=1
                );;
            oreilly-frontend)
                branch_env=();;
            *)
                # All sub-agents share these standard CONFIGMAP defaults.
                # prregression sub-agents also need a GITHUB_TOKEN stub.
                branch_env=(
                    -e PHTNAI_OPENAI_MODEL=gpt-4o-mini
                    -e MAX_CONCURRENT_REQUESTS=50
                    -e HTTPX_MAX_CONNECTIONS=100
                    -e HTTPX_MAX_KEEPALIVE_CONNECTIONS=20
                    -e HTTPX_KEEPALIVE_EXPIRY=30
                    -e IO_THREAD_POOL_SIZE=10
                    -e SHUTDOWN_TIMEOUT_SECONDS=15
                    -e PHTNAI_PUBLIC_HOST=localhost
                )
                # prregression sub-agents require GITHUB_TOKEN (secret stub)
                case "$branch" in
                    oreilly-prregression-*)
                        branch_env+=(-e GITHUB_TOKEN=stub-github-token-health-check)
                        ;;
                esac
                ;;
        esac

        # Start container; Docker assigns a random host port.
        cid=$(docker run -d --rm \
            "${STUB_ENV[@]}" \
            "${branch_env[@]}" \
            -p 0:8080 \
            "$tag" 2>/dev/null) || {
            echo "  [HEALTH FAIL] $branch — container failed to start"
            HEALTH_OK[$branch]=false
            CHECK_PASSED[$branch]=false
            health_failures=$(( health_failures + 1 ))
            continue
        }

        # Resolve the assigned host port (format: "0.0.0.0:NNNNN" or ":::NNNNN").
        # Use || host_port="" so that a non-zero exit from docker port (container
        # crashed before binding) doesn't abort the script under set -euo pipefail;
        # the empty-string guard below then marks only this service as failed.
        host_port=$(docker port "$cid" 8080/tcp 2>/dev/null \
            | head -1 | sed 's/.*://') || host_port=""

        if [[ -z "$host_port" ]]; then
            echo "  [HEALTH FAIL] $branch — could not resolve container port"
            echo "  --- container logs ---"
            docker logs "$cid" 2>&1 | tail -20 | sed 's/^/    /' || true
            echo "  ----------------------"
            docker stop "$cid" >/dev/null 2>&1 || true
            HEALTH_OK[$branch]=false
            CHECK_PASSED[$branch]=false
            health_failures=$(( health_failures + 1 ))
            continue
        fi

        # Poll the health endpoint for up to 30 s
        health_ok=false
        for _ in $(seq 1 30); do
            if curl -fsS --max-time 2 \
                "http://127.0.0.1:${host_port}${hpath}" >/dev/null 2>&1; then
                health_ok=true
                break
            fi
            sleep 1
        done

        if [[ "$health_ok" != "true" ]]; then
            echo "  --- container logs ---"
            docker logs "$cid" 2>&1 | tail -20 | sed 's/^/    /' || true
            echo "  ----------------------"
        fi

        docker stop "$cid" >/dev/null 2>&1 || true

        if [[ "$health_ok" == "true" ]]; then
            echo "  [HEALTH OK  ] $branch  (port ${host_port}${hpath})"
            HEALTH_OK[$branch]=true
            CHECK_PASSED[$branch]=true
        else
            echo "  [HEALTH FAIL] $branch  — ${hpath} did not respond within 30 s"
            HEALTH_OK[$branch]=false
            CHECK_PASSED[$branch]=false
            health_failures=$(( health_failures + 1 ))
        fi
    done
    echo ""

    # ------------------------------------------------------------------
    # Build-check summary
    # ------------------------------------------------------------------
    total_check_pass=0
    total_check_fail=0
    for branch in "${BRANCHES[@]}"; do
        if [[ "${CHECK_PASSED[$branch]}" == "true" ]]; then
            (( total_check_pass++ )) || true
        else
            (( total_check_fail++ )) || true
        fi
    done

    echo "==> Build-check summary:"
    echo "    Build failures : $build_failures"
    echo "    Health failures: $health_failures"
    echo "    Passed         : $total_check_pass / ${#BRANCHES[@]}"
    echo ""
    if (( total_check_fail > 0 )); then
        echo "    The following services FAILED and will NOT be pushed:"
        for branch in "${BRANCHES[@]}"; do
            if [[ "${CHECK_PASSED[$branch]}" != "true" ]]; then
                build_status="build:FAIL"
                health_status="health:SKIP"
                [[ "${BUILD_OK[$branch]:-false}" == "true" ]] && build_status="build:OK"
                [[ "${HEALTH_OK[$branch]:-false}" == "true" ]] && health_status="health:OK" \
                    || { [[ "${BUILD_OK[$branch]:-false}" == "true" ]] && health_status="health:FAIL"; }
                echo "      - $branch  ($build_status  $health_status)"
            fi
        done
        echo ""
    fi
fi

# ---------------------------------------------------------------------------
# Push each branch
# ---------------------------------------------------------------------------
mkdir -p "$WORKTREE_BASE"

# Extend the EXIT trap to also clean up worktrees (and the build cleanup trap
# may already be set above).
worktree_cleanup() {
    echo "==> Cleaning up worktrees ..."
    git -C "$REPO_ROOT" worktree prune 2>/dev/null || true
    rm -rf "$WORKTREE_BASE"
}

if [[ "$BUILD_CHECK" == "true" ]]; then
    # Combine: build cleanup runs first, then worktree cleanup.
    # (cleanup_build is already registered; add worktrees to EXIT.)
    trap 'worktree_cleanup; cleanup_build' EXIT
else
    trap 'worktree_cleanup' EXIT
fi

pushed=0
failed=0
skipped=0

for branch in "${BRANCHES[@]}"; do
    src="${BRANCH_TO_DIR[$branch]}"
    wt="$WORKTREE_BASE/$branch"

    echo "---"
    echo "Branch : $branch"
    echo "Source : $src"

    # Skip services that failed the build/health check
    if [[ "$BUILD_CHECK" == "true" ]] && [[ "${CHECK_PASSED[$branch]:-false}" != "true" ]]; then
        echo "  [SKIP] $branch — failed build or health check (see summary above)"
        (( skipped++ )) || true
        continue
    fi

    if [[ "$DRY_RUN" == "true" ]]; then
        file_count=$(find "$src" -type f | wc -l | tr -d ' ')
        echo "  [DRY RUN] Would copy $file_count files and force-push to origin/$branch"
        continue
    fi

    # Remove stale worktree if it exists.
    if [[ -d "$wt" ]]; then
        git -C "$REPO_ROOT" worktree remove --force "$wt" 2>/dev/null || rm -rf "$wt"
    fi

    # Create an orphan branch in a detached worktree.
    git -C "$REPO_ROOT" worktree add --orphan -b "_oreilly_tmp_$$_${branch}" "$wt" 2>/dev/null || {
        # Branch might already exist locally — detach and reset instead.
        git -C "$REPO_ROOT" worktree add "$wt" HEAD 2>/dev/null
        git -C "$wt" checkout --orphan "_oreilly_tmp_$$_${branch}"
        git -C "$wt" rm -rf . --quiet 2>/dev/null || true
    }

    # Copy the deployment directory contents flat into the worktree root.
    rsync -a --delete \
        --exclude='.git' \
        --exclude='__pycache__' \
        --exclude='*.pyc' \
        --exclude='*.pyo' \
        --exclude='.pytest_cache' \
        "$src/" "$wt/"

    # Commit and force-push.
    git -C "$wt" add -A
    if git -C "$wt" diff --cached --quiet; then
        echo "  [SKIP] Nothing to commit (worktree empty or unchanged)."
    else
        git -C "$wt" commit -m "chore: deploy snapshot for $branch" --quiet
        if git -C "$wt" push origin "HEAD:refs/heads/$branch" --force --quiet; then
            echo "  [PUSHED] origin/$branch"
            (( pushed++ )) || true
        else
            echo "  [ERROR] Push failed for $branch"
            (( failed++ )) || true
        fi
    fi

    # Clean up the temporary local branch name.
    git -C "$REPO_ROOT" worktree remove --force "$wt" 2>/dev/null || true
    git -C "$REPO_ROOT" branch -D "_oreilly_tmp_$$_${branch}" 2>/dev/null || true
done

echo ""
echo "==> Done."
echo "    Pushed : $pushed"
echo "    Failed : $failed"
echo "    Skipped: $skipped  (build/health check failures)"
echo "    Total  : ${#BRANCHES[@]}"
if (( failed > 0 )); then
    exit 1
fi
