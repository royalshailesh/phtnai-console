# QA Validation: [Feature Name]

Use this template during **Acceptance** to record validation results. Each **test case** below includes **acceptance criteria in Gherkin** (`Given` / `When` / `Then`). That format is human-readable and maps directly to automated checks (e.g. Cucumber, REST step libraries, or scripted assertions).

**How to use**

1. **DSP `dsp-main` layout (default)** — Store QA validation results under `**services/<microservice/tests/functional/<microservice>/`**. `**<microservice>`** is the owning service folder name under `services/` (e.g. `customer_process_api`, `digital_experience_api`, `rewards_process_api`). Create one subdirectory per microservice under `**tests/functional/**`; do not place the canonical validation doc under `**specs/features/<feature-name>/tests/**` unless you are using the optional single-repo layout below.
  From the monorepo root `**dsp-main**`:  
   Add `**Test.md**` from this template under the `**services/customer_process_api/tests/functional/<microservice>/**` folder for that service’s validation. If one microservice validates multiple features, prefer `**Test-<feature-name>.md**` (kebab-case) so files stay distinct.
   **Per-service layout** (other monorepos or when not using the tree above) — you MAY instead use `**services/<microservice>/tests/functional/`** at the service root, matching the same `**Test.md`** / `**Test-<feature-name>.md**` naming.
   **Single-repo / spec-colocated layout** (optional) — when specs are not split by `services/<microservice>/`:
2. Replace bracketed placeholders. Keep Gherkin in sync with `requirements.md` user stories and acceptance criteria.
3. Add or remove test-case sections to match scope; keep one Gherkin scenario (or Scenario Outline) per logical case.

---

## Metadata


| Field                | Value                               |
| -------------------- | ----------------------------------- |
| **Requirements**     | [Link to requirements.md]           |
| **Design**           | [Link to design.md] (if applicable) |
| **QA Lead**          | [Name]                              |
| **Build Version**    | [Version/branch]                    |
| **Test Environment** | [Environment name]                  |
| **Validation Date**  | [YYYY-MM-DD]                        |


**Linking specs** — When `**Test.md`** (or `**Test-<feature-name>.md`**) lives under `**services/customer_process_api/tests/functional/<microservice>/**` (dsp-mainMay04), link to the feature spec with paths **relative to that file**:

- **Requirements:** `../../../specs/features/<feature-name>/requirements.md`
- **Design:** `../../../specs/features/<feature-name>/design.md`
- **Other feature artifacts** (e.g. OpenAPI JSON): `../../../specs/features/<feature-name>/<artifact>`

When the validation file lives under `**services/<microservice>/tests/functional/`** (per-service layout), use `**../../specs/features/<feature-name>/requirements.md`** (and the same prefix for design and other artifacts).

In the **single-repo** layout, `**Test.md`** sits next to `**requirements.md`** under `**specs/features/<feature-name>/**` — use `./requirements.md`, `./design.md`, etc.

---

## Environment Readiness

- Test environment mirrors production configuration
- Test data covers happy path, edge cases, error states
- Vendor sandboxes connected and responsive
- Feature flags match expected rollout state
- All testers have required access and credentials

---

## Test cases and acceptance criteria (Gherkin)

Use one block per test case. Tag scenarios for traceability and filtering (`@US-001`, `@smoke`, `@regression`, etc.).

### TC-001 — [Short title]


| Field          | Value                                   |
| -------------- | --------------------------------------- |
| **Story / AC** | [e.g. US-001 / AC from requirements.md] |
| **Type**       | Happy path / Negative / Edge / NFR      |
| **Result**     | Pass / Fail / Blocked                   |
| **Notes**      |                                         |


```gherkin
# language: en
@[feature-tag] @[story-or-ac-id] @[priority-or-suite-tag]
Feature: [Feature Name] — [capability under test]

  Scenario: [TC-001 short title]
    Given [precondition / system state]
    When [action the user or system takes]
    Then [observable outcome]
    And [additional outcome or assertion]
```

### TC-002 — [Short title]


| Field          | Value                 |
| -------------- | --------------------- |
| **Story / AC** |                       |
| **Type**       |                       |
| **Result**     | Pass / Fail / Blocked |
| **Notes**      |                       |


```gherkin
@[feature-tag] @[story-or-ac-id]
Feature: [Feature Name] — [capability under test]

  Scenario: [TC-002 short title]
    Given [precondition]
    When [action]
    Then [expected result]
```

### TC-003 — [Parameterized example]

Use **Scenario Outline** when the same steps run across multiple data rows (maps cleanly to data-driven automation).


| Field          | Value                 |
| -------------- | --------------------- |
| **Story / AC** |                       |
| **Type**       |                       |
| **Result**     | Pass / Fail / Blocked |
| **Notes**      |                       |


```gherkin
@[feature-tag] @[story-or-ac-id]
Feature: [Feature Name] — [capability under test]

  Scenario Outline: [Title describing the variant]
    Given [precondition using "<parameter>"]
    When [action]
    Then [expected outcome for "<parameter>"]

    Examples:
      | parameter   | expected |
      | [value_one] | [result] |
      | [value_two] | [result] |
```

---

## Edge cases and error states

Document each case with Gherkin so error handling is testable and automatable.

### EC-001 — [Edge case title]


| Field      | Value                       |
| ---------- | --------------------------- |
| **Source** | [requirements.md reference] |
| **Result** | Pass / Fail / Blocked       |
| **Notes**  |                             |


```gherkin
@[feature-tag] @edge
Scenario: [EC-001 title]
  Given [state that triggers the edge case]
  When [action]
  Then [expected system behavior]
```

### ES-001 — [Error state title]


| Field      | Value                       |
| ---------- | --------------------------- |
| **Source** | [requirements.md reference] |
| **Result** | Pass / Fail / Blocked       |
| **Notes**  |                             |


```gherkin
@[feature-tag] @error
Scenario: [ES-001 title]
  Given [precondition]
  When [action that triggers the error]
  Then [user-visible or API error behavior]
  And [logging, messaging, or recovery per spec]
```

---

## Integration points


| System   | Test Description    | Gherkin reference        | Result      | Notes |
| -------- | ------------------- | ------------------------ | ----------- | ----- |
| [System] | [What is validated] | [TC-00x / Scenario name] | Pass / Fail |       |


If integration is validated only in a combined scenario, add a dedicated block:

### INT-001 — [Integration test title]

```gherkin
@[feature-tag] @integration
Scenario: [INT-001 title]
  Given [upstream/downstream systems are in state …]
  When [action crosses the integration boundary]
  Then [end-to-end outcome]
```

---

## Performance validation

[Delete this section if no NFRs define performance budgets.]


| Budget                 | Spec threshold  | Measured | Result      |
| ---------------------- | --------------- | -------- | ----------- |
| [e.g. API p95 latency] | [e.g. < 500 ms] | [Actual] | Pass / Fail |


```gherkin
@[feature-tag] @nfr @performance
Scenario: [Performance check title]
  Given [load or environment conditions per NFR]
  When [operation under measurement]
  Then [response time or throughput] is within [threshold]
```

---

## Analytics validation

[Delete this section if requirements.md has no Analytics section.]


| Event                  | Trigger | Expected payload | Fires correctly? |
| ---------------------- | ------- | ---------------- | ---------------- |
| [From requirements.md] |         |                  | Yes / No         |


```gherkin
@[feature-tag] @analytics
Scenario: [Analytics event title]
  Given [user or system context]
  When [triggering action]
  Then analytics event "[event_name]" is emitted  And the payload includes [required fields]
```

---

## Defects found


| ID  | Severity    | Description | Type                              | Status                  |
| --- | ----------- | ----------- | --------------------------------- | ----------------------- |
|     | S1/S2/S3/S4 |             | Build / Spec Gap / Spec Ambiguity | Open / Fixed / Deferred |


> **Defect types:** Build defect (implementation doesn't match Spec) · Spec Gap (missing requirement) · Spec Ambiguity (multiple interpretations possible) · Spec Error (incorrect business rule)

---

## QA sign-off

- All acceptance criteria validated (Gherkin scenarios executed or automated)
- Edge cases and error states covered
- Integration points tested
- Performance within budget (if applicable)
- Analytics instrumentation confirmed (if applicable)
- No blocking defects (S1/S2)
- Regression suite green
- Defect log complete with dispositions


| Role    | Name   | Date   | Status                    |
| ------- | ------ | ------ | ------------------------- |
| QA Lead | [Name] | [Date] | Pass / Fail / Conditional |
| Product | [Name] | [Date] | Accepted / Not Accepted   |


> **If Conditional:** List conditions that must be met before release.

---

## Changelog


| Version | Date         | Author   | Changes                                                                                                                               |
| ------- | ------------ | -------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| 0.3.0   | [YYYY-MM-DD] | [Author] | Default storage path for dsp-mainMay04: `services/customer_process_api/tests/functional/<microservice>/`; spec link relatives updated |
| 0.2.0   | [YYYY-MM-DD] | [Author] | Structured test cases with Gherkin acceptance criteria                                                                                |
| 0.1.0   | [YYYY-MM-DD] | [Author] | Initial QA validation template                                                                                                        |


