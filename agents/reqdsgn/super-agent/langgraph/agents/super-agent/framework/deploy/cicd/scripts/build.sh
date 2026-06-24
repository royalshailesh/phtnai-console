#!/bin/bash
# =============================================================================
# PHTN.AI Super-Agent Framework - Build Script
# =============================================================================
# Platform-agnostic build script used by both GitHub Actions and Jenkins.
#
# Usage:
#   ./build.sh [--tag TAG] [--registry REGISTRY] [--namespace NAMESPACE]
#              [--push] [--multi-arch]
#
# Examples:
#   ./build.sh --tag sha-abc1234
#   ./build.sh --tag v1.0.0 --push --multi-arch
#   ./build.sh --registry gcr.io --namespace my-project --push
# =============================================================================

set -e

# Default values
TAG="${TAG:-latest}"
REGISTRY="${REGISTRY:-docker.io}"
NAMESPACE="${NAMESPACE:-phtnai}"
IMAGE_NAME="${IMAGE_NAME:-super-agent}"
DOCKERFILE="${DOCKERFILE:-Dockerfile}"
CONTEXT="${CONTEXT:-.}"
PUSH=false
MULTI_ARCH=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --tag)
            TAG="$2"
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
        --image)
            IMAGE_NAME="$2"
            shift 2
            ;;
        --dockerfile)
            DOCKERFILE="$2"
            shift 2
            ;;
        --context)
            CONTEXT="$2"
            shift 2
            ;;
        --push)
            PUSH=true
            shift
            ;;
        --multi-arch)
            MULTI_ARCH=true
            shift
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --tag TAG           Image tag (default: latest)"
            echo "  --registry REG      Container registry (default: docker.io)"
            echo "  --namespace NS      Registry namespace (default: phtnai)"
            echo "  --image NAME        Image name (default: super-agent)"
            echo "  --dockerfile FILE   Dockerfile path (default: Dockerfile)"
            echo "  --context DIR       Build context (default: .)"
            echo "  --push              Push image after build"
            echo "  --multi-arch        Build for linux/amd64 and linux/arm64"
            echo "  --help              Show this help"
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            exit 1
            ;;
    esac
done

# Full image name
FULL_IMAGE="${REGISTRY}/${NAMESPACE}/${IMAGE_NAME}"

echo -e "${GREEN}=== PHTN.AI Super-Agent Build ===${NC}"
echo "Registry:   ${REGISTRY}"
echo "Namespace:  ${NAMESPACE}"
echo "Image:      ${IMAGE_NAME}"
echo "Tag:        ${TAG}"
echo "Full Image: ${FULL_IMAGE}:${TAG}"
echo "Dockerfile: ${DOCKERFILE}"
echo "Context:    ${CONTEXT}"
echo "Push:       ${PUSH}"
echo "Multi-arch: ${MULTI_ARCH}"
echo ""

# Check if Dockerfile exists
if [ ! -f "${DOCKERFILE}" ]; then
    echo -e "${RED}Error: Dockerfile not found at ${DOCKERFILE}${NC}"
    exit 1
fi

# Build command
if [ "$MULTI_ARCH" = true ]; then
    echo -e "${YELLOW}Building multi-architecture image...${NC}"
    
    # Ensure buildx is available
    if ! docker buildx version &> /dev/null; then
        echo -e "${RED}Error: Docker Buildx is required for multi-arch builds${NC}"
        exit 1
    fi
    
    # Create builder if not exists
    docker buildx create --name phtn-builder --use 2>/dev/null || docker buildx use phtn-builder
    
    # Build and optionally push
    BUILD_CMD="docker buildx build"
    BUILD_CMD+=" --platform linux/amd64,linux/arm64"
    BUILD_CMD+=" --file ${DOCKERFILE}"
    BUILD_CMD+=" --tag ${FULL_IMAGE}:${TAG}"
    BUILD_CMD+=" --build-arg WORKERS=1"
    BUILD_CMD+=" --build-arg MAX_CONNECTIONS=1000"
    
    if [ "$PUSH" = true ]; then
        BUILD_CMD+=" --push"
    else
        BUILD_CMD+=" --load"
        # Note: --load only works with single platform
        echo -e "${YELLOW}Warning: Multi-arch without --push will only load current platform${NC}"
        BUILD_CMD="docker buildx build"
        BUILD_CMD+=" --file ${DOCKERFILE}"
        BUILD_CMD+=" --tag ${FULL_IMAGE}:${TAG}"
        BUILD_CMD+=" --build-arg WORKERS=1"
        BUILD_CMD+=" --build-arg MAX_CONNECTIONS=1000"
        BUILD_CMD+=" --load"
    fi
    
    BUILD_CMD+=" ${CONTEXT}"
    
    echo "Running: ${BUILD_CMD}"
    eval ${BUILD_CMD}
else
    echo -e "${YELLOW}Building single-architecture image...${NC}"
    
    docker build \
        --file "${DOCKERFILE}" \
        --tag "${FULL_IMAGE}:${TAG}" \
        --build-arg WORKERS=1 \
        --build-arg MAX_CONNECTIONS=1000 \
        "${CONTEXT}"
    
    if [ "$PUSH" = true ]; then
        echo -e "${YELLOW}Pushing image...${NC}"
        docker push "${FULL_IMAGE}:${TAG}"
    fi
fi

echo ""
echo -e "${GREEN}=== Build Complete ===${NC}"
echo "Image: ${FULL_IMAGE}:${TAG}"

# Show image size
if docker image inspect "${FULL_IMAGE}:${TAG}" &> /dev/null; then
    SIZE=$(docker image inspect "${FULL_IMAGE}:${TAG}" --format='{{.Size}}' | numfmt --to=iec 2>/dev/null || echo "unknown")
    echo "Size:  ${SIZE}"
fi

echo ""

