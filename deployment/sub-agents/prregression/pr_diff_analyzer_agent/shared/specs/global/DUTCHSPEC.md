# Dutch Bros Engineering Specification

**Version:** 1.3.0
**Status:** Active
**Owner:** Software Engineering
**Last Updated:** 2026-03-25

---

## 1. Purpose

This specification defines the core engineering standards that apply to ALL Dutch Bros software projects, regardless of language or platform. These requirements ensure consistency, security, and quality across our engineering organization.

Domain-specific requirements are defined in supplementary specs:

**Language / Framework:**
- [PYTHON-SPEC.md](./PYTHON-SPEC.md) - Python (3.12+) projects
- [TYPESCRIPT-SPEC.md](./TYPESCRIPT-SPEC.md) - TypeScript/Vue projects
- [FLUTTER-SPEC.md](./FLUTTER-SPEC.md) - Mobile Flutter (Dart) applications

**Infrastructure / Delivery:**
- [TERRAFORM-SPEC.md](./TERRAFORM-SPEC.md) - Terraform Infrastructure as Code (IaC)
- [CICD-SPEC.md](./CICD-SPEC.md) - CI/CD pipelines and CI Catalog components

**Cross-Cutting Domains:**
- [CONTAINER-SPEC.md](./CONTAINER-SPEC.md) - Container and Docker standards
- [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) - Logging, metrics, tracing, and alerting
- [API-SPEC.md](./API-SPEC.md) - REST API design standards

---

## 2. Requirement Levels

Requirements use RFC 2119 terminology:

| Level | Meaning |
|-------|---------|
| **MUST** | Mandatory requirement. Cannot ship without compliance. |
| **SHOULD** | Important requirement. Can be deferred with documented justification. |
| **MAY** | Optional enhancement. Implement if beneficial. |

---

## 3. Security Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| SEC-001 | All external inputs MUST be validated before processing | MUST | Prevents injection attacks |
| SEC-002 | Authentication tokens MUST use secure, industry-standard algorithms (e.g., JWT with RS256) | MUST | Ensures token integrity |
| SEC-003 | Secrets MUST NOT be committed to source control | MUST | Prevents credential exposure |
| SEC-004 | All API endpoints MUST require authentication unless explicitly public | MUST | Enforces access control |
| SEC-005 | Sensitive data MUST be encrypted at rest and in transit | MUST | Protects customer data |
| SEC-006 | Dependencies MUST be scanned for known vulnerabilities in CI/CD | MUST | Supply chain security |
| SEC-007 | Failed authentication attempts SHOULD be rate-limited | SHOULD | Prevents brute force |
| SEC-008 | Security headers SHOULD be configured (CSP, HSTS, X-Frame-Options) | SHOULD | Defense in depth |

### 3.1 Secrets Management

**Application code:**
- Read secrets from environment variables at runtime
- Never log secrets or include them in error messages
- Use `.env.example` files to document required variables without values

**Infrastructure (where applicable):**
- Use secret management services (e.g., AWS Secrets Manager, HashiCorp Vault) to store and distribute secrets
- Rotate secrets regularly (minimum annually, preferably quarterly)

---

## 4. Testing Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TEST-001 | Code coverage MUST be >= 80% for new code | MUST | Ensures testability |
| TEST-002 | All public APIs MUST have integration tests | MUST | Validates contracts |
| TEST-003 | Critical business logic MUST have unit tests | MUST | Prevents regressions |
| TEST-004 | Tests MUST run in the project's CI pipeline | MUST | Catches issues early |
| TEST-005 | E2E tests SHOULD cover critical user journeys | SHOULD | Validates user experience |
| TEST-006 | Performance tests SHOULD be run for latency-sensitive endpoints | SHOULD | Prevents degradation |

### 4.1 Test Organization

```text
tests/
├── unit/           # Fast, isolated tests
├── integration/    # Tests with real dependencies
├── e2e/            # End-to-end user journeys
└── fixtures/       # Shared test data
```

### 4.2 Test Naming

Tests MUST use descriptive, consistent naming that communicates behavior, condition, and expected outcome. Language-specific naming conventions are defined in the corresponding language spec.

---

## 5. Service & Runtime Requirements

These requirements apply to deployable services and applications. For containerization-specific standards, see [CONTAINER-SPEC.md](./CONTAINER-SPEC.md).

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| SVC-001 | WHEN deploying a service THE SYSTEM SHALL provide a mechanism for health verification appropriate to the service's runtime context | MUST | Enables orchestration and monitoring |
| SVC-002 | Configuration SHOULD be externalized via environment variables | SHOULD | 12-factor compliance |
| SVC-003 | Services SHOULD be stateless where possible | SHOULD | Enables scaling |

---

## 6. Data Requirements

WHEN a project uses persistent data stores, the following requirements apply:

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| DATA-001 | Database schemas MUST be version controlled (migrations) | MUST | Reproducibility |
| DATA-002 | PII data MUST be identified and documented | MUST | Compliance |
| DATA-003 | Backups MUST be tested regularly | MUST | Disaster recovery |
| DATA-004 | Data retention policies MUST be defined and enforced | MUST | Compliance |
| DATA-005 | Database queries SHOULD be optimized with appropriate indexes | SHOULD | Performance |

---

## 7. Observability Requirements

Deployable services MUST implement appropriate observability for their runtime context. Specific logging, metrics, tracing, and alerting standards are defined in [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md).

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| OBS-001 | WHEN deploying a service THE SYSTEM SHALL implement observability appropriate to the service's runtime context, per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) | MUST | Operational visibility |

---

## 8. Code Quality Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| CODE-001 | All code MUST pass linting with zero errors | MUST | Consistency |
| CODE-002 | All code MUST pass type checking (where applicable) | MUST | Correctness |
| CODE-003 | Code MUST be reviewed before merging to main | MUST | Quality assurance |
| CODE-004 | Commits SHOULD follow Conventional Commits format | SHOULD | Changelog generation |
| CODE-005 | Documentation SHOULD be co-located with code (in-code comments and in the `docs/` directory) | SHOULD | Discoverability |

### 8.1 Conventional Commits

```text
<type>(<scope>): <description>

[optional body]

[optional footer]
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

---

## 9. CI/CD Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| CI-001 | All branches MUST run CI pipeline (lint, test, security scan) before merge | MUST | Quality gate |
| CI-002 | Main branch MUST always be deployable | MUST | Release readiness |
| CI-003 | Deployments MUST execute through automated pipelines; human approvals MAY gate promotion, but deployment execution itself MUST NOT rely on manual command sequences | MUST | Reproducibility |
| CI-004 | Deployment recovery procedures MUST be documented and tested; use rollback where the change is safely reversible and fix-forward recovery where rollback is unsafe | MUST | Incident recovery |
| CI-005 | WHEN using feature flags THE SYSTEM SHALL use the organization's approved feature flag platform; use for risky changes with rollout stages per [Release Governance](../docs/06-release-governance.md) | SHOULD | Safe deployments |

> **Current standard:** Flagsmith. Do not use DIY feature flag implementations.

### 9.1 Logical CI Functions

1. **Lint** - Code style and static analysis
2. **Test** - Unit and integration tests
3. **Build** - Compile/bundle artifacts
4. **Security** - Dependency and SAST scanning
5. **Deploy** - Environment deployment

These are logical delivery functions, not a required one-to-one mapping to literal CI stage keys. Child specifications such as [CICD-SPEC.md](./CICD-SPEC.md) MAY implement these functions with different pipeline layouts, including a reduced stage list plus DAG execution, as long as the required quality, security, build, and deployment controls remain present.

---

## 10. Documentation Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| DOC-001 | All projects MUST have a README with setup instructions | MUST | Onboarding |
| DOC-002 | WHEN a project exposes APIs, those APIs MUST have OpenAPI documentation defined in the project specs | MUST | Integration |
| DOC-003 | Application-level architecture decisions SHOULD be documented (ADRs) | SHOULD | Context preservation |
| DOC-004 | Application-specific runbooks SHOULD exist for procedures owned by the team; infrastructure and incident response runbooks are owned by SecOps/TechOps/SRE | SHOULD | Incident response |

---

## 11. Spec Compliance

This section covers adherence to the DutchSpec engineering standards defined in this document — not regulatory compliance (FedRAMP, PCI DSS, SOX, HIPAA, etc.).

By adopting this specification, projects agree to:

1. Track compliance in their PROJECT-SPEC.md
2. Document exceptions with justification
3. Review compliance quarterly
4. Update to new spec versions within 90 days of release

---

## Appendix A: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.3.0 | 2026-03-25 | Refactored for universal applicability. Extracted container/Docker standards to [CONTAINER-SPEC.md](./CONTAINER-SPEC.md), observability standards to [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md), and REST API standards to [API-SPEC.md](./API-SPEC.md). Renamed Section 5 to "Service & Runtime Requirements" with universal SVC-prefixed IDs. Added WHEN qualifiers to Data Requirements, DOC-002, and CI-005. Made TEST-004 CI-platform-agnostic. Simplified test naming to a principle (language specs define conventions). Renumbered sections. |
| 1.2.0 | 2026-03-16 | Added Dockerfile best practices (PLAT-008/009/010) with multistage build, non-root user, and dev stage requirements. Rewrote observability requirements (OBS-001/002/003) to name Datadog as the platform with OpenTelemetry as an acceptable instrumentation layer. |
| 1.1.0 | 2026-03-13 | Clarified CI governance boundaries by distinguishing logical CI functions from literal pipeline stages, allowing approval-gated automated deployments, and broadening release response expectations to cover rollback or fix-forward recovery as appropriate. |
| 1.0.0 | 2026-01-21 | Initial release |
