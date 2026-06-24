# API Engineering Specification
**Version:** 1.1.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Software Engineering
**Last Updated:** 2026-03-31

---

## 1. Purpose

This specification defines API design standards for all Dutch Bros projects that expose REST APIs.
It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with REST conventions,
error response formats, HTTP status code usage, and request tracing requirements.

**Applies to:** All projects that expose REST APIs.

Platform or domain-specific extensions (e.g. DSP) MUST reference this document as their base
and MUST NOT redefine or contradict requirements defined here.

---

## 2. Requirement Levels

Requirements use RFC 2119 terminology:

| Level | Meaning |
|-------|---------|
| **MUST** | Mandatory requirement. Cannot ship without compliance. |
| **SHOULD** | Important requirement. Can be deferred with documented justification. |
| **MAY** | Optional enhancement. Implement if beneficial. |

---

## 3. API Design Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| API-001 | REST APIs MUST follow OpenAPI 3.0+ specification | MUST | Documentation and contract clarity |
| API-002 | API versions MUST be included in URL path (e.g., `/v1/`) | MUST | Backwards compatibility |
| API-003 | Error responses MUST use the consistent format defined in Section 3.1 | MUST | Client predictability |
| API-004 | Successful responses MUST use appropriate HTTP status codes per Section 3.3 | MUST | REST compliance |
| API-005 | APIs SHOULD implement pagination for list endpoints | SHOULD | Performance |
| API-006 | APIs MUST propagate request correlation IDs per Section 3.4 | MUST | Traceability and incident response |

---

### 3.1 Error Response Format

Every REST API MUST return errors using this envelope. The `success` field distinguishes
error responses from success responses at the top level, enabling consistent client-side
branching without inspecting HTTP status alone.

```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "category": "NOT_FOUND",
    "request_id": "req_abc123",
    "details": []
  }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `success` | MUST | Always `false` on error. |
| `error.code` | MUST | Machine-readable string per Section 3.1.1. Never changes between releases without a major version bump. |
| `error.message` | MUST | Human-readable description. Safe for logs. MUST NOT expose stack traces, internal service names, or raw vendor error messages. |
| `error.category` | MUST | Broad error class per Section 3.1.2. Drives client branching logic. |
| `error.request_id` | MUST | Correlation ID per Section 3.4. MUST NOT be independently generated. |
| `error.details` | MUST | Array. MUST be `[]` when no additional context applies. MUST contain field-level objects for `VALIDATION` errors per Section 3.1.3. |

---

### 3.1.1 Error Code Naming Convention

Error codes MUST follow the pattern: **`{DOMAIN}_{NOUN}_{CONDITION}`**

| Segment | Description |
|---------|-------------|
| `DOMAIN` | Uppercase prefix identifying the owning domain or service area |
| `NOUN` | The resource or subject involved (e.g. `PROFILE`, `ID`, `TOKEN`) |
| `CONDITION` | The failure condition (e.g. `NOT_FOUND`, `INVALID`, `UNAVAILABLE`) |

**Rules:**
- Codes MUST be uppercase with underscores. No hyphens, spaces, or mixed case.
- Codes MUST be stable — once published, a code cannot be renamed without a major version bump.
- Domain teams are responsible for registering and maintaining their own code namespaces.
- No two domains may share a prefix.

---

### 3.1.2 Error Categories

Every error response MUST include a `category` field drawn from this table.
No categories outside this table are permitted without a spec update.

| Category | HTTP | When to Use |
|----------|------|-------------|
| `VALIDATION` | 400 | Malformed input, missing required fields, bad types, constraint violations |
| `UNAUTHORIZED` | 401 | No valid auth token or token has expired |
| `FORBIDDEN` | 403 | Authenticated but not permitted for this operation or resource |
| `NOT_FOUND` | 404 | Requested resource does not exist |
| `CONFLICT` | 409 | State conflict — e.g. duplicate operation on an already-modified resource |
| `UNPROCESSABLE_ENTITY` | 422 | Input is syntactically valid but fails semantic or business-rule validation (e.g. a well-formed date that is in the past, a valid ID that references a locked record) |
| `INTERNAL_ERROR` | 500 | Unhandled or unexpected server-side failure |
| `DEPENDENCY_ERROR` | 502 | Downstream service returned an unexpected or malformed error |
| `DEPENDENCY_UNAVAILABLE` | 503 | Downstream service unreachable, timed out, or circuit-open |

**Rules:**
- `INTERNAL_ERROR` MUST be the mandatory catch-all fallback for any unhandled exception.
- `DEPENDENCY_ERROR` and `DEPENDENCY_UNAVAILABLE` MUST be used when the root cause is a downstream service — not `INTERNAL_ERROR`.
- `CONFLICT` MUST be used for idempotency scenarios rather than returning a misleading success.
- Raw stack traces, vendor payloads, or internal identifiers MUST NOT be surfaced in any error response.

---

### 3.1.3 Validation Error Details

For `VALIDATION` (400) errors, the `details` array MUST contain one object per invalid field:

```json
{
  "success": false,
  "error": {
    "code": "PROFILE_ID_INVALID",
    "message": "Request validation failed.",
    "category": "VALIDATION",
    "request_id": "req_abc123",
    "details": [
      {
        "field": "customer_id",
        "issue": "Must be a non-empty UUID v4 string."
      }
    ]
  }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `field` | MUST | Dot-notation path to the invalid field (e.g. `customer_id`, `address.zip`) |
| `issue` | MUST | Human-readable description of the specific constraint violation |

For all non-VALIDATION errors, `details` MUST be an empty array `[]`.

---

### 3.2 Success Response Format

Success responses MUST follow this envelope for consistency with the error format
and to support uniform client-side handling:

```json
{
  "success": true,
  "request_id": "req_abc123",
  "data": {}
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `success` | MUST | Always `true` on success |
| `request_id` | SHOULD | Top-level string. The correlation ID for the request, sourced from the distributed trace context per Section 3.4. MUST NOT be independently generated. Omitted only on `204 No Content` responses. |
| `data` | MUST | The response payload. Shape is defined per-operation in the published OpenAPI contract. |

For `204 No Content` responses, no body is returned and `request_id` is omitted.

---

### 3.3 HTTP Status Codes

| Code | Usage |
|------|-------|
| 200 | Success with body |
| 201 | Resource created |
| 204 | Success, no body |
| 400 | Client error — validation failure |
| 401 | Not authenticated |
| 403 | Authenticated but not authorized |
| 404 | Resource not found |
| 409 | Conflict — current state prevents the operation |
| 422 | Unprocessable entity |
| 500 | Unhandled server-side error |
| 502 | Downstream dependency returned an unexpected error |
| 503 | Downstream dependency unreachable or timed out |

---

### 3.4 Request Correlation and Tracing

All APIs MUST propagate request correlation IDs to support distributed tracing and incident response.

- Every API response MUST include a top-level `request_id` in the error envelope (Section 3.1) and SHOULD include a top-level `request_id` in success responses (Section 3.2).
- `request_id` MUST be sourced from the distributed trace context for the request — it MUST NOT be independently generated per service.
- Services MUST accept and forward `traceparent` / `tracestate` headers per the W3C Trace Context specification.
- Log entries MUST include the correlation ID so that a `request_id` from a caller maps directly to service logs.

> Platform-specific tracing implementation (e.g. OpenTelemetry configuration, exporter setup) is defined in the platform engineering spec for each product area.

---

## Appendix A: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.1.0 | 2026-03-31 | Added Section 3.1.1 (Error Code Naming Convention), 3.1.2 (Error Categories — added CONFLICT, DEPENDENCY_ERROR, DEPENDENCY_UNAVAILABLE), 3.1.3 (Validation Error Details), 3.2 (Success Response Format), 3.4 (Request Correlation and Tracing). Updated error envelope to include `success` and `category` fields. Added HTTP 409, 502, 503 to status code table. Elevated API-006 from SHOULD to MUST. |
| 1.0.0 | 2026-03-25 | Initial release. Extracted API design standards from DUTCHSPEC.md Section 6 (API-001 through API-006, error format, and status codes). |
