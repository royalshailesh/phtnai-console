# CSV Column Mapping Reference

Detailed mapping from OpenAPI schemas to CSV columns and JMX assertions.

## Standard Columns (All CSVs)

| Column | Type | Purpose | Example |
|--------|------|---------|---------|
| `counter` | Required | Row identifier; `<EOF>` in last row | `1`, `2`, `<EOF>` |
| `case_id` | Required | Unique test case ID | `BAL_200_01` |
| `enabled` | Required | Run this row (true/false) | `true` |
| `path` | Required | Full request path with params substituted | `/v1/users/user-123/rewards/balance` |
| `Req_query_param_key` | Optional | Query parameter name | `limit` |
| `Req_query_param_value` | Optional | Query parameter value | `10` |
| `Req_body` | Optional | Request body (JSON, double-quote escaped) | `{"reward_id":"RWD-001"}` |
| `Req_user_id` | Optional | Path variable `{user_id}` | `user-123` |
| `expected_status` | Required | Expected HTTP status code | `200`, `404`, `422` |

## Response Assertion Columns

For each field in the OpenAPI response schema, add two columns:

| Column Pattern | Purpose | Example |
|----------------|---------|---------|
| `{field}_jsonPath` | JSONPath expression | `$.user_id`, `$.balance` |
| `{field}_value` | Expected value or regex | `user-123`, `^-?\d+$` |

## API-Specific Column Mappings

### Health/Ready Endpoints

**OpenAPI Schema:** `HealthResponse`, `ReadyResponse`

```csv
counter,case_id,enabled,path,Req_query_param_key,Req_query_param_value,Req_body,Req_user_id,expected_status,status_jsonPath,status_value
1,HEALTH_200_01,true,/health,,,,,200,$.status,ok
<EOF>,,,,,,,,,,
```

### GET with Path Parameter (Balance, History)

**OpenAPI Schema:** `BalanceResponse`
```json
{
  "user_id": "string",
  "balance": "integer"
}
```

**CSV Columns:**
```csv
counter,case_id,enabled,path,Req_query_param_key,Req_query_param_value,Req_body,Req_user_id,expected_status,user_id_jsonPath,user_id_value,balance_jsonPath,balance_value,detail_jsonPath,detail_value,detail_0_loc_jsonPath,detail_0_loc_value,detail_0_msg_jsonPath,detail_0_msg_value,detail_0_type_jsonPath,detail_0_type_value,detail_0_input_jsonPath,detail_0_input_value,detail_0_ctx_jsonPath,detail_0_ctx_value
```

**Example Rows:**
```csv
1,BAL_200_01,true,/v1/users/user-123/rewards/balance,,,,user-123,200,$.user_id,user-123,$.balance,^-?\d+$,,,,,,,,,,,,
2,BAL_200_02,true,/v1/users/user-abc/rewards/balance,,,,user-abc,200,$.user_id,user-abc,$.balance,^-?\d+$,,,,,,,,,,,,
3,BAL_404_01,true,/v1/users/nonexistent/rewards/balance,,,,nonexistent,404,,,,,$.error.code,USER_NOT_FOUND,,,,,,,,,
4,BAL_422_01,true,/v1/users//rewards/balance,,,,,422,,,,,$.detail,,$.detail[0].loc,,$.detail[0].msg,.+,$.detail[0].type,.+,$.detail[0].input,.*,$.detail[0].ctx,.*
<EOF>,,,,,,,,,,,,,,,,,,,,,,,,
```

### POST with Request Body (Redeem)

**OpenAPI Request Schema:** `RedeemRequest`
```json
{
  "reward_id": "string",
  "points": "integer"
}
```

**OpenAPI Response Schema:** `RedeemResponse`
```json
{
  "user_id": "string",
  "redemption_id": "string",
  "points_redeemed": "integer"
}
```

**CSV Columns:**
```csv
counter,case_id,enabled,path,Req_query_param_key,Req_query_param_value,Req_body,Req_user_id,expected_status,user_id_jsonPath,user_id_value,redemption_id_jsonPath,redemption_id_value,points_redeemed_jsonPath,points_redeemed_value,detail_jsonPath,detail_value,detail_0_loc_jsonPath,detail_0_loc_value,detail_0_msg_jsonPath,detail_0_msg_value,detail_0_type_jsonPath,detail_0_type_value
```

**Example Rows:**
```csv
1,RED_200_01,true,/v1/users/user-123/rewards/redeem,,,"{""reward_id"":""RWD-001"",""points"":100}",user-123,200,$.user_id,user-123,$.redemption_id,.+,$.points_redeemed,^-?\d+$,,,,,,,,
2,RED_402_01,true,/v1/users/user-low/rewards/redeem,,,"{""reward_id"":""RWD-001"",""points"":9999}",user-low,402,,,,,,,$.error.code,INSUFFICIENT_POINTS,,,,,,
3,RED_422_01,true,/v1/users/user-123/rewards/redeem,,,"{""reward_id"":"""",""points"":100}",user-123,422,,,,,,,$.detail,,$.detail[0].loc,,$.detail[0].msg,.+,$.detail[0].type,.+
<EOF>,,,,,,,,,,,,,,,,,,,,,,,
```

### GET List (List Rewards)

**OpenAPI Response Schema:** `ListRewardsResponse`
```json
{
  "rewards": [
    {
      "id": "string",
      "name": "string",
      "points_required": "integer"
    }
  ]
}
```

**CSV Columns:**
```csv
counter,case_id,enabled,path,Req_query_param_key,Req_query_param_value,Req_body,Req_user_id,expected_status,rewards_jsonPath,rewards_value,rewards_0_id_jsonPath,rewards_0_id_value,rewards_0_name_jsonPath,rewards_0_name_value,rewards_0_points_required_jsonPath,rewards_0_points_required_value
```

**Example Rows:**
```csv
1,LIST_200_01,true,/v1/rewards,,,,,200,$.rewards,.*,$.rewards[0].id,.+,$.rewards[0].name,.+,$.rewards[0].points_required,^-?\d+$
2,LIST_200_02,true,/v1/rewards,limit,5,,,200,$.rewards,.*,$.rewards[0].id,.+,$.rewards[0].name,.+,$.rewards[0].points_required,^-?\d+$
<EOF>,,,,,,,,,,,,,,,,
```

## Validation Error Columns

For 422/400 responses with FastAPI validation errors:

**OpenAPI Schema:** `HTTPValidationError`
```json
{
  "detail": [
    {
      "loc": ["body", "field_name"],
      "msg": "error message",
      "type": "error_type",
      "input": "invalid_value",
      "ctx": {}
    }
  ]
}
```

**Standard Validation Columns:**

| Column | JSONPath | Typical Value |
|--------|----------|---------------|
| `detail_jsonPath` | `$.detail` | (array exists) |
| `detail_value` | | (empty or `.*`) |
| `detail_0_loc_jsonPath` | `$.detail[0].loc` | |
| `detail_0_loc_value` | | (array, e.g., `["body","reward_id"]`) |
| `detail_0_msg_jsonPath` | `$.detail[0].msg` | |
| `detail_0_msg_value` | | `.+` (any non-empty string) |
| `detail_0_type_jsonPath` | `$.detail[0].type` | |
| `detail_0_type_value` | | `.+` (e.g., `string_too_short`) |
| `detail_0_input_jsonPath` | `$.detail[0].input` | |
| `detail_0_input_value` | | `.*` (optional) |
| `detail_0_ctx_jsonPath` | `$.detail[0].ctx` | |
| `detail_0_ctx_value` | | `.*` (optional) |

## Business Error Columns

For business logic errors (404, 402, 500):

**OpenAPI Schema:** `ErrorResponse`
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human readable message",
    "details": {},
    "request_id": "uuid"
  }
}
```

**Error Columns:**

| Column | JSONPath | Example Value |
|--------|----------|---------------|
| `error_code_jsonPath` | `$.error.code` | |
| `error_code_value` | | `USER_NOT_FOUND`, `INSUFFICIENT_POINTS` |
| `error_message_jsonPath` | `$.error.message` | |
| `error_message_value` | | `.+` |
| `error_request_id_jsonPath` | `$.error.request_id` | |
| `error_request_id_value` | | `.+` |

## Regex Patterns

| Pattern | Meaning | Use For |
|---------|---------|---------|
| `.+` | One or more characters | Required string fields |
| `.*` | Zero or more characters | Optional fields |
| `^-?\d+$` | Integer (positive or negative) | Numeric fields |
| `^[0-9a-f-]{36}$` | UUID format | ID fields |
| `^\d{4}-\d{2}-\d{2}` | ISO date prefix | Date fields |

## Case ID Convention

Format: `{API_SLUG}_{STATUS}_{SEQUENCE}`

| API | Prefix | Examples |
|-----|--------|----------|
| Health | `HEALTH` | `HEALTH_200_01`, `HEALTH_405_01` |
| Ready | `READY` | `READY_200_01` |
| Balance | `BAL` | `BAL_200_01`, `BAL_404_01`, `BAL_422_01` |
| History | `HIST` | `HIST_200_01`, `HIST_404_01` |
| Redeem | `RED` | `RED_200_01`, `RED_402_01`, `RED_422_01` |
| List Rewards | `LIST` | `LIST_200_01`, `LIST_200_02` |

## Security Test Cases

For security scenarios, use special values:

| Scenario | `Req_user_id` Value | Expected Status |
|----------|---------------------|-----------------|
| Path traversal | `../../../etc/passwd` | 400 or 422 |
| SQL injection | `'; DROP TABLE users;--` | 400 or 422 |
| XSS | `<script>alert(1)</script>` | 400 or 422 |
| Oversized (10k) | `__LEN_10000__` (placeholder) | 400 or 422 |
| Oversized (100k) | `__LEN_100000__` (placeholder) | 400 or 422 |

**Note:** Replace `__LEN_N__` placeholders with actual strings of N characters when generating CSV.

## EOF Row

**CRITICAL:** Every CSV must end with an EOF row:

```csv
<EOF>,,,,,,,,,,,,,,,
```

- First column is literally `<EOF>`
- All other columns are empty
- Column count must match header
