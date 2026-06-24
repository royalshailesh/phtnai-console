# Observability Engineering Specification

**Version:** 1.1.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Software Engineering
**Last Updated:** 2026-04-01

---

## 1. Purpose

This specification defines observability standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with logging, metrics, tracing, and alerting requirements.

**Applies to:** All deployable services and applications that emit telemetry data.

---

## 2. Requirement Levels

Requirements use RFC 2119 terminology:

| Level | Meaning |
|-------|---------|
| **MUST** | Mandatory requirement. Cannot ship without compliance. |
| **SHOULD** | Important requirement. Can be deferred with documented justification. |
| **MAY** | Optional enhancement. Implement if beneficial. |

---

## 3. Current Tooling

The following are the current organizational standards. Requirements in this specification are written generically; these tools satisfy them.

| Category | Current Standard | Notes |
|----------|-----------------|-------|
| **Metrics platform** | [Datadog](https://www.datadoghq.com/) | Organization-wide metrics, dashboards, and monitoring |
| **APM / Tracing** | [Datadog APM](https://docs.datadoghq.com/tracing/) | Distributed tracing backend |
| **Instrumentation** | [OpenTelemetry](https://opentelemetry.io/) | Required instrumentation SDK for new services; exports to Datadog via runtime-specific OTLP collectors |
| **Feature flags** | [Flagsmith](https://www.flagsmith.com/) | See [DUTCHSPEC.md](./DUTCHSPEC.md) CI-005 |

> **Vendor changes:** If the organization migrates to a different platform, update this table and the corresponding tooling notes — the requirement statements themselves remain stable.

### 3.1 Instrumentation Architecture

Observability follows a three-layer model:

- **Instrumentation (application code):** The OpenTelemetry SDK generates traces and metrics within application code. New services MUST use the OTel SDK (OBS-008). Existing services using vendor-specific libraries (e.g., Datadog `ddtrace`) remain compliant but SHOULD migrate to OpenTelemetry.
- **Collection (runtime sidecar or extension):** A runtime-specific OTLP collector receives telemetry from the OTel SDK and forwards it to the backend. For Lambda: the Datadog Lambda Extension. For ECS: the Datadog Agent sidecar. Infrastructure configuration for collectors is in [TERRAFORM-SPEC.md](./TERRAFORM-SPEC.md).
- **Log routing:** Applications emit structured JSON logs to stdout (OBS-001). For Lambda: the Extension forwards logs to the backend. For ECS: dutch-fluentbit (FireLens) routes logs. Configuration is in [TERRAFORM-SPEC.md](./TERRAFORM-SPEC.md) Section 10.4.2.

All three layers forward telemetry to Datadog, the organization's backend for metrics, APM, and log aggregation (see Section 3 Current Tooling).

---

## 4. Logging Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| OBS-001 | WHEN emitting application logs THE SYSTEM SHALL write structured JSON to stdout | MUST | Enables aggregation and debugging |
| OBS-002 | WHEN logging THE SYSTEM SHALL include the required log fields defined in Section 4.1 | MUST | Consistency across services |
| OBS-003 | WHEN logging THE SYSTEM SHALL NOT include sensitive data (secrets, tokens, PII) in log output | MUST | Security |

### 4.1 Required Log Fields

```json
{
  "timestamp": "2026-01-21T12:00:00Z",
  "level": "INFO",
  "message": "Request processed",
  "service": "loyalty-api",
  "trace_id": "abc123",
  "duration_ms": 42
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `timestamp` | ISO 8601 string | MUST | Event time in UTC |
| `level` | string | MUST | Log level (DEBUG, INFO, WARN, ERROR) |
| `message` | string | MUST | Human-readable event description |
| `service` | string | MUST | Service or application name |
| `trace_id` | string | SHOULD | Distributed trace correlation ID |
| `duration_ms` | number | SHOULD | Operation duration in milliseconds |

---

## 5. Metrics Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| OBS-004 | WHEN exposing application metrics THE SYSTEM SHALL publish them to the organization's metrics platform | MUST | Monitoring |
| OBS-005 | WHEN an HTTP service is deployed THE SYSTEM SHALL emit the HTTP metrics defined in Section 5.1 | MUST | Baseline visibility |

> **Current standard:** Datadog. New services MUST use the OpenTelemetry SDK to emit metrics via OTLP to the runtime-specific collector (OBS-008).

### 5.1 Required HTTP Service Metrics

WHEN a service handles HTTP traffic, the following metrics MUST be emitted:

| Metric | Type | Description |
|--------|------|-------------|
| `http_requests_total` | Counter | Total HTTP requests |
| `http_request_duration_seconds` | Histogram | Request latency |
| `http_requests_in_flight` | Gauge | Current active requests |

---

## 6. Tracing Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| OBS-006 | WHEN a service requires APM or distributed tracing THE SYSTEM SHALL use the organization's tracing platform as the tracing backend | MUST | Standardized vendor |
| OBS-008 | WHEN a new service requires code-level instrumentation THE SYSTEM SHALL use the OpenTelemetry SDK as the instrumentation library | MUST | Vendor-portable instrumentation |

> **Current standard:** Datadog APM. New services MUST use the OpenTelemetry SDK to generate traces via OTLP (OBS-008). Existing services using vendor-specific tracing libraries (e.g., Datadog `ddtrace`) remain compliant but SHOULD plan migration to OpenTelemetry SDK.

---

## 7. Alerting Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| OBS-007 | WHEN a service is deployed to production THE SYSTEM SHOULD define alerts for critical metrics | SHOULD | Incident response |

Recommended alert categories:
- **Availability:** Error rate exceeds threshold
- **Latency:** P95/P99 response time exceeds SLO
- **Saturation:** Resource utilization (CPU, memory, connections) approaching limits

---

## Appendix A: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.1.0 | 2026-04-01 | Added OBS-008 (OpenTelemetry SDK required for new services). Added Section 3.1 Instrumentation Architecture describing the three-layer model (OTel SDK → OTLP collector → Datadog). Updated tooling table and notes to reflect OTel as the required instrumentation standard. |
| 1.0.0 | 2026-03-25 | Initial release. Extracted observability standards from DUTCHSPEC.md Sections 5.2 and 8 (formerly PLAT-004, OBS-001/002/003/004, and Section 8.1 Required Metrics). Rewrote requirements to be vendor-generic with current tooling documented separately. |
