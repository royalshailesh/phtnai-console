"""
Core orchestration components for PHTN.AI Super-Agent Framework

This package provides enterprise-grade components for multi-agent orchestration:

- **pii_sanitizer**: GDPR/PII-compliant data sanitization for observability
- **agent_observability**: Enterprise observability with GenAI semantic conventions
- **otel_instrumentation**: OpenTelemetry instrumentation with GDPR-safe attributes
- **observability**: Prometheus-compatible metrics collection
- **config_loader**: Schema-driven configuration from PHTN-SCHEMA.json
- **workflow_builder_v2**: LangGraph workflow builder with parallel execution
- **orchestration_controller**: Kill switch, degradation, and step budget control
- **governance_enforcer**: Schema-driven runtime policy/guardrail enforcement (v16)

GDPR Compliance Features:
- All observability data is PII-free by design
- Only logs data structure (keys), never values
- Error messages sanitized (type only, not content)
- GenAI metadata extraction without prompt/completion content
- Audit trail support for GDPR Article 30

Note: Imports are done lazily to avoid circular dependencies.
Use: from core.pii_sanitizer import get_pii_sanitizer
"""

# Lazy imports - do not import at module level to avoid circular dependencies
# Import modules directly when needed:
#   from core.pii_sanitizer import get_pii_sanitizer
#   from core.agent_observability import get_agent_observability_collector
#   from core.otel_instrumentation import get_otel
#   from core.observability import get_metrics_collector
#   from core.governance_enforcer import GovernanceEnforcer, GovernanceViolation, EnforcementResult
