---
name: generate-api-test-assets
description: >-
  Generate API test artifacts from specifications: Gherkin feature files, JMeter JMX scripts, 
  and per-API CSV test data. Use when creating functional tests, generating test cases from 
  OpenAPI specs, building JMeter automation, or when the user mentions test generation, 
  feature files, JMX, or CSV test data.
---

# Generate API Test Assets

Generate functional test artifacts for microservices from specification documents.

## Quick Start

**Inputs Required:**
- `requirements.md` - User stories, acceptance criteria, NFRs
- `design.md` - API endpoints, error formats, integrations  
- OpenAPI spec (`*-api.json`) - Paths, methods, schemas

**Outputs Generated:**
- `.feature` file - Gherkin test scenarios
- `.jmx` file - JMeter automation script
- Per-API `.csv` files - Test data

## Workflow

### Phase 1: Gather Inputs

Read the specification files:

```
specs/features/{feature-name}/requirements.md
specs/features/{feature-name}/design.md
specs/openapi/{service}-api.json
```

**IMPORTANT:** Generate from specs only. Do NOT reference existing JMX, feature, or CSV files.

### Phase 2: Extract API Inventory

Parse OpenAPI spec `paths` and extract for each endpoint:

| Field | Source | Example |
|-------|--------|---------|
| Path | `paths` key | `/v1/users/{user_id}/rewards/balance` |
| Method | HTTP method | `GET`, `POST` |
| Operation ID | `operationId` | `get_balance_v1_users__user_id__rewards_balance_get` |
| Response schema | `responses.200.content.application/json.schema` | `BalanceResponse` |
| Request schema | `requestBody.content.application/json.schema` | (for POST/PUT) |
| Parameters | `parameters` | path params, query params |

**Derive api-slug from path:**
- `/health` → `health`
- `/v1/users/{user_id}/rewards/balance` → `balance`
- `/v1/users/{user_id}/rewards/redeem` → `redeem`
- `/v1/rewards` → `list_rewards`

### Phase 3: Map Requirements to Scenarios

From `requirements.md` extract:
- Feature ID (e.g., `FEAT-USER-REWARDS-001`)
- User Stories and acceptance criteria
- NFRs and Business Rules

From `design.md` extract:
- API table (endpoint, method, request, response)
- Error response format
- Validation error format

**Scenario types per API:**
- **Positive:** Valid request → 200/201
- **Negative:** Invalid input → 400, 404, 422
- **Edge:** Empty list, zero balance, max values
- **Integration:** Upstream unavailable → 502, 503
- **Security:** Path traversal, injection, oversized input

### Phase 4: Generate Feature File

**Location:** `tests/functional/{microservice-name}.feature`

**Structure:**

```gherkin
# {Feature Title} - Comprehensive API Test Cases
# Generated from requirements.md, design.md, and {openapi-spec}.json
# Feature ID: {FEAT-ID}

@{feature-tag} @{service-tag}
Feature: {Feature Title} API

  Background:
    Given the {upstream-service} is available at {base_url}
    And the {microservice} base URL is "{rewards_base_url}"

  # =============================================================================
  # HEALTH ENDPOINTS
  # =============================================================================

  @health @positive
  Scenario Outline: Health endpoint - positive
    When I request GET "<path>"
    Then the response status is <expected_status>
    And the response Content-Type is "application/json"
    And the response body matches:
      | jsonPath           | value          |
      | <status_jsonPath>  | <status_value> |
    Examples:
      | path    | expected_status | status_jsonPath | status_value |
      | /health | 200             | $.status        | ok           |

  # =============================================================================
  # {METHOD} {API_PATH}
  # =============================================================================

  @{api-slug} @positive
  Scenario Outline: {API description} - valid request
    When I request {METHOD} "<path>"
    Then the response status is <expected_status>
    And the response body matches:
      | jsonPath           | value          |
      | <field1_jsonPath>  | <field1_value> |
    Examples:
      | path | Req_user_id | expected_status | field1_jsonPath | field1_value |

  @{api-slug} @negative
  Scenario Outline: {API description} - error case
    ...

  # =============================================================================
  # SECURITY TEST CASES
  # =============================================================================

  @security @path-traversal
  Scenario Outline: Security - path traversal attempts
    ...
```

**Rules:**
- Use `Scenario Outline` with `Examples` for data-driven cases
- Column names must align with CSV columns
- Tags: `@health`, `@{api-slug}`, `@positive`, `@negative`, `@edge`, `@security`

### Phase 5: Generate CSV Test Data

**Location:** `tests/functional/data/{METHOD}_{api-slug}.csv`

**Standard columns (all CSVs):**

| Column | Purpose | Example |
|--------|---------|---------|
| `counter` | Row ID; `<EOF>` in last row | `1`, `<EOF>` |
| `case_id` | Unique test case ID | `BAL_200_01` |
| `enabled` | Run this row | `true` |
| `path` | Full request path | `/v1/users/user-123/rewards/balance` |
| `Req_query_param_key` | Query param name | |
| `Req_query_param_value` | Query param value | |
| `Req_body` | Request body (JSON, escaped) | `{"reward_id":"RWD-001"}` |
| `Req_user_id` | Path variable | `user-123` |
| `expected_status` | Expected HTTP status | `200` |
| `success_jsonPath` | JSONPath for top-level success flag | `$.success` |
| `success_value` | Expected value for success flag | `true` |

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

**CRITICAL:** Every CSV must end with `<EOF>` row.

### Phase 6: Generate JMX File

**Location:** `tests/functional/{microservice-name}-AllAPIs.jmx`

#### Outer Structure

Every JMX must have this top-level wrapper:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan testname="{microservice-name} API Tests">
      <stringProp name="TestPlan.comments">FEAT-{FEAT-ID} - functional test suite</stringProp>
    </TestPlan>
    <hashTree>
      <ThreadGroup testname="API Test Thread Group">
        <intProp name="ThreadGroup.num_threads">1</intProp>
        <intProp name="ThreadGroup.ramp_time">1</intProp>
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController">
          <stringProp name="LoopController.loops">1</stringProp>
          <boolProp name="LoopController.continue_forever">false</boolProp>
        </elementProp>
      </ThreadGroup>
      <hashTree>
        <ConfigTestElement testname="HTTP Request Defaults">
          <stringProp name="HTTPSampler.domain">{base-domain}</stringProp>
          <stringProp name="HTTPSampler.port">443</stringProp>
          <stringProp name="HTTPSampler.protocol">https</stringProp>
        </ConfigTestElement>
        <hashTree/>
        <HeaderManager testname="HTTP Header Manager">
          <!-- Content-Type: application/json -->
          <!-- Accept: application/json -->
        </HeaderManager>
        <hashTree/>

        <!-- ===== Per-API blocks here (Health → Ready → business APIs) ===== -->

        <!-- ===== Global result collectors ===== -->
        <ResultCollector testname="View Results Tree" guiclass="ViewResultsFullVisualizer"/>
        <hashTree/>
        <ResultCollector testname="Summary Report" guiclass="SummaryReport"/>
        <hashTree/>
      </hashTree>
    </hashTree>
  </hashTree>
</jmeterTestPlan>
```

#### Per-API Block Structure

Repeat this block for each API (Health, Ready, and every business endpoint):

```xml
<GenericController testname="{API_Name}_API"/>
<hashTree>

  <!-- 1. Reset counter at start of each API block -->
  <JSR223Sampler testname="_Reset counter">
    <stringProp name="scriptLanguage">groovy</stringProp>
    <stringProp name="script">vars.put("counter", "");</stringProp>
  </JSR223Sampler>
  <hashTree/>
  <DebugSampler testname="After _Reset counter" displayJMeterVariables="true"/>
  <hashTree/>

  <!-- 2. While loop: iterate CSV rows until EOF -->
  <WhileController testname="While counter != EOF">
    <stringProp name="WhileController.condition">${__jexl3("${counter}" != "&lt;EOF&gt;",)}</stringProp>
  </WhileController>
  <hashTree>

    <!-- 2a. CSV data source -->
    <CSVDataSet testname="CSV Data Set - {api-slug}">
      <stringProp name="filename">data/{METHOD}_{api-slug}.csv</stringProp>
      <stringProp name="variableNames">{exact CSV header — comma-separated, no spaces}</stringProp>
      <boolProp name="ignoreFirstLine">true</boolProp>
      <stringProp name="delimiter">,</stringProp>
      <boolProp name="recycle">false</boolProp>
      <boolProp name="stopThread">false</boolProp>
      <stringProp name="shareMode">shareMode.all</stringProp>
    </CSVDataSet>
    <hashTree/>
    <DebugSampler testname="${counter} - In While Before IF" displayJMeterVariables="true"/>
    <hashTree/>

    <!-- 2b. Guard: skip EOF row -->
    <IfController testname="If counter != EOF">
      <stringProp name="IfController.condition">${__jexl3("${counter}" != "&lt;EOF&gt;",)}</stringProp>
      <boolProp name="IfController.evaluateAll">false</boolProp>
    </IfController>
    <hashTree>
      <DebugSampler testname="${counter} - In IF" displayJMeterVariables="true"/>
      <hashTree/>

      <!--
        BUSINESS APIs ONLY: add inner IfController to conditionally run the HTTP request
        based on whether the prior sampler returned HTTP 200 (chained API calls).
        Omit this inner IfController for standalone Health / Ready endpoints.

      <IfController testname="If Controller">
        <stringProp name="IfController.condition">${__groovy(prev.getResponseCode() == '200')}</stringProp>
        <boolProp name="IfController.useExpression">true</boolProp>
      </IfController>
      <hashTree>
      -->

      <!-- 2c. HTTP request -->
      <HTTPSamplerProxy testname="{METHOD} /{api-slug}">
        <stringProp name="HTTPSampler.domain">{base-domain}</stringProp>
        <stringProp name="HTTPSampler.port">443</stringProp>
        <stringProp name="HTTPSampler.protocol">https</stringProp>
        <stringProp name="HTTPSampler.path">${path}</stringProp>
        <stringProp name="HTTPSampler.method">{METHOD}</stringProp>
        <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
        <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
        <!-- GET: postBodyRaw=false, no body -->
        <!-- POST/PUT: postBodyRaw=true, body=${Req_body} -->
        <boolProp name="HTTPSampler.postBodyRaw">false</boolProp>
      </HTTPSamplerProxy>
      <hashTree>

        <!-- Assertion 1: HTTP status code (required in every API) -->
        <ResponseAssertion testname="Status Code Assertion">
          <stringProp name="1187404571">${expected_status}</stringProp>
          <stringProp name="Assertion.test_field">Assertion.response_code</stringProp>
          <intProp name="Assertion.test_type">8</intProp>
        </ResponseAssertion>
        <hashTree/>

        <!-- Assertion 2: success flag (required in every API) -->
        <JSONPathAssertion testname="success Assertion">
          <stringProp name="JSON_PATH">${success_jsonPath}</stringProp>
          <stringProp name="EXPECTED_VALUE">${__groovy("${success_value}".toLowerCase())}</stringProp>
          <boolProp name="JSONVALIDATION">true</boolProp>
          <boolProp name="ISREGEX">false</boolProp>
        </JSONPathAssertion>
        <hashTree/>

        <!--
          Assertion 3+: Conditional field assertions (one JSR223Assertion per field or group).
          Use this groovy pattern — only asserts when CSV columns are populated;
          handles both regex (.+, ^…$) and exact-match values:

          import com.jayway.jsonpath.JsonPath
          def jsonPath = vars.get("{field}_jsonPath")
          def expectedValue = vars.get("{field}_value")
          if (jsonPath != null && !jsonPath.isEmpty() && expectedValue != null && !expectedValue.isEmpty()) {
              def response = prev.getResponseDataAsString()
              def actualValue = JsonPath.read(response, jsonPath).toString()
              if (expectedValue == ".+" || expectedValue.startsWith("^")) {
                  if (!actualValue.matches(expectedValue)) {
                      AssertionResult.setFailure(true)
                      AssertionResult.setFailureMessage("Expected {field} to match '" + expectedValue + "' but got '" + actualValue + "'")
                  }
              } else {
                  if (actualValue != expectedValue) {
                      AssertionResult.setFailure(true)
                      AssertionResult.setFailureMessage("Expected {field} '" + expectedValue + "' but got '" + actualValue + "'")
                  }
              }
          }
        -->
        <JSR223Assertion testname="Conditional {field} Assertion">
          <stringProp name="scriptLanguage">groovy</stringProp>
          <stringProp name="script"><!-- groovy from pattern above --></stringProp>
        </JSR223Assertion>
        <hashTree/>

        <!-- Last assertion: Response time NFR (required in every API) -->
        <JSR223Assertion testname="Response Time &lt;= 2000ms">
          <stringProp name="scriptLanguage">groovy</stringProp>
          <stringProp name="cacheKey">true</stringProp>
          <stringProp name="script">long responseTime = prev.getTime()
long threshold = 2000
if (responseTime &gt; threshold) {
    AssertionResult.setFailure(true)
    AssertionResult.setFailureMessage(
        "Response time exceeded 2000ms: " + responseTime + "ms (NFR-001)"
    )
}</stringProp>
        </JSR223Assertion>
        <hashTree/>

        <!--
          BUSINESS APIs ONLY: post-processor to force pass when HTTP status matches expected.
          Add inside the HTTP sampler's hashTree when the inner IfController is used.

        <JSR223PostProcessor testname="Pass when HTTP status matches CSV expected_status">
          <stringProp name="scriptLanguage">groovy</stringProp>
          <stringProp name="script">def exp = vars.get("expected_status")?.trim()
def act = prev.getResponseCode()?.trim()
if (exp && act && exp == act) {
    prev.setSuccessful(true)
}</stringProp>
        </JSR223PostProcessor>
        -->

      </hashTree>
      <!-- Close inner IfController hashTree for business APIs here if used -->
    </hashTree>

    <!-- 2d. Debug / counter housekeeping (after IfController) -->
    <DebugSampler testname="${counter} - After IF" displayJMeterVariables="true"/>
    <hashTree/>
    <JSR223PostProcessor testname="Log Counter">
      <stringProp name="scriptLanguage">groovy</stringProp>
      <stringProp name="script">
if (vars.get("counter") == "&lt;EOF&gt;") {
    vars.put("X", "STOP");
} else {
    log.info("counter = " + vars.get("counter"));
}
      </stringProp>
    </JSR223PostProcessor>
    <hashTree/>
    <ConstantTimer testname="Delay">
      <stringProp name="ConstantTimer.delay">300</stringProp>
    </ConstantTimer>
    <hashTree/>

  </hashTree><!-- end While hashTree -->

  <!-- 3. After-while debug sampler -->
  <DebugSampler testname="${counter} - After While" displayJMeterVariables="true"/>
  <hashTree/>

  <!-- 4. Per-API result writer -->
  <ResultCollector testname="Simple Data Writer - {api-slug}" guiclass="SimpleDataWriter">
    <stringProp name="filename">{output-dir}/{api-slug}.jtl</stringProp>
  </ResultCollector>
  <hashTree/>

</hashTree><!-- end GenericController hashTree -->
```

**JMX Rules:**
1. `variableNames` in CSVDataSet must match the CSV header **exactly** (same order, no spaces)
2. GET: `postBodyRaw=false`, no body element; POST/PUT: `postBodyRaw=true`, body from `${Req_body}`
3. `ResponseAssertion` (status code) + `JSONPathAssertion` (success flag, `ISREGEX=false`) appear in **every** API
4. Use **`JSR223Assertion` with groovy** for any conditional or regex field assertions — do NOT use `ISREGEX=true` in JSONPathAssertion
5. `Response Time <= 2000ms` JSR223Assertion is required in every API (NFR-001)
6. Add the inner `IfController` (`prev.getResponseCode() == '200'`) only for business APIs that depend on a prior call succeeding
7. Order: Health → Ready → business APIs
8. Global `View Results Tree` and `Summary Report` ResultCollectors go at the end, outside all GenericController blocks

## Naming Conventions

| Artifact | Convention | Example |
|----------|------------|---------|
| Feature file | `{microservice-name}.feature` | `paytronix-rewards-svc.feature` |
| JMX file | `{microservice-name}-AllAPIs.jmx` | `paytronix-rewards-svc-AllAPIs.jmx` |
| CSV file | `{METHOD}_{api-slug}.csv` | `GET_balance.csv`, `POST_redeem.csv` |
| Case ID | `{API_SLUG}_{status}_{seq}` | `BAL_200_01`, `RED_422_01` |

**Regex patterns:**
- Any string: `.+`
- Integer: `^-?\d+$`
- Optional: `.*`

## Checklist

Before completing, verify:

- [ ] Read `requirements.md` for Feature ID, user stories, NFRs
- [ ] Read `design.md` for API table, error formats
- [ ] Read OpenAPI spec for paths, methods, schemas
- [ ] List all APIs as `{METHOD}_{api-slug}`
- [ ] Create CSV per API with standard + schema columns (`success_jsonPath`, `success_value` included)
- [ ] Add `<EOF>` row to each CSV
- [ ] Generate `.feature` with scenarios per API + security
- [ ] Generate `.jmx` outer structure: TestPlan → ThreadGroup → HTTP defaults → HeaderManager
- [ ] Each API block has: `_Reset counter` → DebugSampler → WhileController → [CSVDataSet, DebugSampler, IfController → [DebugSampler, HTTP + Assertions], DebugSampler, Log Counter, ConstantTimer] → DebugSampler → SimpleDataWriter
- [ ] CSV `variableNames` in CSVDataSet match CSV header exactly (same order, no spaces)
- [ ] Every API has: `ResponseAssertion` (status) + `JSONPathAssertion` (success, ISREGEX=false) + `Response Time <= 2000ms` JSR223Assertion
- [ ] Business APIs use `JSR223Assertion` with groovy conditional pattern for field assertions
- [ ] Business APIs with chained calls have inner `IfController` (`prev.getResponseCode() == '200'`) + `Pass when HTTP status matches` JSR223PostProcessor
- [ ] Global `View Results Tree` + `Summary Report` ResultCollectors placed at end, outside all API blocks
- [ ] Feature Examples columns match CSV columns

## Additional Resources

- For complete JMX XML structure, see [jmx-template.md](jmx-template.md)
- For CSV column mapping by API type, see [csv-mapping.md](csv-mapping.md)
