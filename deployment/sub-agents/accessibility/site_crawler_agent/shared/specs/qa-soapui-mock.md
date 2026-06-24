---
name: generate-soapui-mock-api
description: >-
  Enumerates SoapUI REST mock branches from JMeter CSV test data and aligns outcomes with
  OpenAPI, design.md, and requirements.md before implementation.
  Use when analyzing CSV-driven cases, error envelopes, validation shapes, or seed data for mocks.
  For JMeter port alignment, SoapUI 5.8 XML, OnRequest Groovy, SLA assertions, and RUNNING.txt,
  use qa-validation-spec after this phase.
---

# Generate SoapUI 5.8 REST Mock API — Phases 1–2 (analysis and alignment)

Produce the **analysis inputs** for a **SoapUI Open Source / 5.8.x** mock so behaviors match **JMeter data-driven tests** and **spec documents**. Implementation (project XML, Groovy, JMeter SLA, `RUNNING.txt`) is **[qa-validation-spec](../../global/qa-validation-spec.md)** (Phases 3–7).

**Companion workflow:** JMeter artifacts may come from [generate-api-test-assets](../generate-api-test-assets/SKILL.md). This skill **does not** replace that skill and **does not** modify its `SKILL.md`.

## Quick Start

**Inputs (read all that exist for the target service):**

| Input | Typical path | Use |
|-------|----------------|-----|
| Requirements | `specs/features/{feature-name}/requirements.md` | User stories, acceptance status codes, security expectations |
| Design | `specs/features/{feature-name}/design.md` | Error envelope (`error.code`, `error.message`, `request_id`), Paytronix vs Rewards mapping notes |
| OpenAPI | `specs/openapi/{service}-api.json` | Paths, methods, JSON shapes for 200 responses, `HTTPValidationError` |
| JMeter CSVs | `tests/functional/data/{METHOD}_{api-slug}.csv` | **Authoritative branch list:** paths, bodies, `expected_status`, assertion columns |
| JMX | `tests/functional/{microservice}-AllAPIs.jmx` | **Port alignment** (for handoff): read `HTTPSampler.port` (and domain) from **HTTP Request Defaults**; confirm per-sampler overrides if present |
| Reference JMX (this skill) | [`customer-process-api-AllAPIs.jmx`](./customer-process-api-AllAPIs.jmx) | **Worked example:** FEAT-DSP64 Customer Process API — five CSV-driven sections, conditional Groovy assertions, 2000 ms SLA via `JSR223Assertion` |

**Target outputs (implemented in [qa-validation-spec](../../global/qa-validation-spec.md)):**

```
tests/functional/MockAPI/
├── {service}-mock-soapui-5.8.xml
└── RUNNING.txt
```

## Workflow

### Phase 1: Enumerate mock branches from CSVs

For each CSV under `tests/functional/data/`:

1. Skip rows where `counter` is `<EOF>` or `enabled` is `false`.
2. For each row, record: `path`, HTTP method (from filename: `GET_*` vs `POST_*` vs `PATCH_*`), `Req_body` (if any), `expected_status`, and which JSONPath assertion columns are populated (success fields vs `$.error.*` vs `$.detail[0].*`).

**Customer Process API shape (see [`customer-process-api-AllAPIs.jmx`](./customer-process-api-AllAPIs.jmx)):** the suite drives five files — `GET_health.csv`, `GET_ready.csv`, `POST_customers.csv`, `GET_customer_profile.csv`, `PATCH_customer_profile.csv`. Later sections add **optional** column groups the JMX checks only when non-empty: `data_*` (response body fields), `error_code` / `error_category`, and for POST customers `detail_0_field` / `detail_0_issue` (validation). Mocks must return JSON that satisfies every populated path for each enabled row.

Build a **decision table** (id literals in paths, special path segments, security strings, POST/PATCH body variants) so every **200 / 4xx** case in the CSV has exactly one mock outcome.

### Phase 2: Align with design and OpenAPI

From **design.md**:

- **404 / 402 / business errors:** Return JSON compatible with the documented envelope, e.g. `error.code`, `error.message`, `details`, `request_id` (JMeter often only asserts non-empty `code` and `message` via regex `.+`).
- **422 (Paytronix / validation):** Return `{"detail":[{"field...": "loc","msg","type",...}]}` so assertions on `$.detail[0].msg` and `$.detail[0].type` pass.

From **OpenAPI:**

- **200** bodies must match schema field names (`user_id`, `balance`, `transactions`, `rewards`, `redemption_id`, `points_redeemed`, `points_cost` on catalog items, etc.).
- **Health / ready:** OpenAPI may be lax; mocks may return minimal JSON (e.g. `{"status":"ok"}`) if JMeter asserts only `$` + `.*`.

From **requirements.md:**

- Seed data (e.g. known users, balances, redeem outcomes) should reflect stories (valid user, unknown user, insufficient points, invalid payload) **without contradicting** the CSV expectations.

---

## Next step

Continue with **[qa-validation-spec](../../global/qa-validation-spec.md)** for Phase 3 (JMeter HTTP defaults / mock port), Phase 4–5 (SoapUI project XML and OnRequest Groovy), Phase 6 (2000 ms SLA in mock + JMeter + optional SoapUI test steps), and Phase 7 (`RUNNING.txt`).

## Checklist (Phases 1–2)

Before handing off to qa-validation-spec:

- [ ] Read all relevant CSVs and confirm every **enabled** row maps to exactly one mock outcome (**status** + **assertable JSON** paths)
- [ ] Read **design.md** for `error` shape and **OpenAPI** for success/422 shapes
- [ ] Seed data in **requirements.md** stories does not contradict CSV expectations
- [ ] Did **not** overwrite [generate-api-test-assets/SKILL.md](../generate-api-test-assets/SKILL.md)

## Reference (analysis context)

**JMeter plan (Customer Process API):**

- [`customer-process-api-AllAPIs.jmx`](./customer-process-api-AllAPIs.jmx)

**Example implemented mock (after qa-validation-spec):**

- [`tests/functional/MockAPI/paytronix-mock-soapui-5.8.xml`](../../../tests/functional/MockAPI/paytronix-mock-soapui-5.8.xml)
- [`tests/functional/MockAPI/RUNNING.txt`](../../../tests/functional/MockAPI/RUNNING.txt)
