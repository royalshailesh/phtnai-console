"""
PHTN.AI Super-Agent Framework - Input/Output Schema Validation

Validates agent inputs and outputs against JSON Schema definitions
from PHTN-SCHEMA.json to prevent garbage-in-garbage-out scenarios.

Uses:
- subAgents[].inputSchema: Validate data before sending to agent
- subAgents[].outputSchema: Validate data received from agent

Features:
- JSON Schema validation using jsonschema library
- Automatic type coercion where safe
- Detailed validation error reporting
- Schema drift detection
- Validation metrics for monitoring

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json

logger = logging.getLogger(__name__)

# Try to import jsonschema, fallback to basic validation if not available
try:
    import jsonschema
    from jsonschema import Draft7Validator, ValidationError, SchemaError
    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False
    logger.warning(
        "⚠️  jsonschema not installed. Schema validation will be limited. "
        "Install with: pip install jsonschema"
    )


class ValidationSeverity(Enum):
    """Severity level of validation issues."""
    ERROR = "error"           # Validation failed, cannot proceed
    WARNING = "warning"       # Validation issue but can proceed
    INFO = "info"             # Minor issue, informational


@dataclass
class ValidationIssue:
    """Represents a single validation issue."""
    severity: ValidationSeverity
    path: str                 # JSON path to the issue (e.g., "$.data.items[0].name")
    message: str
    expected: Optional[str] = None
    actual: Optional[str] = None
    schema_rule: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity.value,
            "path": self.path,
            "message": self.message,
            "expected": self.expected,
            "actual": self.actual,
            "schema_rule": self.schema_rule
        }


@dataclass
class ValidationResult:
    """Result of a validation operation."""
    valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    validated_data: Optional[Dict[str, Any]] = None  # Coerced/cleaned data
    validation_time_ms: float = 0.0
    schema_version: Optional[str] = None
    
    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == ValidationSeverity.ERROR)
    
    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == ValidationSeverity.WARNING)
    
    @property
    def has_errors(self) -> bool:
        return self.error_count > 0
    
    @property
    def has_warnings(self) -> bool:
        return self.warning_count > 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "issues": [i.to_dict() for i in self.issues],
            "validation_time_ms": self.validation_time_ms,
            "schema_version": self.schema_version
        }
    
    def get_error_summary(self) -> str:
        """Get a summary of all errors."""
        errors = [i for i in self.issues if i.severity == ValidationSeverity.ERROR]
        if not errors:
            return "No errors"
        
        return "; ".join([f"{e.path}: {e.message}" for e in errors[:5]])


@dataclass
class ValidationMetrics:
    """Metrics for schema validation."""
    total_validations: int = 0
    successful_validations: int = 0
    failed_validations: int = 0
    total_errors: int = 0
    total_warnings: int = 0
    avg_validation_time_ms: float = 0.0
    
    # Per-agent metrics
    agent_metrics: Dict[str, Dict[str, int]] = field(default_factory=dict)
    
    # Schema drift detection
    schema_mismatches: int = 0
    unexpected_fields: List[str] = field(default_factory=list)
    missing_fields: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_validations": self.total_validations,
            "successful_validations": self.successful_validations,
            "failed_validations": self.failed_validations,
            "success_rate": self.successful_validations / max(self.total_validations, 1),
            "total_errors": self.total_errors,
            "total_warnings": self.total_warnings,
            "avg_validation_time_ms": self.avg_validation_time_ms,
            "schema_mismatches": self.schema_mismatches,
            "agent_metrics": self.agent_metrics
        }


class SchemaValidator:
    """
    Validates data against JSON Schema definitions from PHTN-SCHEMA.json.
    
    Supports:
    - Input validation before sending to sub-agents
    - Output validation after receiving from sub-agents
    - Type coercion for common mismatches
    - Schema drift detection
    """
    
    def __init__(
        self,
        strict_mode: bool = False,
        allow_additional_properties: bool = True,
        coerce_types: bool = True
    ):
        """
        Initialize the schema validator.
        
        Args:
            strict_mode: If True, treat warnings as errors
            allow_additional_properties: If True, allow extra fields not in schema
            coerce_types: If True, attempt safe type conversions
        """
        self.strict_mode = strict_mode
        self.allow_additional_properties = allow_additional_properties
        self.coerce_types = coerce_types
        self._metrics = ValidationMetrics()
        self._schema_cache: Dict[str, Any] = {}
        
        logger.info(
            f"SchemaValidator initialized "
            f"(strict: {strict_mode}, jsonschema: {JSONSCHEMA_AVAILABLE})"
        )
    
    def validate_input(
        self,
        agent_id: str,
        agent_name: str,
        input_data: Dict[str, Any],
        input_schema: Dict[str, Any]
    ) -> ValidationResult:
        """
        Validate input data before sending to an agent.
        
        Args:
            agent_id: Agent identifier
            agent_name: Agent name for logging
            input_data: Data to be sent to the agent
            input_schema: JSON Schema from subAgents[].inputSchema
            
        Returns:
            ValidationResult with validation status and any issues
        """
        return self._validate(
            agent_id=agent_id,
            agent_name=agent_name,
            data=input_data,
            schema=input_schema,
            direction="input"
        )
    
    def validate_output(
        self,
        agent_id: str,
        agent_name: str,
        output_data: Dict[str, Any],
        output_schema: Dict[str, Any]
    ) -> ValidationResult:
        """
        Validate output data received from an agent.
        
        Args:
            agent_id: Agent identifier
            agent_name: Agent name for logging
            output_data: Data received from the agent
            output_schema: JSON Schema from subAgents[].outputSchema
            
        Returns:
            ValidationResult with validation status and any issues
        """
        return self._validate(
            agent_id=agent_id,
            agent_name=agent_name,
            data=output_data,
            schema=output_schema,
            direction="output"
        )
    
    def _validate(
        self,
        agent_id: str,
        agent_name: str,
        data: Dict[str, Any],
        schema: Dict[str, Any],
        direction: str
    ) -> ValidationResult:
        """
        Core validation logic.
        """
        start_time = datetime.utcnow()
        issues: List[ValidationIssue] = []
        validated_data = data.copy() if data else {}
        
        # Track metrics
        self._metrics.total_validations += 1
        if agent_id not in self._metrics.agent_metrics:
            self._metrics.agent_metrics[agent_id] = {
                "input_validations": 0,
                "output_validations": 0,
                "input_errors": 0,
                "output_errors": 0
            }
        
        self._metrics.agent_metrics[agent_id][f"{direction}_validations"] += 1
        
        # Handle empty or missing schema
        if not schema:
            logger.debug(f"No {direction} schema defined for {agent_name}, skipping validation")
            return ValidationResult(
                valid=True,
                validated_data=validated_data,
                validation_time_ms=0.0
            )
        
        # Handle empty data
        if data is None:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                path="$",
                message=f"{direction.title()} data is None",
                expected="object",
                actual="null"
            ))
            return self._finalize_result(issues, None, start_time, agent_id, direction)
        
        # Coerce types if enabled
        if self.coerce_types:
            validated_data = self._coerce_types(validated_data, schema)
        
        # Use jsonschema if available
        if JSONSCHEMA_AVAILABLE:
            issues.extend(self._validate_with_jsonschema(validated_data, schema, agent_name))
        else:
            issues.extend(self._validate_basic(validated_data, schema))
        
        # Check for schema drift (unexpected/missing fields)
        drift_issues = self._detect_schema_drift(validated_data, schema, direction)
        issues.extend(drift_issues)
        
        return self._finalize_result(issues, validated_data, start_time, agent_id, direction)
    
    def _validate_with_jsonschema(
        self,
        data: Dict[str, Any],
        schema: Dict[str, Any],
        agent_name: str
    ) -> List[ValidationIssue]:
        """Validate using jsonschema library."""
        issues = []
        
        try:
            # Create validator
            validator = Draft7Validator(schema)
            
            # Collect all validation errors
            errors = list(validator.iter_errors(data))
            
            for error in errors:
                path = self._format_json_path(error.absolute_path)
                
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    path=path,
                    message=error.message,
                    expected=str(error.schema.get("type", "unknown")),
                    actual=str(type(error.instance).__name__),
                    schema_rule=error.validator
                ))
            
            if errors:
                logger.warning(
                    f"⚠️  Schema validation failed for {agent_name}: "
                    f"{len(errors)} error(s)"
                )
                for error in errors[:3]:  # Log first 3 errors
                    logger.warning(f"   - {error.message}")
            else:
                logger.debug(f"✅ Schema validation passed for {agent_name}")
                
        except SchemaError as e:
            logger.error(f"❌ Invalid schema for {agent_name}: {str(e)}")
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                path="$schema",
                message=f"Invalid schema definition: {str(e)}",
                schema_rule="schema_error"
            ))
        except Exception as e:
            logger.error(f"❌ Schema validation error for {agent_name}: {str(e)}")
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                path="$",
                message=f"Validation error: {str(e)}",
                schema_rule="validation_error"
            ))
        
        return issues
    
    def _validate_basic(
        self,
        data: Dict[str, Any],
        schema: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Basic validation without jsonschema library."""
        issues = []
        
        schema_type = schema.get("type", "object")
        
        # Type check
        if schema_type == "object" and not isinstance(data, dict):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                path="$",
                message=f"Expected object, got {type(data).__name__}",
                expected="object",
                actual=type(data).__name__
            ))
            return issues
        
        # Check required fields
        required = schema.get("required", [])
        properties = schema.get("properties", {})
        
        for field in required:
            if field not in data:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    path=f"$.{field}",
                    message=f"Missing required field: {field}",
                    expected="present",
                    actual="missing",
                    schema_rule="required"
                ))
        
        # Check property types
        for prop_name, prop_schema in properties.items():
            if prop_name in data:
                prop_issues = self._validate_property(
                    data[prop_name],
                    prop_schema,
                    f"$.{prop_name}"
                )
                issues.extend(prop_issues)
        
        return issues
    
    def _validate_property(
        self,
        value: Any,
        prop_schema: Dict[str, Any],
        path: str
    ) -> List[ValidationIssue]:
        """Validate a single property."""
        issues = []
        expected_type = prop_schema.get("type")
        
        if expected_type:
            type_map = {
                "string": str,
                "number": (int, float),
                "integer": int,
                "boolean": bool,
                "array": list,
                "object": dict
            }
            
            expected_python_type = type_map.get(expected_type)
            if expected_python_type and not isinstance(value, expected_python_type):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    path=path,
                    message=f"Expected {expected_type}, got {type(value).__name__}",
                    expected=expected_type,
                    actual=type(value).__name__,
                    schema_rule="type"
                ))
        
        return issues
    
    def _detect_schema_drift(
        self,
        data: Dict[str, Any],
        schema: Dict[str, Any],
        direction: str
    ) -> List[ValidationIssue]:
        """Detect schema drift - unexpected or missing fields."""
        issues = []
        
        properties = schema.get("properties", {})
        expected_fields = set(properties.keys())
        actual_fields = set(data.keys()) if isinstance(data, dict) else set()
        
        # Unexpected fields
        unexpected = actual_fields - expected_fields
        if unexpected and not self.allow_additional_properties:
            for field in unexpected:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    path=f"$.{field}",
                    message=f"Unexpected field in {direction}: {field}",
                    schema_rule="additionalProperties"
                ))
                
                if field not in self._metrics.unexpected_fields:
                    self._metrics.unexpected_fields.append(field)
                    self._metrics.schema_mismatches += 1
                    logger.warning(
                        f"🔍 Schema drift detected: unexpected field '{field}' in {direction}"
                    )
        
        # Track but don't error on additional fields when allowed
        if unexpected and self.allow_additional_properties:
            logger.debug(f"ℹ️  Additional fields in {direction}: {unexpected}")
        
        return issues
    
    def _coerce_types(
        self,
        data: Dict[str, Any],
        schema: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Attempt safe type coercion based on schema."""
        if not isinstance(data, dict):
            return data
        
        coerced = data.copy()
        properties = schema.get("properties", {})
        
        for prop_name, prop_schema in properties.items():
            if prop_name not in coerced:
                continue
            
            value = coerced[prop_name]
            expected_type = prop_schema.get("type")
            
            if expected_type and value is not None:
                try:
                    coerced[prop_name] = self._coerce_value(value, expected_type)
                except (ValueError, TypeError):
                    pass  # Keep original if coercion fails
        
        return coerced
    
    def _coerce_value(self, value: Any, expected_type: str) -> Any:
        """Coerce a single value to expected type."""
        if expected_type == "string":
            if isinstance(value, (dict, list)):
                return json.dumps(value)
            return str(value)
        
        elif expected_type == "number":
            if isinstance(value, str):
                return float(value)
            return float(value)
        
        elif expected_type == "integer":
            if isinstance(value, str):
                return int(float(value))
            return int(value)
        
        elif expected_type == "boolean":
            if isinstance(value, str):
                return value.lower() in ("true", "1", "yes")
            return bool(value)
        
        elif expected_type == "array":
            if isinstance(value, str):
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, list):
                        return parsed
                except json.JSONDecodeError:
                    return [value]
            return list(value) if not isinstance(value, list) else value
        
        return value
    
    def _format_json_path(self, path) -> str:
        """Format jsonschema path to JSON path string."""
        if not path:
            return "$"
        
        parts = ["$"]
        for part in path:
            if isinstance(part, int):
                parts.append(f"[{part}]")
            else:
                parts.append(f".{part}")
        
        return "".join(parts)
    
    def _finalize_result(
        self,
        issues: List[ValidationIssue],
        validated_data: Optional[Dict[str, Any]],
        start_time: datetime,
        agent_id: str,
        direction: str
    ) -> ValidationResult:
        """Finalize validation result with metrics."""
        end_time = datetime.utcnow()
        duration_ms = (end_time - start_time).total_seconds() * 1000
        
        # Count errors
        error_count = sum(1 for i in issues if i.severity == ValidationSeverity.ERROR)
        warning_count = sum(1 for i in issues if i.severity == ValidationSeverity.WARNING)
        
        # In strict mode, warnings are errors
        if self.strict_mode:
            error_count += warning_count
        
        valid = error_count == 0
        
        # Update metrics
        self._metrics.total_errors += error_count
        self._metrics.total_warnings += warning_count
        
        if valid:
            self._metrics.successful_validations += 1
        else:
            self._metrics.failed_validations += 1
            self._metrics.agent_metrics[agent_id][f"{direction}_errors"] += 1
        
        # Update average validation time
        total = self._metrics.total_validations
        prev_avg = self._metrics.avg_validation_time_ms
        self._metrics.avg_validation_time_ms = (
            (prev_avg * (total - 1) + duration_ms) / total
        )
        
        return ValidationResult(
            valid=valid,
            issues=issues,
            validated_data=validated_data,
            validation_time_ms=duration_ms
        )
    
    def get_metrics(self) -> ValidationMetrics:
        """Get validation metrics."""
        return self._metrics
    
    def reset_metrics(self):
        """Reset all metrics."""
        self._metrics = ValidationMetrics()


# =============================================================================
# Convenience Functions
# =============================================================================

_global_validator: Optional[SchemaValidator] = None


def init_schema_validator(
    strict_mode: bool = False,
    allow_additional_properties: bool = True,
    coerce_types: bool = True
) -> SchemaValidator:
    """Initialize the global schema validator."""
    global _global_validator
    _global_validator = SchemaValidator(
        strict_mode=strict_mode,
        allow_additional_properties=allow_additional_properties,
        coerce_types=coerce_types
    )
    return _global_validator


def get_schema_validator() -> SchemaValidator:
    """Get the global schema validator."""
    global _global_validator
    if _global_validator is None:
        _global_validator = SchemaValidator()
    return _global_validator


def validate_agent_input(
    agent_id: str,
    agent_name: str,
    input_data: Dict[str, Any],
    input_schema: Dict[str, Any]
) -> ValidationResult:
    """Convenience function to validate agent input."""
    validator = get_schema_validator()
    return validator.validate_input(agent_id, agent_name, input_data, input_schema)


def validate_agent_output(
    agent_id: str,
    agent_name: str,
    output_data: Dict[str, Any],
    output_schema: Dict[str, Any]
) -> ValidationResult:
    """Convenience function to validate agent output."""
    validator = get_schema_validator()
    return validator.validate_output(agent_id, agent_name, output_data, output_schema)

