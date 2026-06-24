#!/bin/bash
# =============================================================================
# PHTN.AI Super-Agent Framework - Helm Publish Script
# =============================================================================
# Platform-agnostic Helm chart publish script for CI/CD pipelines.
#
# Usage:
#   ./helm-publish.sh [--chart-path PATH] [--registry REGISTRY] 
#                     [--namespace NAMESPACE] [--version VERSION]
#
# Examples:
#   ./helm-publish.sh --chart-path helm-charts/super-agent
#   ./helm-publish.sh --registry oci://docker.io --namespace phtnai
# =============================================================================

set -e

# Default values
CHART_PATH="${CHART_PATH:-helm-charts/super-agent}"
REGISTRY="${HELM_REGISTRY:-oci://docker.io}"
NAMESPACE="${HELM_NAMESPACE:-phtnai}"
APP_VERSION="${APP_VERSION:-}"
PACKAGE_ONLY=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --chart-path)
            CHART_PATH="$2"
            shift 2
            ;;
        --registry)
            REGISTRY="$2"
            shift 2
            ;;
        --namespace)
            NAMESPACE="$2"
            shift 2
            ;;
        --app-version)
            APP_VERSION="$2"
            shift 2
            ;;
        --package-only)
            PACKAGE_ONLY=true
            shift
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --chart-path PATH    Path to Helm chart (default: helm-charts/super-agent)"
            echo "  --registry REG       OCI registry URL (default: oci://docker.io)"
            echo "  --namespace NS       Registry namespace (default: phtnai)"
            echo "  --app-version VER    Application version for chart"
            echo "  --package-only       Only package, don't push"
            echo "  --help               Show this help"
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            exit 1
            ;;
    esac
done

echo -e "${GREEN}=== PHTN.AI Helm Chart Publisher ===${NC}"
echo "Chart Path: ${CHART_PATH}"
echo "Registry:   ${REGISTRY}"
echo "Namespace:  ${NAMESPACE}"
echo ""

# Check if chart exists
if [ ! -d "${CHART_PATH}" ]; then
    echo -e "${RED}Error: Chart not found at ${CHART_PATH}${NC}"
    exit 1
fi

# Check if Chart.yaml exists
if [ ! -f "${CHART_PATH}/Chart.yaml" ]; then
    echo -e "${RED}Error: Chart.yaml not found in ${CHART_PATH}${NC}"
    exit 1
fi

# Get chart version
CHART_VERSION=$(grep '^version:' "${CHART_PATH}/Chart.yaml" | awk '{print $2}')
CHART_NAME=$(grep '^name:' "${CHART_PATH}/Chart.yaml" | awk '{print $2}')

echo "Chart Name:    ${CHART_NAME}"
echo "Chart Version: ${CHART_VERSION}"
echo ""

# Lint chart
echo -e "${YELLOW}=== Linting Chart ===${NC}"
helm lint "${CHART_PATH}"

# Lint with environment values
for env in dev qa staging prod; do
    values_file="${CHART_PATH}/values/values-${env}.yaml"
    if [ -f "$values_file" ]; then
        echo "Linting with ${env} values..."
        helm lint "${CHART_PATH}" -f "$values_file"
    fi
done

echo ""

# Template dry-run
echo -e "${YELLOW}=== Template Validation ===${NC}"
helm template test-release "${CHART_PATH}" --debug > /dev/null
echo -e "${GREEN}Template validation passed${NC}"
echo ""

# Package chart
echo -e "${YELLOW}=== Packaging Chart ===${NC}"
mkdir -p dist/charts

PACKAGE_CMD="helm package ${CHART_PATH} --destination dist/charts"
if [ -n "$APP_VERSION" ]; then
    PACKAGE_CMD+=" --app-version ${APP_VERSION}"
fi

eval ${PACKAGE_CMD}

CHART_FILE=$(ls dist/charts/${CHART_NAME}-*.tgz 2>/dev/null | head -1)
if [ -z "$CHART_FILE" ]; then
    echo -e "${RED}Error: Chart package not found${NC}"
    exit 1
fi

echo "Packaged: ${CHART_FILE}"
echo ""

# Push chart
if [ "$PACKAGE_ONLY" = true ]; then
    echo -e "${YELLOW}Package-only mode, skipping push${NC}"
else
    echo -e "${YELLOW}=== Pushing Chart ===${NC}"
    
    # Push to OCI registry
    helm push "${CHART_FILE}" "${REGISTRY}/${NAMESPACE}"
    
    echo -e "${GREEN}Chart pushed successfully${NC}"
fi

echo ""
echo -e "${GREEN}=== Complete ===${NC}"
echo "Chart: ${CHART_NAME}"
echo "Version: ${CHART_VERSION}"
echo "Package: ${CHART_FILE}"
if [ "$PACKAGE_ONLY" = false ]; then
    echo "Registry: ${REGISTRY}/${NAMESPACE}"
fi

