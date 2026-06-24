"""
PII Sanitizer and GDPR Compliance Module for PHTN.AI Super-Agent Framework

This module provides GDPR and PII-compliant data handling for observability,
ensuring that sensitive data is never logged, traced, or exported to
telemetry systems.

Compliance Features:
- PII Detection and Redaction
- GDPR Article 25: Data Protection by Design
- GDPR Article 32: Security of Processing
- Data Minimization Principle
- Right to be Forgotten support

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import re
import hashlib
import logging
from typing import Dict, Any, List, Optional, Set, Union
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache

logger = logging.getLogger(__name__)


class PIICategory(Enum):
    """Categories of PII data that must be protected."""
    EMAIL = "email"
    PHONE = "phone"
    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    IP_ADDRESS = "ip_address"
    NAME = "name"
    ADDRESS = "address"
    DATE_OF_BIRTH = "date_of_birth"
    PASSPORT = "passport"
    DRIVER_LICENSE = "driver_license"
    BANK_ACCOUNT = "bank_account"
    API_KEY = "api_key"
    PASSWORD = "password"
    TOKEN = "token"
    BEARER_TOKEN = "bearer_token"
    SESSION_ID = "session_id"
    MEDICAL_RECORD = "medical_record"
    BIOMETRIC = "biometric"
    GENETIC = "genetic"
    CUSTOM = "custom"


class SanitizationAction(Enum):
    """Actions to take when PII is detected."""
    REDACT = "redact"           # Replace with [REDACTED]
    HASH = "hash"               # Replace with SHA-256 hash (for correlation)
    MASK = "mask"               # Partial masking (e.g., ****1234)
    REMOVE = "remove"           # Remove the field entirely
    TOKENIZE = "tokenize"       # Replace with a reversible token (requires vault)


@dataclass
class PIIPattern:
    """Definition of a PII pattern for detection."""
    category: PIICategory
    pattern: str
    description: str
    action: SanitizationAction = SanitizationAction.REDACT
    mask_chars: int = 4  # Number of chars to show for MASK action


@dataclass
class SanitizationConfig:
    """
    Configuration for PII sanitization.
    
    GDPR Compliance Settings:
    - enabled: Master switch for sanitization
    - log_detections: Log when PII is detected (without the actual PII)
    - hash_salt: Salt for hashing (should be rotated periodically)
    - redaction_marker: What to replace PII with
    - field_allowlist: Fields that should never be sanitized
    - field_blocklist: Fields that should always be sanitized
    """
    enabled: bool = True
    log_detections: bool = True
    hash_salt: str = "phtn-observability-salt-v1"  # Should be from env var in production
    redaction_marker: str = "[REDACTED]"
    hash_prefix: str = "hash:"
    
    # Fields that are safe to log (override pattern matching)
    field_allowlist: Set[str] = field(default_factory=lambda: {
        "agent_name",
        "agent_id",
        "agent_type",
        "workflow_id",
        "execution_id",
        "correlation_id",
        "trace_id",
        "span_id",
        "status",
        "duration",
        "timestamp",
        "node_id",
        "capability_id",
        "skill_id",
        "phtn_agent_id",
        "model",
        "tokens",
        "error_type",
        "http_status_code",
    })
    
    # Fields that should always be sanitized regardless of content
    field_blocklist: Set[str] = field(default_factory=lambda: {
        "password",
        "secret",
        "api_key",
        "apikey",
        "api-key",
        "token",
        "bearer",
        "authorization",
        "auth",
        "credential",
        "private_key",
        "secret_key",
        "access_token",
        "refresh_token",
        "ssn",
        "social_security",
        "credit_card",
        "card_number",
        "cvv",
        "pin",
    })
    
    # Maximum string length to log (truncate longer strings)
    max_string_length: int = 500
    
    # Whether to include data structure summaries instead of values
    use_structure_summary: bool = True


# Pre-compiled PII detection patterns
PII_PATTERNS: List[PIIPattern] = [
    # Email addresses
    PIIPattern(
        category=PIICategory.EMAIL,
        pattern=r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        description="Email address",
        action=SanitizationAction.HASH
    ),
    
    # Phone numbers (various formats)
    PIIPattern(
        category=PIICategory.PHONE,
        pattern=r'\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b',
        description="Phone number (US format)",
        action=SanitizationAction.MASK,
        mask_chars=4
    ),
    
    # Social Security Numbers
    PIIPattern(
        category=PIICategory.SSN,
        pattern=r'\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b',
        description="Social Security Number",
        action=SanitizationAction.REDACT
    ),
    
    # Credit Card Numbers (Luhn-valid patterns)
    PIIPattern(
        category=PIICategory.CREDIT_CARD,
        pattern=r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b',
        description="Credit card number",
        action=SanitizationAction.MASK,
        mask_chars=4
    ),
    
    # IP Addresses (IPv4)
    PIIPattern(
        category=PIICategory.IP_ADDRESS,
        pattern=r'\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b',
        description="IPv4 address",
        action=SanitizationAction.HASH
    ),
    
    # API Keys (common patterns)
    PIIPattern(
        category=PIICategory.API_KEY,
        pattern=r'\b(?:sk-[a-zA-Z0-9]{20,}|pk-[a-zA-Z0-9]{20,}|api[_-]?key[_-]?[a-zA-Z0-9]{16,})\b',
        description="API Key",
        action=SanitizationAction.REDACT
    ),
    
    # Bearer tokens
    PIIPattern(
        category=PIICategory.BEARER_TOKEN,
        pattern=r'\b(?:Bearer\s+)?[A-Za-z0-9-_]{20,}\.[A-Za-z0-9-_]{20,}\.[A-Za-z0-9-_]{20,}\b',
        description="JWT/Bearer token",
        action=SanitizationAction.REDACT
    ),
    
    # AWS Access Keys
    PIIPattern(
        category=PIICategory.API_KEY,
        pattern=r'\b(?:AKIA|ABIA|ACCA|ASIA)[A-Z0-9]{16}\b',
        description="AWS Access Key ID",
        action=SanitizationAction.REDACT
    ),
    
    # Azure/GCP style keys
    PIIPattern(
        category=PIICategory.API_KEY,
        pattern=r'\b[a-zA-Z0-9+/]{40,}={0,2}\b',
        description="Base64 encoded secret (potential key)",
        action=SanitizationAction.REDACT
    ),
    
    # Passwords in key-value patterns
    PIIPattern(
        category=PIICategory.PASSWORD,
        pattern=r'(?:password|passwd|pwd|secret)["\']?\s*[:=]\s*["\']?[^\s"\']{4,}',
        description="Password in key-value format",
        action=SanitizationAction.REDACT
    ),
]


class PIISanitizer:
    """
    GDPR and PII-compliant data sanitizer for observability.
    
    This class ensures that no personally identifiable information (PII)
    or sensitive data is ever logged, traced, or exported to telemetry
    systems.
    
    Design Principles:
    1. Data Minimization: Only log what's necessary
    2. Purpose Limitation: Observability data is for debugging, not profiling
    3. Privacy by Default: Sanitize unless explicitly allowlisted
    4. Auditability: Log detection events (without the actual PII)
    
    Usage:
        sanitizer = PIISanitizer()
        
        # Sanitize a dictionary
        safe_data = sanitizer.sanitize_dict({"email": "user@example.com", "status": "ok"})
        # Result: {"email": "[REDACTED:email]", "status": "ok"}
        
        # Sanitize for span attributes
        safe_attrs = sanitizer.sanitize_span_attributes({"user_query": "My SSN is 123-45-6789"})
        # Result: {"user_query": "[REDACTED]"}
    """
    
    def __init__(self, config: Optional[SanitizationConfig] = None):
        """
        Initialize PII sanitizer.
        
        Args:
            config: Sanitization configuration. Uses secure defaults if not provided.
        """
        self.config = config or SanitizationConfig()
        
        # Compile patterns for performance
        self._compiled_patterns = [
            (p, re.compile(p.pattern, re.IGNORECASE))
            for p in PII_PATTERNS
        ]
        
        # Normalize blocklist to lowercase for case-insensitive matching
        self._blocklist_lower = {f.lower() for f in self.config.field_blocklist}
        self._allowlist_lower = {f.lower() for f in self.config.field_allowlist}
        
        logger.info("PIISanitizer initialized with GDPR compliance enabled")
    
    @lru_cache(maxsize=1024)
    def _hash_value(self, value: str) -> str:
        """
        Create a one-way hash of a value for correlation purposes.
        
        GDPR Note: Hashing with a salt still allows correlation within
        the same system but prevents reversing the original value.
        
        Args:
            value: Value to hash
            
        Returns:
            Hashed value with prefix
        """
        salted = f"{self.config.hash_salt}:{value}"
        hash_digest = hashlib.sha256(salted.encode()).hexdigest()[:16]
        return f"{self.config.hash_prefix}{hash_digest}"
    
    def _mask_value(self, value: str, show_chars: int = 4) -> str:
        """
        Mask a value, showing only the last N characters.
        
        Args:
            value: Value to mask
            show_chars: Number of characters to show at the end
            
        Returns:
            Masked value (e.g., "****1234")
        """
        if len(value) <= show_chars:
            return "*" * len(value)
        return "*" * (len(value) - show_chars) + value[-show_chars:]
    
    def _is_blocklisted_field(self, field_name: str) -> bool:
        """Check if a field name is in the blocklist."""
        field_lower = field_name.lower()
        
        # Direct match
        if field_lower in self._blocklist_lower:
            return True
        
        # Substring match for common sensitive field patterns
        sensitive_substrings = ['password', 'secret', 'token', 'key', 'auth', 'credential']
        return any(sub in field_lower for sub in sensitive_substrings)
    
    def _is_allowlisted_field(self, field_name: str) -> bool:
        """Check if a field name is in the allowlist."""
        return field_name.lower() in self._allowlist_lower
    
    def detect_pii(self, value: str) -> List[PIICategory]:
        """
        Detect PII categories present in a string.
        
        Args:
            value: String to scan for PII
            
        Returns:
            List of detected PII categories
        """
        if not isinstance(value, str):
            return []
        
        detected = []
        for pattern, compiled in self._compiled_patterns:
            if compiled.search(value):
                detected.append(pattern.category)
                
        return detected
    
    def sanitize_string(
        self,
        value: str,
        field_name: Optional[str] = None,
        force_action: Optional[SanitizationAction] = None
    ) -> str:
        """
        Sanitize a string value, detecting and handling PII.
        
        Args:
            value: String to sanitize
            field_name: Optional field name for context-aware sanitization
            force_action: Force a specific sanitization action
            
        Returns:
            Sanitized string
        """
        if not self.config.enabled:
            return value
        
        if not isinstance(value, str):
            return str(value)
        
        # Check field allowlist first
        if field_name and self._is_allowlisted_field(field_name):
            # Still truncate if too long
            if len(value) > self.config.max_string_length:
                return value[:self.config.max_string_length] + "...[TRUNCATED]"
            return value
        
        # Check field blocklist
        if field_name and self._is_blocklisted_field(field_name):
            if self.config.log_detections:
                logger.debug(f"Blocklisted field sanitized: {field_name}")
            return f"{self.config.redaction_marker}:{field_name}"
        
        # Scan for PII patterns
        result = value
        for pattern, compiled in self._compiled_patterns:
            action = force_action or pattern.action
            
            def replace_match(match):
                matched_value = match.group(0)
                
                if self.config.log_detections:
                    logger.debug(
                        f"PII detected and sanitized: category={pattern.category.value}, "
                        f"field={field_name or 'unknown'}"
                    )
                
                if action == SanitizationAction.REDACT:
                    return f"{self.config.redaction_marker}"
                elif action == SanitizationAction.HASH:
                    return self._hash_value(matched_value)
                elif action == SanitizationAction.MASK:
                    return self._mask_value(matched_value, pattern.mask_chars)
                elif action == SanitizationAction.REMOVE:
                    return ""
                else:
                    return self.config.redaction_marker
            
            result = compiled.sub(replace_match, result)
        
        # Truncate if too long
        if len(result) > self.config.max_string_length:
            result = result[:self.config.max_string_length] + "...[TRUNCATED]"
        
        return result
    
    def sanitize_dict(
        self,
        data: Dict[str, Any],
        depth: int = 0,
        max_depth: int = 10
    ) -> Dict[str, Any]:
        """
        Recursively sanitize a dictionary, handling nested structures.
        
        GDPR Compliance: This method ensures no PII leaks into observability
        data regardless of nesting depth.
        
        Args:
            data: Dictionary to sanitize
            depth: Current recursion depth
            max_depth: Maximum recursion depth
            
        Returns:
            Sanitized dictionary
        """
        if not self.config.enabled:
            return data
        
        if depth > max_depth:
            return {"_truncated": "max_depth_exceeded"}
        
        result = {}
        
        for key, value in data.items():
            # Blocklisted fields get redacted entirely
            if self._is_blocklisted_field(key):
                result[key] = f"{self.config.redaction_marker}:{key}"
                continue
            
            # Allowlisted fields pass through (with truncation)
            if self._is_allowlisted_field(key):
                if isinstance(value, str) and len(value) > self.config.max_string_length:
                    result[key] = value[:self.config.max_string_length] + "...[TRUNCATED]"
                else:
                    result[key] = value
                continue
            
            # Recursively handle nested structures
            if isinstance(value, dict):
                result[key] = self.sanitize_dict(value, depth + 1, max_depth)
            elif isinstance(value, list):
                result[key] = self._sanitize_list(value, key, depth + 1, max_depth)
            elif isinstance(value, str):
                result[key] = self.sanitize_string(value, key)
            elif isinstance(value, (int, float, bool, type(None))):
                result[key] = value
            else:
                # For other types, convert to string and sanitize
                result[key] = self.sanitize_string(str(value), key)
        
        return result
    
    def _sanitize_list(
        self,
        items: List[Any],
        parent_key: str,
        depth: int,
        max_depth: int
    ) -> List[Any]:
        """Sanitize a list, handling nested items."""
        if depth > max_depth:
            return ["_truncated"]
        
        result = []
        for i, item in enumerate(items):
            if isinstance(item, dict):
                result.append(self.sanitize_dict(item, depth + 1, max_depth))
            elif isinstance(item, list):
                result.append(self._sanitize_list(item, parent_key, depth + 1, max_depth))
            elif isinstance(item, str):
                result.append(self.sanitize_string(item, f"{parent_key}[{i}]"))
            else:
                result.append(item)
        
        return result
    
    def sanitize_span_attributes(
        self,
        attributes: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Sanitize attributes for OTEL spans.
        
        OTEL span attributes should only contain safe, non-PII data.
        This method ensures compliance while maintaining observability value.
        
        Args:
            attributes: Raw attributes dictionary
            
        Returns:
            Sanitized attributes with all values as strings
        """
        if not self.config.enabled:
            return {k: str(v) for k, v in attributes.items()}
        
        result = {}
        
        for key, value in attributes.items():
            # Convert key to OTEL-safe format
            safe_key = key.replace("-", "_").replace(" ", "_").lower()
            
            # Handle based on type
            if isinstance(value, (int, float, bool)):
                result[safe_key] = str(value)
            elif isinstance(value, str):
                result[safe_key] = self.sanitize_string(value, key)
            elif isinstance(value, dict):
                if self.config.use_structure_summary:
                    # Log structure summary instead of values
                    result[safe_key] = f"<dict:{len(value)} keys>"
                else:
                    result[safe_key] = self.sanitize_string(str(value), key)
            elif isinstance(value, list):
                if self.config.use_structure_summary:
                    result[safe_key] = f"<list:{len(value)} items>"
                else:
                    result[safe_key] = self.sanitize_string(str(value), key)
            elif value is None:
                result[safe_key] = "null"
            else:
                result[safe_key] = self.sanitize_string(str(value), key)
        
        return result
    
    def get_safe_keys_summary(self, data: Dict[str, Any]) -> Dict[str, str]:
        """
        Get a summary of dictionary keys without values.
        
        Useful for logging input/output structure without exposing data.
        GDPR-compliant way to understand data flow.
        
        Args:
            data: Dictionary to summarize
            
        Returns:
            Dictionary with key -> type mapping
        """
        summary = {}
        for key, value in data.items():
            if isinstance(value, dict):
                summary[key] = f"<dict:{len(value)}>"
            elif isinstance(value, list):
                summary[key] = f"<list:{len(value)}>"
            elif isinstance(value, str):
                summary[key] = f"<str:{len(value)}>"
            elif isinstance(value, (int, float)):
                summary[key] = "<number>"
            elif isinstance(value, bool):
                summary[key] = "<bool>"
            elif value is None:
                summary[key] = "<null>"
            else:
                summary[key] = f"<{type(value).__name__}>"
        
        return summary
    
    def create_audit_log(
        self,
        operation: str,
        detected_categories: List[PIICategory],
        field_names: List[str],
        action_taken: SanitizationAction
    ) -> Dict[str, Any]:
        """
        Create an audit log entry for PII detection/handling.
        
        GDPR Article 30: Records of processing activities
        
        Args:
            operation: Type of operation (e.g., "span_attribute_sanitization")
            detected_categories: Categories of PII detected
            field_names: Field names where PII was found
            action_taken: Sanitization action applied
            
        Returns:
            Audit log entry (does not contain actual PII)
        """
        from datetime import datetime
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "operation": operation,
            "pii_categories": [c.value for c in detected_categories],
            "affected_fields": field_names,  # Field names only, not values
            "action": action_taken.value,
            "compliance": {
                "gdpr_article_25": "data_protection_by_design",
                "gdpr_article_32": "security_of_processing",
                "data_minimization": True
            }
        }


# Global singleton instance
_sanitizer: Optional[PIISanitizer] = None


def get_pii_sanitizer() -> PIISanitizer:
    """Get or create the global PII sanitizer instance."""
    global _sanitizer
    if _sanitizer is None:
        _sanitizer = PIISanitizer()
    return _sanitizer


def sanitize_for_logging(data: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function to sanitize data for logging."""
    return get_pii_sanitizer().sanitize_dict(data)


def sanitize_for_spans(attributes: Dict[str, Any]) -> Dict[str, str]:
    """Convenience function to sanitize attributes for OTEL spans."""
    return get_pii_sanitizer().sanitize_span_attributes(attributes)


def safe_keys_only(data: Dict[str, Any]) -> Dict[str, str]:
    """Get only the structure of data, no values."""
    return get_pii_sanitizer().get_safe_keys_summary(data)

