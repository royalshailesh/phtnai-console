---
name: qa-validation-spec
description: >-
  Normative guide for JMeter JMX, CSV test data, and SoapUI 5.8.x REST mocks (OnRequest Groovy,
  port alignment, RUNNING.txt, 2000 ms SLA). No Gherkin. JMX aligns to customer-process-api-AllAPIs.jmx.
  Canonical enterprise copy with extended JMeter assertion scripts: global/qa-validation-spec.md.
---

# QA validation — JMeter, CSV, and SoapUI (no Gherkin)

This document defines **CSV test data**, **JMeter JMX**, and **SoapUI 5.8 REST mock** conventions for microservice API validation.

**Authoritative JMX reference:** [`tests/functional/customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx) (Customer Process API — FEAT-DSP64). New plans SHOULD match its elements, assertion order, and CSV wiring unless a feature NFR requires a deliberate difference (document in `TestPlan.comments`).

**SoapUI** guidance below is aligned to **[global/qa-validation-spec.md](../global/qa-validation-spec.md)** (same rules; global also duplicates CSV tables and full conditional Groovy snippets for JMeter).

For **Gherkin feature files** and full workflow including feature generation, see **[generate-api-test-assets/Test.md](./generate-api-test-assets/Test.md)**.

Continue mock work from **[generate-soapui-mock-api/SKILL.md](./generate-soapui-mock-api/SKILL.md) Phases 1–2** (CSV enumeration and design/OpenAPI alignment) before building the SoapUI project.

## Quick Start

**Inputs required:**

- `requirements.md` — User stories, acceptance criteria, NFRs
- `design.md` — API endpoints, error formats, integrations
- OpenAPI spec (`*-api.json`) — Paths, methods, schemas

**Outputs covered here:**

- `.jmx` — JMeter automation script
- Per-API `.csv` files — Test data
- `tests/functional/MockAPI/{service}-mock-soapui-5.8.xml` and **`RUNNING.txt`** — SoapUI REST mock (when pairing JMeter with a local stub)

**IMPORTANT:** When generating net-new artifacts from specs only, follow project policy (often: do not copy existing JMX/CSV verbatim). This spec defines **structure and rules**, not a particular service’s rows.

## Workflow

### Phase 1: Gather inputs

Read the specification files:

```
specs/features/{feature-name}/requirements.md
specs/features/{feature-name}/design.md
specs/openapi/{service}-api.json
```

### Phase 2: Extract API inventory

Parse OpenAPI spec `paths` and extract for each endpoint:


| Field           | Source                                          | Example                                              |
| --------------- | ----------------------------------------------- | ---------------------------------------------------- |
| Path            | `paths` key                                     | `/v1/users/{user_id}/rewards/balance`                |
| Method          | HTTP method                                     | `GET`, `POST`                                        |
| Operation ID    | `operationId`                                   | `get_balance_v1_users__user_id__rewards_balance_get` |
| Response schema | `responses.200.content.application/json.schema` | `BalanceResponse`                                    |
| Request schema  | `requestBody.content.application/json.schema`   | (for POST/PUT)                                       |
| Parameters      | `parameters`                                    | path params, query params                            |


**Derive api-slug from path:**

- `/health` → `health`
- `/v1/users/{user_id}/rewards/balance` → `balance`
- `/v1/users/{user_id}/rewards/redeem` → `redeem`
- `/v1/rewards` → `list_rewards`

### Phase 3: Map requirements to test cases

From `requirements.md` extract:

- Feature ID (e.g., `FEAT-USER-REWARDS-001`)
- User stories and acceptance criteria
- NFRs and business rules

From `design.md` extract:

- API table (endpoint, method, request, response)
- Error response format
- Validation error format

**Test case categories per API (drive CSV rows):**

- **Positive:** Valid request → 200/201
- **Negative:** Invalid input → 400, 404, 422
- **Edge:** Empty list, zero balance, max values
- **Integration:** Upstream unavailable → 502, 503
- **Security:** Path traversal, injection, oversized input

Each category becomes one or more **CSV rows** with a distinct `case_id`.

### Phase 4: Generate CSV test data

**Location:** `tests/functional/data/{METHOD}_{api-slug}.csv`

**Standard columns (all CSVs):**


| Column                  | Purpose                             | Example                              |
| ----------------------- | ----------------------------------- | ------------------------------------ |
| `counter`               | Row ID; `<EOF>` in last row         | `1`, `<EOF>`                         |
| `case_id`               | Unique test case ID                 | `BAL_200_01`                         |
| `enabled`               | Run this row                        | `true`                               |
| `path`                  | Full request path                   | `/v1/users/user-123/rewards/balance` |
| `Req_query_param_key`   | Query param name                    |                                      |
| `Req_query_param_value` | Query param value                   |                                      |
| `Req_body`              | Request body (JSON, escaped)        | `{"reward_id":"RWD-001"}`            |
| `Req_user_id`           | Path variable                       | `user-123`                           |
| `expected_status`       | Expected HTTP status                | `200`                                |
| `success_jsonPath`      | JSONPath for top-level success flag | `$.success`                          |
| `success_value`         | Expected value for success flag     | `true`                               |


Rename `Req_user_id` to match OpenAPI path variables (e.g., `Req_customer_id`) consistently in the header and in **CSVDataSet** `variableNames`.

**Response assertion columns (from schema):**

- `{field}_jsonPath`: JSONPath expression (e.g., `$.data.customer_id`)
- `{field}_value`: Expected value or regex pattern (e.g., `.+`, `^-?\d+$`)

**Error assertion columns (for 4xx/5xx):**

- `error_code_jsonPath`, `error_code_value`
- `error_message_jsonPath`, `error_message_value`
- `error_category_jsonPath`, `error_category_value`

**Validation error columns (for 422/400 with detail array):**

- `detail_jsonPath`, `detail_value`
- `detail_0_loc_jsonPath`, `detail_0_loc_value`
- `detail_0_msg_jsonPath`, `detail_0_msg_value`
- `detail_0_type_jsonPath`, `detail_0_type_value`

**Health-only extra columns** (when the JMX adds a second JSONPath assertion for status): `status_jsonPath`, `status_value`.

**Example CSV (health):**

```csv
counter,case_id,enabled,path,expected_status,success_jsonPath,success_value,status_jsonPath,status_value
1,HEALTH_200_01,true,/health,200,$.success,true,$.status,ok
<EOF>,,,,,,,,
```

**Example CSV (business API — GET customer profile):**

```csv
counter,case_id,enabled,path,Req_customer_id,expected_status,success_jsonPath,success_value,data_customer_id_jsonPath,data_customer_id_value,data_first_name_jsonPath,data_first_name_value,error_code_jsonPath,error_code_value
1,CUST_200_01,true,/v1/customers/cust-123,cust-123,200,$.success,true,$.data.customer_id,.+,$.data.first_name,.+,,
2,CUST_404_01,true,/v1/customers/invalid,invalid,404,$.success,false,,,,,$.error.code,CUSTOMER_NOT_FOUND
<EOF>,,,,,,,,,,,,,
```

**CRITICAL:** Every CSV must end with an `<EOF>` row (typically `counter` = `<EOF>`).

### Phase 5: Generate JMX file

**Location:** `tests/functional/{microservice-name}-AllAPIs.jmx`

**Canonical example:** [`customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx) — copy its **GUI class names**, **nesting**, **CSVDataSet** flags, **assertion order**, and **SimpleDataWriter** `saveConfig` when creating or reviewing a plan.

#### Test plan and thread group

- Root: `jmeterTestPlan` **version="1.2"** **properties="5.0"** **jmeter="5.6.3"**.
- `TestPlan` with `guiclass="TestPlanGui"` `testclass="TestPlan"`, `TestPlan.comments` (FEAT id + note to set host/port for target env), empty `TestPlan.user_defined_variables` (`Arguments`), `functional_mode` **false**, `serialize_threadgroups` **false**.
- `ThreadGroup` with `guiclass="ThreadGroupGui"` `testclass="ThreadGroup"`, **1** thread, ramp **1**, `same_user_on_next_iteration` **true**, `on_sample_error` **continue**, `LoopController` via `elementProp` with `guiclass="LoopControlPanel"` **loops=1**, **continue_forever=false**.

#### HTTP defaults and headers

- `ConfigTestElement` **HTTP Request Defaults** with `guiclass="HttpDefaultsGui"` `testclass="ConfigTestElement"`.
- Reference plan uses **`localhost` / `8080` / `http`** to pair with [`global/qa-validation-spec.md`](../global/qa-validation-spec.md) SoapUI mocks; deployed environments MAY use **https** / **443** — set defaults and/or **per-sampler** `HTTPSampler.domain|port|protocol` consistently.
- `HeaderManager`: **Content-Type** and **Accept** **application/json**.

#### Per-API block (repeat for Health → Ready → each business API)

Each API sits under a `GenericController` (e.g. `Health_API`, `Ready_API`, `POST_CreateCustomer_API`, `GET_CustomerProfile_API`, `PATCH_CustomerProfile_API`). Inside each controller `hashTree`:

| Step | Element | Notes |
|------|---------|--------|
| 1 | `JSR223Sampler` **`_Reset counter`** | `groovy`, `vars.put("counter", "");`, `cacheKey` **false** |
| 2 | `DebugSampler` **`After _Reset counter`** | variables on, properties/system off |
| 3 | `WhileController` **`While counter != EOF`** | `${__jexl3("${counter}" != "<EOF>",)}` — in XML use `&quot;` and `&lt;EOF&gt;` |
| 4 | `CSVDataSet` | `filename` **data/{METHOD}_{api-slug}.csv**, **`fileEncoding` UTF-8**, **`quotedData` true**, `ignoreFirstLine` true, delimiter `,`, **`variableNames`** = full header (no spaces after commas), `recycle` false, `stopThread` false, **`shareMode.all`** |
| 5 | DebugSampler **`${counter} - In While Before IF`** | |
| 6 | `IfController` **`If counter != EOF`** | same JEXL as While; **`evaluateAll` false**, **`useExpression` false** |
| 7 | Under If: DebugSampler **`${counter} - In IF`** → **`HTTPSamplerProxy`** | Path **`${path}`**; duplicate **domain/port/protocol** on sampler if the plan overrides defaults; GET **`postBodyRaw` false**; POST/PATCH **`postBodyRaw` true** with raw body **`${Req_body}`** |
| 8 | After If branch (sibling under While): DebugSampler **`${counter} - After IF`**, **`Log Counter`** post-processor, **`ConstantTimer`** delay **300** ms |
| 9 | After While: DebugSampler **`${counter} - After While`** | |
| 10 | **`ResultCollector`** **Simple Data Writer** | See below |

The reference plan does **not** use a nested **If enabled** or **If prev == 200** controller; add those only when a product JMeter plan explicitly requires row gating or chained calls (document the deviation).

#### Assertions under each `HTTPSamplerProxy` (order matters)

**A — Health only (`Health_API`):**

1. **`ResponseAssertion`** **Status Code Assertion** — `Assertion.response_code`, test type **8** (equals), compare to **`${expected_status}`** (use `collectionProp` / `Asserion.test_strings` per reference JMX).
2. **`JSONPathAssertion`** **success Assertion** — `JSON_PATH` **`${success_jsonPath}`**, `EXPECTED_VALUE` **`${__groovy("${success_value}".toLowerCase())}`**, `JSONVALIDATION` true, **`ISREGEX` false**.
3. **`JSONPathAssertion`** **status Assertion** — `JSON_PATH` **`${status_jsonPath}`**, `EXPECTED_VALUE` **`${status_value}`** (no Groovy `toLowerCase` wrapper on expected).
4. **`JSR223Assertion`** **Response Time <= 2000ms** — `groovy`, **`cacheKey` true**, threshold **2000**, message **`Response time exceeded 2000ms: …ms (NFR-001)`**.

**Health has no** “Conditional field assertions” **JSR223Assertion**.

**B — Ready and all business APIs in the reference plan:**

1. **Status Code Assertion** (same as above).
2. **success Assertion** (same as health success assertion).
3. **`JSR223Assertion`** **Conditional field assertions** — `groovy`, **`cacheKey` false**. Use Jayway **`JsonPath.read`**, **`check("base")`** reading **`${base}_jsonPath`** / **`${base}_value`**, skip when either blank; match **`.+`** or regex starting with **`^`** via **`matches()`**, else exact string equality. Invoke **`check(...)`** only for bases present in that API’s CSV (see reference JMX):

| Block | `check(...)` bases |
|-------|---------------------|
| `Ready_API` | `data_status`, `data_ready`, `error_code`, `error_category` |
| `POST_CreateCustomer_API` | `data_customer_id`, `data_first_name`, `data_status`, `data_country_code`, `data_locale`, `error_code`, `error_category`, `detail_0_field`, `detail_0_issue` |
| `GET_CustomerProfile_API` | `data_customer_id`, `data_first_name`, `error_code`, `error_category` |
| `PATCH_CustomerProfile_API` | `request_id`, `error_code`, `error_category` |

4. **Response Time <= 2000ms** (same script as health).

Copy the **verbatim** `script` bodies from [`customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx) for each block’s **Conditional field assertions** so behavior stays aligned.

If **`design.md` / NFRs** require a different SLA for one route (e.g. long upstream wait), change **only** that sampler’s final **JSR223Assertion** threshold and message and note it in **TestPlan.comments**.

#### Simple Data Writer (per API)

Use `ResultCollector` **`guiclass="SimpleDataWriter"`** with a full **`saveConfig`** **`SampleSaveConfiguration`**: enable **time, latency, timestamp, success, label, code, message, threadName, dataType, assertions, subresults, fieldNames, bytes, sentBytes, url, threadCounts, idleTime, connectTime**; **`saveAssertionResultsFailureMessage` true**; **responseData** / **samplerData** / **headers** typically **false**. Set **`filename`** to **`jtl/{METHOD}_{api-slug}.jtl`** (e.g. `jtl/GET_health.jtl`). Run JMeter with working directory **`tests/functional`** so **`data/`** and **`jtl/`** resolve.

#### Global listeners

After all `GenericController` blocks, add **`View Results Tree`** and **`Summary Report`** `ResultCollector` elements (reference JMX includes full `saveConfig` on each).

**JMX rules (summary):**

1. **`variableNames`** MUST match the CSV header **exactly** (order, no spaces).
2. **GET:** `postBodyRaw` **false**, empty arguments. **POST/PATCH/PUT:** `postBodyRaw` **true**, body **`${Req_body}`**.
3. Every sampler: **ResponseAssertion** + **success JSONPathAssertion** + (**Health:** **status** JSONPathAssertion) + (**non-Health:** conditional **JSR223Assertion**) + **SLA JSR223Assertion**.
4. Conditional assertions: **groovy** + Jayway JsonPath; **do not** use **`ISREGEX=true`** on **JSONPathAssertion** for field regex — use **JSR223** instead.
5. Default SLA: **2000 ms** (**NFR-001**); override per sampler when NFR requires.
6. API order: **Health → Ready → business** APIs.
7. **Optional:** inner **`IfController`** / **JSR223PostProcessor** “pass when status matches” for chained flows — **not** present on the reference **`customer-process-api-AllAPIs.jmx`**; add only when needed.

## SoapUI 5.8 REST mock (pair with JMeter)

Use this when JMeter hits a **local stub** instead of a deployed service. Prerequisite: CSV branches and spec alignment per **[generate-soapui-mock-api](./generate-soapui-mock-api/SKILL.md) Phases 1–2**.

### Quick start (mock)

| Input | Typical path | Use |
|-------|----------------|-----|
| JMX | `tests/functional/{microservice}-AllAPIs.jmx` | **Port alignment:** `HTTPSampler.port` (and domain) from **HTTP Request Defaults** and any **per-sampler** overrides |
| OpenAPI | `specs/openapi/{service}-api.json` (or feature-local `*-api.json`) | Success / validation JSON shapes for mock responses |
| Reference JMX | [`customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx) | Assertions and CSV wiring to mirror |

**Outputs (fixed layout):**

```
tests/functional/MockAPI/
├── {service}-mock-soapui-5.8.xml
└── RUNNING.txt
```

Keep this layout unless the user explicitly changes the convention.

### Match JMeter HTTP defaults (port / host)

Set the mock **`port`**, **`path`**, and **`host`** to the same values as the JMX **HTTP Request Defaults** (and each **`HTTPSamplerProxy`** if the plan duplicates domain/port/protocol on samplers). Goal: **no manual JMeter edits** when switching between mock and real env. If the mock port changes, **update the JMX in the same change** (or document both).

### Build the SoapUI 5.8 project XML

1. Root: `con:soapui-project` with `xmlns:con="http://eviware.com/soapui/config"` and **`soapui-version="5.8.0"`** (or the user’s exact 5.8 patch).
2. One **`con:mockService`** with `port` / `path` / `host` matching the JMX.
3. **`con:setting`** `com.eviware.soapui.impl.wsdl.mock.WsdlMockService@request-wsdl` → **`false`** (copy from a working project in this repo if the id varies by build).
4. Include minimal empty siblings (`con:soapMockOperations`, `con:restMockOperations`, etc.) as needed for a valid tree.
5. Implement behavior in **`con:onRequestScript`** (CDATA Groovy) when one path has **many** status/body variants or CSV mixes **200 / 404 / 422** on the same route (not only static REST mock actions).

### OnRequest Groovy patterns (REST)

Patterns that work across SoapUI 5.8 builds:

- **Response:** Create `new com.eviware.soapui.impl.wsdl.mock.WsdlMockResult(mockRequest)`, set `mockRequest.httpResponse` status and **`Content-Type: application/json;charset=UTF-8`**, write JSON with **`writer`**, fall back to **`getOutputStream()`** on failure.
- **Path:** Prefer **`mockRequest.getPath()`**, then **`mockRequest.path`** or **`getHttpRequest().getRequestURI()`** (strip query string; optionally **`URLDecoder.decode`**).
- **Method:** Prefer **`mockRequest.getMethod()`**, then **`httpMethod`** or **`getHttpRequest().getMethod()`**; normalize to uppercase.
- **POST body:** **`mockRequest.requestContent`** and fallback **`getRequestContent()`**.
- **JSON:** **`groovy.json.JsonSlurper`** / **`JsonOutput`**.

**Order of checks:** Evaluate **404**, **422 / validation**, and **malicious input** branches **before** default **200** paths so security and edge CSV rows behave correctly.

**CDATA:** Do not embed **`]]>`** inside the script (breaks XML).

### Response time (≤ 2000 ms, NFR-001)

**6a — Mock script guard:** At the **top** of **`con:onRequestScript`**, capture **`System.currentTimeMillis()`**; after routing, if elapsed **> 2000**, **`log.warn`** with path (does not fail the HTTP response). Surfaces slow mock logic during development.

**6b — SoapUI test steps (optional):** If the project has **`con:testSuite`** / REST steps, add a **Response SLA** assertion (**2000** ms) on each step that calls the API (see **global** doc for XML snippet).

**6c — JMeter:** Enforce **≤ 2000 ms** on each **`HTTPSamplerProxy`** via **`JSR223Assertion`** (reference JMX) or **`DurationAssertion`** — see **Phase 5** above. Threshold **2000** ms unless a feature NFR overrides a specific sampler.

### RUNNING.txt

Under **`tests/functional/MockAPI/RUNNING.txt`**, document:

- Import path to the **`.xml`**
- How to start the mock (e.g. REST Mock Editor → Start)
- **Port = JMeter HTTP defaults** and **`tests/functional`** as JMeter CWD for **`data/`** paths
- Traceability: which **CSV** files and **spec** paths the mock satisfies
- That **2000 ms** is enforced in JMeter (and optional SoapUI test SLA)

Use plain **`.txt`** unless the user prefers Markdown.

Use **stable UUID** `id` values on **`soapui-project`** and **`mockService`** so diffs stay readable.

### Reference implementations in repo

- **JMeter:** [`customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx)
- **SoapUI:** [`tests/functional/MockAPI/customer-process-mock-soapui-5.8.xml`](../tests/functional/MockAPI/customer-process-mock-soapui-5.8.xml) and [`RUNNING.txt`](../tests/functional/MockAPI/RUNNING.txt)

## Naming conventions


| Artifact | Convention | Example |
| -------- | ---------- | ------- |
| JMX file | `{microservice-name}-AllAPIs.jmx` | `paytronix-rewards-svc-AllAPIs.jmx` |
| CSV file | `{METHOD}_{api-slug}.csv` | `GET_balance.csv`, `POST_redeem.csv` |
| Case ID | `{API_SLUG}_{status}_{seq}` | `BAL_200_01`, `RED_422_01` |
| SoapUI project file | `{service}-mock-soapui-5.8.xml` | `customer-process-mock-soapui-5.8.xml` |
| SoapUI mock service | `{Service}VirtualMock` | `CustomerProcessVirtualMock` |
| SoapUI project `name` | `{Service}MockAPI` | `CustomerProcessMockAPI` |


**Regex patterns (in `{field}_value`):**

- Any string: `.+`
- Integer: `^-?\d+$`
- Optional: `.*`

## Checklist

Before completing, verify:

- Read `requirements.md` for Feature ID, user stories, NFRs
- Read `design.md` for API table, error formats
- Read OpenAPI spec for paths, methods, schemas
- List all APIs as `{METHOD}_{api-slug}`
- Create CSV per API with standard + schema columns (`success_jsonPath`, `success_value` included)
- Add `<EOF>` row to each CSV
- Generate `.jmx` aligned to [`customer-process-api-AllAPIs.jmx`](../tests/functional/customer-process-api-AllAPIs.jmx): TestPlan → ThreadGroup → HTTP defaults → HeaderManager → per-API `GenericController` blocks → global listeners
- Each API block has: `_Reset counter` → DebugSampler → WhileController → [CSVDataSet (UTF-8, quotedData), DebugSampler, IfController → [DebugSampler, HTTPSamplerProxy + assertions], DebugSampler, Log Counter, ConstantTimer] → DebugSampler → Simple Data Writer with `saveAssertionResultsFailureMessage` true
- CSV `variableNames` in CSVDataSet match CSV header exactly (same order, no spaces)
- **Health_API:** status `JSONPathAssertion` uses **`${status_value}`** (no Groovy `toLowerCase` on expected); **no** conditional field JSR223
- **Ready + business APIs:** conditional **JSR223Assertion** `check(...)` list matches the CSV columns for that API (see Phase 5 table)
- Every API has: `ResponseAssertion` + `JSONPathAssertion` (success) + SLA **JSR223Assertion** (default **2000 ms** unless NFR overrides)
- Global `View Results Tree` + `Summary Report` ResultCollectors placed at end, outside all API blocks
- **SoapUI (when delivering a mock):** Prerequisite **generate-soapui-mock-api** Phases 1–2 done; **`tests/functional/MockAPI/`** contains **`{service}-mock-soapui-5.8.xml`** + **`RUNNING.txt`**; mock **host/port/path** matches JMX; **`soapui-version` 5.8.x**; **`onRequestScript`** uses safe path/method/body fallbacks, no illegal CDATA; **2000 ms** guard **`log.warn`** at end of script; **RUNNING.txt** documents port, CWD, CSV/spec traceability and JMeter SLA

## Additional resources

- Enterprise spec (extended JMeter assertion Groovy + CSV tables): [global/qa-validation-spec.md](../global/qa-validation-spec.md)
- Reference JMX: [tests/functional/customer-process-api-AllAPIs.jmx](../tests/functional/customer-process-api-AllAPIs.jmx)
- SoapUI mock example: [tests/functional/MockAPI/customer-process-mock-soapui-5.8.xml](../tests/functional/MockAPI/customer-process-mock-soapui-5.8.xml)
- Full workflow with Gherkin: [generate-api-test-assets/Test.md](./generate-api-test-assets/Test.md)
- JMX XML structure: [generate-api-test-assets/jmx-template.md](./generate-api-test-assets/jmx-template.md)
- CSV column mapping by API type: [generate-api-test-assets/csv-mapping.md](./generate-api-test-assets/csv-mapping.md)

