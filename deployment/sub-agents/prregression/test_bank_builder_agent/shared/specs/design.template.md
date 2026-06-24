# [Feature Name] - Design

**Requirements:** [Link to requirements.md]
**Tech Lead:** [Name]
**Version:** 0.1.0
**Last Updated:** [YYYY-MM-DD]

---

## Architecture Overview

[High-level description of the approach. How does this feature fit into the existing system?]

```
[ASCII diagram showing system context, data flow, or component relationships]
```

---

## Deployment / Runtime Decisions

[Delete this section if the feature has no deployment-sensitive runtime decisions.]

| Aspect | Decision | Notes |
|--------|----------|-------|
| Packaging Mode | [e.g., Lambda container image, zip exception, web artifact] | [Why this packaging/runtime path was chosen] |
| Runtime Artifact Owner | [e.g., Terraform shape + CI image promotion] | [Who owns artifact creation vs promotion] |
| Rollout Mechanism | [e.g., Feature flag, stable alias + CodeDeploy, direct deploy exception] | [How release progression is controlled] |
| Deployment Alias / Target | [e.g., `live`, N/A] | [Stable promotion target, if applicable] |
| Observability Runtime Pattern | [e.g., Datadog extension + wrapper, structured stdout only] | [How runtime telemetry is produced] |
| Rollback / Recovery Path | [e.g., disable flag, CodeDeploy rollback, fix-forward] | [Expected recovery model] |
| Exception Record | [Standard pattern / feature `design.md` exception] | [Document any approved deviation here] |

---

## Component Structure

```
[Directory tree showing new/modified files]
lib/
├── feature_name/
│   ├── data/
│   │   ├── repositories/
│   │   └── models/
│   ├── domain/
│   │   ├── entities/
│   │   └── usecases/
│   └── presentation/
│       ├── bloc/
│       ├── pages/
│       └── widgets/
```

| Component | Change Type | Description |
|-----------|-------------|-------------|
| [file/module] | Add | [what it does] |
| [file/module] | Modify | [what changes] |

---

## Data Model

[New models, schema changes, or data transformations.]

```
[Code snippet: class definitions, database schema, or JSON structure]
```

---

## State Management

[State classes, events, transitions — adapt to your stack's pattern (BLoC, Redux, Pinia, etc.).]

```
[Code snippet: state definitions and transitions]
```

---

## API Changes

[New endpoints, request/response schemas, or contract changes.]

| Endpoint | Method | Request | Response | Notes |
|----------|--------|---------|----------|-------|
| [path] | [GET/POST/etc] | [schema] | [schema] | [notes] |

---

## Integrations

| System | Direction | Contract | Error Handling |
|--------|-----------|----------|----------------|
| [system] | [Inbound/Outbound] | [API/Event/SDK] | [retry/fallback/circuit breaker] |

---

## Security Considerations

[Delete this section if no security-relevant behavior.]

[Authentication, authorization, input validation, PII handling. Reference relevant SEC-* requirements.]

---

## Performance Considerations

[Delete this section if no specific performance constraints.]

| Concern | Approach |
|---------|----------|
| [e.g., Large list rendering] | [e.g., Virtualized list with pagination] |
| [e.g., Image loading] | [e.g., Cached with placeholder] |

---

## Accessibility

[Delete this section if no user-facing UI.]

| Element | Semantic | Label |
|---------|----------|-------|
| [component] | [role/type] | [accessible name] |

---

## Architecture Decisions

| Decision | Rationale | Alternatives Considered |
|----------|-----------|------------------------|
| [choice] | [why] | [what else was evaluated] |

---

## Testing Strategy

| Level | What to Test | Approach |
|-------|-------------|----------|
| Unit | [business logic, state management] | [framework/tools] |
| Widget / Component | [UI rendering, interactions] | [framework/tools] |
| Integration | [API calls, data flow] | [framework/tools] |
| E2E | [critical user journeys] | [framework/tools] |

---

## Rollback Strategy

[How to revert if something goes wrong. Reference the rollout mechanism and any documented feature `design.md` exception.]

---

## Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1.0 | [Date] | [Author] | Initial draft |
