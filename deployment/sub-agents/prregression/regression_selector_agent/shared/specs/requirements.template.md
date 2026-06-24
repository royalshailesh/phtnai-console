# [Feature Name] - Requirements

**Feature ID:** FEAT-XXX
**Version:** 0.1.0
**Status:** Draft | Ready | In Progress | Done
**Priority:** P0 | P1 | P2 | P3
**Domain:** [domain]
**Feature Brief:** [Link]
**Product Owner:** [Name]
**Tech Lead:** [Name]
**QA Lead:** [Name]
**Last Updated:** [YYYY-MM-DD]

---

## Overview

[2-3 sentences: what the feature does and the user problem it solves.]

## User Story

As a [role], I want [capability], so that [benefit].

---

## Scope Boundaries

**In Scope:**
- [What IS included in this feature]

**Out of Scope:**
- [What is NOT included — defer to future features or Change Orders]

---

## Functional Requirements

Requirements use BDD-style phrasing for precision and testability.

**[REQ-001]**: [Descriptive Name]
WHEN [condition] THE SYSTEM SHALL [action/behavior].

**[REQ-002]**: [Descriptive Name]
WHEN [condition] THE SYSTEM SHALL [action/behavior].

### Requirement Levels

| ID | Requirement | Level | Status |
|----|-------------|-------|--------|
| REQ-001 | [Short description] | MUST | Pending |
| REQ-002 | [Short description] | MUST | Pending |
| REQ-003 | [Short description] | SHOULD | Pending |
| REQ-004 | [Short description] | MAY | Pending |

---

## Non-Functional Requirements

| ID | Requirement | Level |
|----|-------------|-------|
| NFR-001 | [e.g., Page load < 2s on 3G] | MUST |
| NFR-002 | [e.g., WCAG 2.1 AA compliant] | MUST |
| NFR-003 | [e.g., Offline read support] | SHOULD |

---

## Operational Constraints

[Delete this section if no deployment, hosting, rollout, or runtime constraint is contractual for acceptance.]

| Aspect | Constraint | Evidence / Notes |
|--------|------------|------------------|
| Hosting / Packaging | [e.g., Lambda container image, ECS service, mobile store release] | [Why this constraint matters to acceptance] |
| Rollout Model | [e.g., feature flag, stable alias + CodeDeploy, approved direct-deploy exception] | [What governs rollout] |
| Observability / Runtime | [e.g., Datadog extension pattern, structured logs only] | [What must be true at launch] |

---

## Error Handling

| Scenario | Message | Behavior |
|----------|---------|----------|
| [condition] | [user-facing message] | [system behavior — retry, fallback, etc.] |

---

## Edge Cases

- **[Case]:** [How to handle]
- **[Case]:** [How to handle]

---

## Business Rules

| Rule ID | Description | Example |
|---------|-------------|---------|
| BR-001 | [rule] | [concrete example] |

---

## Acceptance Criteria

```gherkin
Feature: [Feature Name]

  Background:
    Given [common preconditions]

  Scenario: [Happy Path]
    Given [precondition]
    When [action]
    Then [expected result]
    And [additional assertion]

  Scenario: [Edge Case]
    Given [precondition]
    When [action]
    Then [expected result]

  Scenario: [Error Case]
    Given [precondition]
    When [invalid action]
    Then [error handling behavior]
```

---

## Analytics

[Delete this section if the feature has no analytics/telemetry events.]

| Event | Trigger | Properties |
|-------|---------|------------|
| [event_name] | [What triggers it] | [Key-value pairs] |

---

## Rollout Strategy

[Delete this section only if the feature has no staged rollout, deployment-control, or kill-switch behavior to document.]

| Aspect | Value |
|--------|-------|
| Rollout Mechanism | [e.g., Feature flag, stable alias + CodeDeploy, direct deploy exception] |
| Flag Name / Deployment Target | [e.g., `feature-[name]-[ticket]`, `live` alias] |
| Default State | [e.g., Off, AllAtOnce in dev, Canary in prod] |
| Rollout Plan | [e.g., 10% → 50% → 100%, dev → stage → prod] |
| Kill Switch / Recovery Path | [Conditions that trigger immediate rollback, disablement, or fix-forward] |
| Cleanup / Follow-Up | [e.g., Remove flag within 2 sprints, retire temporary exception] |

---

## Dependencies

| Feature / System | Direction | Notes |
|-----------------|-----------|-------|
| [FEAT-YYY or external system] | [Depends on / Blocks] | [description] |

---

## Sign-Off

| Role | Name | Date | Status |
|------|------|------|--------|
| Product | [Name] | [Date] | Pending |
| Tech Lead | [Name] | [Date] | Pending |
| QA | [Name] | [Date] | Pending |

---

## Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1.0 | [Date] | [Author] | Initial draft |
