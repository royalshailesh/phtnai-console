# Container Engineering Specification

**Version:** 1.1.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Software Engineering
**Last Updated:** 2026-04-01

---

## 1. Purpose

This specification defines container and Docker standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with containerization requirements, Dockerfile best practices, and health check conventions.

**Applies to:** All projects that package and deploy software as container images.

---

## 2. Requirement Levels

Requirements use RFC 2119 terminology:

| Level | Meaning |
|-------|---------|
| **MUST** | Mandatory requirement. Cannot ship without compliance. |
| **SHOULD** | Important requirement. Can be deferred with documented justification. |
| **MAY** | Optional enhancement. Implement if beneficial. |

---

## 3. Container Image Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| CONT-001 | WHEN packaging a deployable service THE SYSTEM SHALL use Docker container images | MUST | Deployment consistency |
| CONT-002 | WHEN referencing container images THE SYSTEM SHALL use specific version tags, not `latest` | MUST | Reproducibility |
| CONT-003 | WHEN building a container image THE SYSTEM SHALL use a multistage Dockerfile that separates build dependencies from the runtime image | MUST | Smaller images, fewer CVEs |
| CONT-004 | WHEN running a containerized service THE SYSTEM SHALL execute the application process as a non-root user | MUST | Least privilege |
| CONT-005 | WHEN building a container image THE SYSTEM SHOULD provide a development stage suitable for local iteration alongside the production runtime stage | SHOULD | Developer experience |
| CONT-008 | WHEN building a container image for an AWS Lambda function that uses the Datadog Lambda Extension THE SYSTEM SHALL include the extension binary in the runtime stage | MUST | Lambda observability |

---

## 4. Health Check Endpoints

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| CONT-006 | WHEN deploying a containerized HTTP service THE SYSTEM SHALL expose liveness and readiness probe endpoints | MUST | Enables orchestration |

All containerized HTTP services must implement:

| Endpoint | Purpose | Response |
|----------|---------|----------|
| `GET /health` | Liveness probe | `200 OK` if process is running |
| `GET /ready` | Readiness probe | `200 OK` if ready to serve traffic |

---

## 5. Process Management

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| CONT-007 | WHEN running a containerized service THE SYSTEM SHALL handle SIGTERM gracefully | MUST | Clean shutdowns |

Containers must respond to `SIGTERM` by:
1. Stopping acceptance of new requests or work.
2. Completing in-flight requests within a reasonable drain period.
3. Exiting with a zero status code.

---

## 6. Dockerfile Standards

Production Dockerfiles MUST use a multistage build. At minimum, provide:
1. A **builder** stage that installs build tools and dependencies.
2. A **runtime** stage that copies only the built artifacts and runs as a non-root user.

Required runtime user setup:
- Create a dedicated application user (e.g., `appuser`) and group.
- Set ownership of the application directory to that user.
- Use `USER appuser` before `CMD` / `ENTRYPOINT`.

### 6.1 Generic Dockerfile Skeleton

```dockerfile
# --------------- builder stage ---------------
FROM <base-image> AS builder
WORKDIR /build
# Copy dependency manifests first for layer caching
COPY <dependency-manifest-files> ./
RUN <install-dependencies>
# Copy source and build
COPY . .
RUN <compile-or-bundle>

# --------------- runtime stage ---------------
FROM <base-image-slim> AS runtime
RUN groupadd -r appuser && useradd -r -g appuser appuser
WORKDIR /app
COPY --from=builder /build/<artifacts> ./
RUN chown -R appuser:appuser /app
USER appuser
EXPOSE <port>
CMD ["<start-command>"]
```

> **Note:** Language-specific Dockerfile patterns are documented in the corresponding language spec (e.g., [PYTHON-SPEC.md](./PYTHON-SPEC.md), [TYPESCRIPT-SPEC.md](./TYPESCRIPT-SPEC.md)).

### 6.2 Lambda Dockerfile Skeleton

Lambda container images use a multistage build like any other container (CONT-003) but replace the generic runtime base with the AWS Lambda base image and add the Datadog Lambda Extension binary (CONT-008).

```dockerfile
# --------------- builder stage ---------------
FROM <language-base-image> AS builder
WORKDIR /build
COPY <dependency-manifest-files> ./
RUN <install-dependencies>
COPY . .
RUN <compile-or-bundle>

# --------------- runtime stage ---------------
FROM public.ecr.aws/lambda/<runtime>:<version> AS runtime

# Datadog Lambda Extension -- acts as OTLP collector for OpenTelemetry traces
COPY --from=public.ecr.aws/datadog/lambda-extension:<version> /opt/extensions/ /opt/extensions/

COPY --from=builder /build/<artifacts> ${LAMBDA_TASK_ROOT}
CMD ["<handler>"]
```

> **Note:** The Datadog Lambda Extension acts as an OTLP collector — it receives traces from the OpenTelemetry SDK in application code and forwards them to Datadog. The extension image tag (`<version>`) MUST use a specific version, not `latest` (per CONT-002). Language-specific OTel SDK dependency and handler patterns are in the corresponding language spec (e.g., [PYTHON-SPEC.md](./PYTHON-SPEC.md) Section 5.4). Terraform environment variable configuration for both the Extension and the OTel SDK is in [TERRAFORM-SPEC.md](./TERRAFORM-SPEC.md) Section 10.4.5.

---

## Appendix A: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.1.0 | 2026-04-01 | Added CONT-008 and Section 6.2 Lambda Dockerfile skeleton with Datadog Lambda Extension as OTLP collector. |
| 1.0.0 | 2026-03-25 | Initial release. Extracted container and Docker standards from DUTCHSPEC.md Sections 5, 5.1, and 5.3 (formerly PLAT-001/002/003/005/008/009/010). |
