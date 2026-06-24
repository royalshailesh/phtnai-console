# =============================================================================
# PHTN.AI Super-Agent Framework - Production Dockerfile
# =============================================================================
# Multi-stage build for minimal, secure, HIGH-PERFORMANCE container image
# Optimized for 10,000+ concurrent requests
# 
# Build: docker build -t phtnai/super-agent:1.0.0 .
# Run:   docker run -p 5001:5001 phtnai/super-agent:1.0.0
# 
# Performance Build (recommended for production):
#   docker build -t phtnai/super-agent:1.0.0 \
#     --build-arg WORKERS=4 \
#     --build-arg MAX_CONNECTIONS=1000 .
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Builder - Install dependencies
# -----------------------------------------------------------------------------
FROM python:3.11-slim as builder

# Set build-time variables
ARG PIP_NO_CACHE_DIR=1
ARG PIP_DISABLE_PIP_VERSION_CHECK=1

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy requirements first (for layer caching)
COPY requirements.txt .

# Install Python dependencies with performance extras
# uvloop: High-performance event loop (10-30% faster than default asyncio)
# httptools: Fast HTTP parsing
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir uvloop httptools

# -----------------------------------------------------------------------------
# Stage 2: Runtime - Minimal production image
# -----------------------------------------------------------------------------
# NOTE: python:3.11-slim is PERFECT for our super-agent because:
# 1. Based on Debian - stable, well-tested, good async performance
# 2. ~150MB vs ~900MB full image - faster pulls, lower attack surface
# 3. Includes all we need: glibc, OpenSSL, core libs
# 4. uvloop works perfectly on slim (no compilation issues)
# 5. No Python bytecode bloat - lean and mean
#
# Alpine (python:3.11-alpine) is NOT recommended because:
# - Uses musl libc instead of glibc - subtle async bugs possible
# - Some ML/data libs (numpy, pandas) compile slower or have issues
# - Marginal size benefit (~30MB smaller) not worth the risk
# -----------------------------------------------------------------------------
FROM python:3.11-slim as runtime

# Labels for container metadata
LABEL maintainer="PHTN.AI Platform Team <platform@phtn.ai>"
LABEL org.opencontainers.image.title="PHTN.AI Super-Agent Framework"
LABEL org.opencontainers.image.description="Enterprise multi-agent orchestration platform - High Performance"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.vendor="PHTN.AI"
LABEL org.opencontainers.image.source="https://github.com/phtn-ai/phtnai-framework"

# Build-time arguments for performance tuning
ARG WORKERS=1
ARG MAX_CONNECTIONS=1000

# Security: Run as non-root user
RUN groupadd -r phtn && useradd -r -g phtn phtn

# =============================================================================
# HIGH-PERFORMANCE ENVIRONMENT CONFIGURATION
# =============================================================================
# These settings are tuned for handling 10,000+ concurrent requests
# =============================================================================
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PYTHONHASHSEED=random \
    # Use uvloop for async performance (10-30% faster than default)
    UVLOOP_ENABLED=1 \
    # Virtual env path
    PATH="/opt/venv/bin:$PATH" \
    # Application settings
    APP_HOME=/app \
    PORT=8080 \
    ENVIRONMENT=develop \
    LOG_LEVEL=info \
    # ==========================================================================
    # UVICORN PERFORMANCE SETTINGS
    # ==========================================================================
    # Workers: Number of worker processes
    # - For CPU-bound: workers = CPU cores
    # - For IO-bound (our case): workers = 1-4 (async handles concurrency)
    # - Each worker can handle 1000s of concurrent connections
    UVICORN_WORKERS=${WORKERS} \
    # Maximum concurrent connections per worker
    # - Default 1000 is good for most cases
    # - Can increase to 10000 if memory allows
    UVICORN_LIMIT_CONCURRENCY=${MAX_CONNECTIONS} \
    # Backlog: Queue size for pending connections
    # - Higher = more resilient to bursts, but uses more memory
    UVICORN_BACKLOG=2048 \
    # Timeout for keep-alive connections (seconds)
    UVICORN_TIMEOUT_KEEP_ALIVE=5 \
    # ==========================================================================
    # HTTPX/CONNECTION POOL SETTINGS
    # ==========================================================================
    # Maximum connections per sub-agent
    HTTPX_MAX_CONNECTIONS=100 \
    # Keep-alive timeout for connection pools
    HTTPX_KEEPALIVE_EXPIRY=30 \
    # ==========================================================================
    # CONCURRENCY LIMITS
    # ==========================================================================
    # Maximum concurrent orchestrations
    MAX_CONCURRENT_ORCHESTRATIONS=100 \
    # Maximum concurrent sub-agent calls (across all orchestrations)
    MAX_CONCURRENT_AGENT_CALLS=500

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    # For health checks
    curl \
    # For timezone support
    tzdata \
    # For better DNS resolution under high load
    libnss-resolve \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

# Set working directory
WORKDIR ${APP_HOME}

# Create necessary directories
RUN mkdir -p ${APP_HOME}/.phtnai \
             ${APP_HOME}/logs \
             ${APP_HOME}/data \
    && chown -R phtn:phtn ${APP_HOME}

# Copy application code
# Order matters for layer caching - less frequently changed files first

# Copy core modules
COPY --chown=phtn:phtn core/ ${APP_HOME}/core/
COPY --chown=phtn:phtn clients/ ${APP_HOME}/clients/
COPY --chown=phtn:phtn observability/ ${APP_HOME}/observability/

# Copy configuration
COPY --chown=phtn:phtn config.py ${APP_HOME}/
COPY --chown=phtn:phtn config/ ${APP_HOME}/config/

# Copy PHTN-SCHEMA.json (customer configuration)
# This is the key file that defines the orchestration
COPY --chown=phtn:phtn .phtnai/PHTN-SCHEMA.json ${APP_HOME}/.phtnai/

# Copy Jinja2 system-prompt templates (if present)
COPY --chown=phtn:phtn templates/ ${APP_HOME}/templates/

# Copy main application files
COPY --chown=phtn:phtn app.py ${APP_HOME}/
COPY --chown=phtn:phtn graph.py ${APP_HOME}/
COPY --chown=phtn:phtn graph_dynamic.py ${APP_HOME}/

# Copy dashboard build (static files only)
COPY --chown=phtn:phtn dashboard/build/ ${APP_HOME}/dashboard/build/

# Copy any additional modules
COPY --chown=phtn:phtn *.py ${APP_HOME}/

# Switch to non-root user
USER phtn

# Expose port
EXPOSE ${PORT}

# =============================================================================
# HEALTH CHECK
# =============================================================================
# More aggressive health check for high-availability deployments
# - Interval: 15s (faster detection of unhealthy pods)
# - Timeout: 5s (quick fail if unresponsive)
# - Start period: 30s (allow for warm-up under load)
# - Retries: 3 (avoid flapping)
# =============================================================================
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health/ready || exit 1

# =============================================================================
# STARTUP COMMAND
# =============================================================================
# Production command with performance optimizations:
# --workers: Use multiple workers for better CPU utilization
# --loop uvloop: High-performance event loop (10-30% faster)
# --http httptools: Fast HTTP parsing
# --limit-concurrency: Bound max concurrent connections
# --backlog: Queue size for pending connections
# --timeout-keep-alive: Reduce memory for idle connections
# =============================================================================
CMD ["sh", "-c", "\
    UVICORN_LOG_LEVEL=$(echo ${LOG_LEVEL:-info} | tr '[:upper:]' '[:lower:]') && \
    python -m uvicorn app:app \
    --host 0.0.0.0 \
    --port ${PORT} \
    --workers ${UVICORN_WORKERS:-1} \
    --loop uvloop \
    --http httptools \
    --limit-concurrency ${UVICORN_LIMIT_CONCURRENCY:-1000} \
    --backlog ${UVICORN_BACKLOG:-2048} \
    --timeout-keep-alive ${UVICORN_TIMEOUT_KEEP_ALIVE:-5} \
    --access-log \
    --log-level ${UVICORN_LOG_LEVEL}\
"]

