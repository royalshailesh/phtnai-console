"""
Content Type Cost Tracking for PHTN.AI Super-Agent Framework

Provides cost estimation and tracking based on content types being processed.
Different content types have different processing costs:
- Text: Token-based pricing (GPT-4, Claude, etc.)
- Images: Per-image or resolution-based pricing
- Audio: Per-minute or per-second pricing
- Video: Per-minute with resolution multipliers
- PDF: Per-page pricing
- Artifacts: Storage costs

This module integrates with the existing budget_enforcer.py for enforcement.

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# =============================================================================
# Content Type Pricing Models
# =============================================================================

class PricingModel(str, Enum):
    """Pricing model types for different content."""
    TOKEN_BASED = "TOKEN_BASED"           # Per-token (text, JSON)
    PER_IMAGE = "PER_IMAGE"               # Per-image with resolution tiers
    PER_MINUTE = "PER_MINUTE"             # Per-minute (audio, video)
    PER_PAGE = "PER_PAGE"                 # Per-page (PDF, documents)
    PER_REQUEST = "PER_REQUEST"           # Flat per-request
    PER_BYTE = "PER_BYTE"                 # Per-byte (binary, artifacts)
    HYBRID = "HYBRID"                     # Combination of models


@dataclass
class ContentTypePricing:
    """
    Pricing configuration for a specific content type.
    
    Supports multiple pricing models and provider-specific rates.
    """
    content_type: str
    pricing_model: PricingModel
    
    # Token-based pricing (per 1000 tokens)
    input_cost_per_1k_tokens: float = 0.0
    output_cost_per_1k_tokens: float = 0.0
    
    # Image pricing
    cost_per_image_low_res: float = 0.0      # < 512x512
    cost_per_image_medium_res: float = 0.0   # 512-1024
    cost_per_image_high_res: float = 0.0     # > 1024
    cost_per_image_tile: float = 0.0         # Per 512x512 tile (GPT-4V style)
    
    # Audio/Video pricing (per minute)
    cost_per_minute: float = 0.0
    cost_per_second: float = 0.0
    
    # Document pricing
    cost_per_page: float = 0.0
    
    # Binary/Storage pricing (per MB)
    cost_per_mb: float = 0.0
    
    # Flat per-request cost
    base_cost_per_request: float = 0.0
    
    # Provider-specific multipliers
    provider_multipliers: Dict[str, float] = field(default_factory=dict)
    
    def get_provider_multiplier(self, provider: str) -> float:
        """Get cost multiplier for a specific provider."""
        return self.provider_multipliers.get(provider.lower(), 1.0)


# =============================================================================
# Default Pricing Configuration
# =============================================================================

# Default pricing for each content type (based on typical LLM/API pricing)
DEFAULT_CONTENT_TYPE_PRICING: Dict[str, ContentTypePricing] = {
    # Text/Structured (Token-based)
    "TEXT": ContentTypePricing(
        content_type="TEXT",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    "JSON_OBJECT": ContentTypePricing(
        content_type="JSON_OBJECT",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    "JSON_ARRAY": ContentTypePricing(
        content_type="JSON_ARRAY",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    "MARKDOWN": ContentTypePricing(
        content_type="MARKDOWN",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    "HTML": ContentTypePricing(
        content_type="HTML",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    
    # Images (Per-image with resolution tiers)
    "IMAGE": ContentTypePricing(
        content_type="IMAGE",
        pricing_model=PricingModel.PER_IMAGE,
        cost_per_image_low_res=0.00765,      # GPT-4V low detail
        cost_per_image_medium_res=0.01275,   # GPT-4V medium
        cost_per_image_high_res=0.01275,     # GPT-4V high detail base
        cost_per_image_tile=0.00765,         # Per 512x512 tile
        provider_multipliers={
            "openai": 1.0,
            "anthropic": 0.8,
            "google": 0.5
        }
    ),
    
    # Audio (Per-minute)
    "AUDIO": ContentTypePricing(
        content_type="AUDIO",
        pricing_model=PricingModel.PER_MINUTE,
        cost_per_minute=0.006,               # Whisper pricing
        cost_per_second=0.0001,
        provider_multipliers={
            "openai": 1.0,
            "google": 0.8,
            "azure": 0.9
        }
    ),
    
    # Video (Per-minute with higher cost)
    "VIDEO": ContentTypePricing(
        content_type="VIDEO",
        pricing_model=PricingModel.PER_MINUTE,
        cost_per_minute=0.05,                # Video processing is expensive
        cost_per_second=0.00083,
        provider_multipliers={
            "google": 1.0,
            "azure": 1.2
        }
    ),
    
    # PDF (Per-page)
    "PDF": ContentTypePricing(
        content_type="PDF",
        pricing_model=PricingModel.PER_PAGE,
        cost_per_page=0.01,                  # Document AI pricing
        provider_multipliers={
            "google": 1.0,
            "azure": 0.9,
            "aws": 0.85
        }
    ),
    
    # Binary/Artifacts (Per-MB storage)
    "BINARY_BLOB": ContentTypePricing(
        content_type="BINARY_BLOB",
        pricing_model=PricingModel.PER_BYTE,
        cost_per_mb=0.0001                   # Storage cost
    ),
    "ARTIFACT": ContentTypePricing(
        content_type="ARTIFACT",
        pricing_model=PricingModel.PER_BYTE,
        cost_per_mb=0.0001
    ),
    
    # Streaming (Token-based with small overhead)
    "SSE_EVENT": ContentTypePricing(
        content_type="SSE_EVENT",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002,
        base_cost_per_request=0.0001         # Small streaming overhead
    ),
    "STREAM_CHUNK": ContentTypePricing(
        content_type="STREAM_CHUNK",
        pricing_model=PricingModel.TOKEN_BASED,
        input_cost_per_1k_tokens=0.001,
        output_cost_per_1k_tokens=0.002
    ),
    
    # Special types
    "HUMAN_INPUT_REQUEST": ContentTypePricing(
        content_type="HUMAN_INPUT_REQUEST",
        pricing_model=PricingModel.PER_REQUEST,
        base_cost_per_request=0.0            # No cost for HITL requests
    ),
    "ERROR": ContentTypePricing(
        content_type="ERROR",
        pricing_model=PricingModel.PER_REQUEST,
        base_cost_per_request=0.0            # No cost for errors
    ),
}

# Model-specific pricing overrides
MODEL_PRICING_OVERRIDES: Dict[str, Dict[str, float]] = {
    # OpenAI GPT-4 Turbo
    "gpt-4-turbo": {
        "input_per_1k": 0.01,
        "output_per_1k": 0.03,
        "image_low": 0.00765,
        "image_high_tile": 0.00765
    },
    # OpenAI GPT-4o
    "gpt-4o": {
        "input_per_1k": 0.005,
        "output_per_1k": 0.015,
        "image_low": 0.00765,
        "image_high_tile": 0.00765
    },
    # OpenAI GPT-4o-mini
    "gpt-4o-mini": {
        "input_per_1k": 0.00015,
        "output_per_1k": 0.0006,
        "image_low": 0.001275,
        "image_high_tile": 0.001275
    },
    # Anthropic Claude 3 Opus
    "claude-3-opus": {
        "input_per_1k": 0.015,
        "output_per_1k": 0.075,
        "image_per_image": 0.024
    },
    # Anthropic Claude 3 Sonnet
    "claude-3-sonnet": {
        "input_per_1k": 0.003,
        "output_per_1k": 0.015,
        "image_per_image": 0.0048
    },
    # Anthropic Claude 3 Haiku
    "claude-3-haiku": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.00125,
        "image_per_image": 0.0004
    },
    # Google Gemini Pro
    "gemini-pro": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.0005,
        "image_per_image": 0.0025
    },
    # Google Gemini Pro Vision
    "gemini-pro-vision": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.0005,
        "image_per_image": 0.0025
    },
    # OpenAI Whisper
    "whisper": {
        "audio_per_minute": 0.006
    },
    # Default
    "default": {
        "input_per_1k": 0.001,
        "output_per_1k": 0.002
    }
}


# =============================================================================
# Cost Estimation Functions
# =============================================================================

@dataclass
class ContentCostEstimate:
    """
    Detailed cost estimate for content processing.
    """
    content_type: str
    pricing_model: str
    
    # Cost breakdown
    input_cost: float = 0.0
    output_cost: float = 0.0
    processing_cost: float = 0.0
    storage_cost: float = 0.0
    base_cost: float = 0.0
    
    # Totals
    total_cost: float = 0.0
    
    # Metadata
    tokens_input: int = 0
    tokens_output: int = 0
    image_count: int = 0
    audio_minutes: float = 0.0
    video_minutes: float = 0.0
    page_count: int = 0
    size_bytes: int = 0
    
    # Provider info
    provider: Optional[str] = None
    model: Optional[str] = None
    provider_multiplier: float = 1.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/OTEL."""
        return {
            "content_type": self.content_type,
            "pricing_model": self.pricing_model,
            "input_cost": round(self.input_cost, 6),
            "output_cost": round(self.output_cost, 6),
            "processing_cost": round(self.processing_cost, 6),
            "storage_cost": round(self.storage_cost, 6),
            "base_cost": round(self.base_cost, 6),
            "total_cost": round(self.total_cost, 6),
            "tokens_input": self.tokens_input,
            "tokens_output": self.tokens_output,
            "image_count": self.image_count,
            "audio_minutes": round(self.audio_minutes, 2),
            "video_minutes": round(self.video_minutes, 2),
            "page_count": self.page_count,
            "size_bytes": self.size_bytes,
            "provider": self.provider,
            "model": self.model,
            "provider_multiplier": self.provider_multiplier
        }


def estimate_text_cost(
    text: str,
    content_type: str = "TEXT",
    model: str = "default",
    is_input: bool = True
) -> ContentCostEstimate:
    """
    Estimate cost for text/token-based content.
    
    Args:
        text: The text content
        content_type: Content type (TEXT, JSON_OBJECT, etc.)
        model: Model name for pricing
        is_input: Whether this is input (True) or output (False)
        
    Returns:
        ContentCostEstimate with token-based pricing
    """
    # Estimate tokens (rough: ~4 chars per token)
    tokens = len(text) // 4 if text else 0
    
    # Get model pricing
    model_key = model.lower()
    model_pricing = MODEL_PRICING_OVERRIDES.get(model_key, MODEL_PRICING_OVERRIDES["default"])
    
    input_rate = model_pricing.get("input_per_1k", 0.001)
    output_rate = model_pricing.get("output_per_1k", 0.002)
    
    estimate = ContentCostEstimate(
        content_type=content_type,
        pricing_model=PricingModel.TOKEN_BASED.value,
        model=model
    )
    
    if is_input:
        estimate.tokens_input = tokens
        estimate.input_cost = (tokens / 1000) * input_rate
    else:
        estimate.tokens_output = tokens
        estimate.output_cost = (tokens / 1000) * output_rate
    
    estimate.total_cost = estimate.input_cost + estimate.output_cost
    
    return estimate


def estimate_image_cost(
    width: int = 512,
    height: int = 512,
    image_count: int = 1,
    model: str = "gpt-4o",
    detail: str = "auto"  # "low", "high", "auto"
) -> ContentCostEstimate:
    """
    Estimate cost for image processing.
    
    Uses OpenAI GPT-4V style pricing:
    - Low detail: Fixed cost per image
    - High detail: Base cost + cost per 512x512 tile
    
    Args:
        width: Image width in pixels
        height: Image height in pixels
        image_count: Number of images
        model: Model name for pricing
        detail: Detail level ("low", "high", "auto")
        
    Returns:
        ContentCostEstimate with image pricing
    """
    model_key = model.lower()
    model_pricing = MODEL_PRICING_OVERRIDES.get(model_key, MODEL_PRICING_OVERRIDES.get("gpt-4o", {}))
    
    estimate = ContentCostEstimate(
        content_type="IMAGE",
        pricing_model=PricingModel.PER_IMAGE.value,
        model=model,
        image_count=image_count
    )
    
    # Determine detail level
    if detail == "auto":
        # Auto: use high detail for images > 512x512
        detail = "high" if (width > 512 or height > 512) else "low"
    
    if detail == "low":
        # Low detail: fixed cost per image
        cost_per_image = model_pricing.get("image_low", 0.00765)
        estimate.processing_cost = cost_per_image * image_count
    else:
        # High detail: calculate tiles
        # Scale to fit within 2048x2048, then 768px on shortest side
        scale = min(2048 / max(width, height), 1.0)
        scaled_width = int(width * scale)
        scaled_height = int(height * scale)
        
        # Scale to 768px on shortest side
        if scaled_width < scaled_height:
            final_width = 768
            final_height = int(scaled_height * (768 / scaled_width))
        else:
            final_height = 768
            final_width = int(scaled_width * (768 / scaled_height))
        
        # Calculate 512x512 tiles
        tiles_x = (final_width + 511) // 512
        tiles_y = (final_height + 511) // 512
        total_tiles = tiles_x * tiles_y
        
        # Cost: base + tiles
        base_cost = model_pricing.get("image_low", 0.00765)
        tile_cost = model_pricing.get("image_high_tile", 0.00765)
        
        estimate.processing_cost = (base_cost + (tile_cost * total_tiles)) * image_count
    
    estimate.total_cost = estimate.processing_cost
    
    return estimate


def estimate_audio_cost(
    duration_seconds: float,
    model: str = "whisper"
) -> ContentCostEstimate:
    """
    Estimate cost for audio processing.
    
    Args:
        duration_seconds: Audio duration in seconds
        model: Model name for pricing
        
    Returns:
        ContentCostEstimate with audio pricing
    """
    model_key = model.lower()
    model_pricing = MODEL_PRICING_OVERRIDES.get(model_key, {})
    
    cost_per_minute = model_pricing.get("audio_per_minute", 0.006)
    duration_minutes = duration_seconds / 60
    
    estimate = ContentCostEstimate(
        content_type="AUDIO",
        pricing_model=PricingModel.PER_MINUTE.value,
        model=model,
        audio_minutes=duration_minutes
    )
    
    estimate.processing_cost = duration_minutes * cost_per_minute
    estimate.total_cost = estimate.processing_cost
    
    return estimate


def estimate_video_cost(
    duration_seconds: float,
    model: str = "default"
) -> ContentCostEstimate:
    """
    Estimate cost for video processing.
    
    Args:
        duration_seconds: Video duration in seconds
        model: Model name for pricing
        
    Returns:
        ContentCostEstimate with video pricing
    """
    pricing = DEFAULT_CONTENT_TYPE_PRICING.get("VIDEO")
    duration_minutes = duration_seconds / 60
    
    estimate = ContentCostEstimate(
        content_type="VIDEO",
        pricing_model=PricingModel.PER_MINUTE.value,
        model=model,
        video_minutes=duration_minutes
    )
    
    estimate.processing_cost = duration_minutes * pricing.cost_per_minute
    estimate.total_cost = estimate.processing_cost
    
    return estimate


def estimate_pdf_cost(
    page_count: int,
    model: str = "default"
) -> ContentCostEstimate:
    """
    Estimate cost for PDF processing.
    
    Args:
        page_count: Number of pages
        model: Model name for pricing
        
    Returns:
        ContentCostEstimate with PDF pricing
    """
    pricing = DEFAULT_CONTENT_TYPE_PRICING.get("PDF")
    
    estimate = ContentCostEstimate(
        content_type="PDF",
        pricing_model=PricingModel.PER_PAGE.value,
        model=model,
        page_count=page_count
    )
    
    estimate.processing_cost = page_count * pricing.cost_per_page
    estimate.total_cost = estimate.processing_cost
    
    return estimate


def estimate_storage_cost(
    size_bytes: int,
    content_type: str = "ARTIFACT"
) -> ContentCostEstimate:
    """
    Estimate storage cost for binary/artifact content.
    
    Args:
        size_bytes: Size in bytes
        content_type: Content type
        
    Returns:
        ContentCostEstimate with storage pricing
    """
    pricing = DEFAULT_CONTENT_TYPE_PRICING.get(content_type, DEFAULT_CONTENT_TYPE_PRICING.get("BINARY_BLOB"))
    size_mb = size_bytes / (1024 * 1024)
    
    estimate = ContentCostEstimate(
        content_type=content_type,
        pricing_model=PricingModel.PER_BYTE.value,
        size_bytes=size_bytes
    )
    
    estimate.storage_cost = size_mb * pricing.cost_per_mb
    estimate.total_cost = estimate.storage_cost
    
    return estimate


def estimate_multimodal_cost(
    multimodal_input: Any,  # MultimodalInput
    model: str = "gpt-4o"
) -> ContentCostEstimate:
    """
    Estimate total cost for multimodal input.
    
    Args:
        multimodal_input: MultimodalInput object
        model: Model name for pricing
        
    Returns:
        Combined ContentCostEstimate
    """
    total_estimate = ContentCostEstimate(
        content_type="MULTIMODAL",
        pricing_model=PricingModel.HYBRID.value,
        model=model
    )
    
    # Process each part
    for part in multimodal_input.parts:
        part_type = part.type.value if hasattr(part.type, 'value') else str(part.type)
        
        if part_type == "TEXT":
            text_data = part.data if isinstance(part.data, str) else str(part.data)
            text_estimate = estimate_text_cost(text_data, "TEXT", model, is_input=True)
            total_estimate.input_cost += text_estimate.input_cost
            total_estimate.tokens_input += text_estimate.tokens_input
            
        elif part_type == "IMAGE":
            # Estimate image dimensions from data size if not available
            if part.data:
                # Rough estimate: assume 1024x1024 for unknown images
                image_estimate = estimate_image_cost(1024, 1024, 1, model)
                total_estimate.processing_cost += image_estimate.processing_cost
                total_estimate.image_count += 1
                
        elif part_type == "AUDIO":
            # Estimate duration from data size (rough: 1MB ≈ 1 minute for MP3)
            if part.data:
                data_size = len(part.data) if isinstance(part.data, (str, bytes)) else 0
                estimated_minutes = data_size / (1024 * 1024)  # Very rough
                audio_estimate = estimate_audio_cost(estimated_minutes * 60, model)
                total_estimate.processing_cost += audio_estimate.processing_cost
                total_estimate.audio_minutes += estimated_minutes
                
        elif part_type == "VIDEO":
            # Estimate duration from data size
            if part.data:
                data_size = len(part.data) if isinstance(part.data, (str, bytes)) else 0
                estimated_minutes = data_size / (10 * 1024 * 1024)  # Very rough
                video_estimate = estimate_video_cost(estimated_minutes * 60, model)
                total_estimate.processing_cost += video_estimate.processing_cost
                total_estimate.video_minutes += estimated_minutes
                
        elif part_type == "JSON_OBJECT":
            import json
            json_text = json.dumps(part.data) if isinstance(part.data, dict) else str(part.data)
            json_estimate = estimate_text_cost(json_text, "JSON_OBJECT", model, is_input=True)
            total_estimate.input_cost += json_estimate.input_cost
            total_estimate.tokens_input += json_estimate.tokens_input
    
    total_estimate.total_cost = (
        total_estimate.input_cost +
        total_estimate.output_cost +
        total_estimate.processing_cost +
        total_estimate.storage_cost +
        total_estimate.base_cost
    )
    
    return total_estimate


def estimate_content_cost(
    content: Any,
    content_type: str,
    model: str = "default",
    is_input: bool = True,
    metadata: Dict[str, Any] = None
) -> ContentCostEstimate:
    """
    Universal cost estimation function for any content type.
    
    Args:
        content: The content data
        content_type: Content type string
        model: Model name for pricing
        is_input: Whether this is input or output
        metadata: Additional metadata (width, height, duration, pages, etc.)
        
    Returns:
        ContentCostEstimate
    """
    metadata = metadata or {}
    
    # Token-based types
    if content_type in ["TEXT", "JSON_OBJECT", "JSON_ARRAY", "MARKDOWN", "HTML", 
                        "CODE", "SCHEMA_INSTANCE", "TABLE"]:
        if isinstance(content, dict):
            import json
            text = json.dumps(content)
        elif isinstance(content, list):
            import json
            text = json.dumps(content)
        else:
            text = str(content) if content else ""
        return estimate_text_cost(text, content_type, model, is_input)
    
    # Image
    elif content_type == "IMAGE":
        width = metadata.get("width", 1024)
        height = metadata.get("height", 1024)
        count = metadata.get("count", 1)
        detail = metadata.get("detail", "auto")
        return estimate_image_cost(width, height, count, model, detail)
    
    # Audio
    elif content_type == "AUDIO":
        duration = metadata.get("duration_seconds", 60)
        return estimate_audio_cost(duration, model)
    
    # Video
    elif content_type == "VIDEO":
        duration = metadata.get("duration_seconds", 60)
        return estimate_video_cost(duration, model)
    
    # PDF
    elif content_type == "PDF":
        pages = metadata.get("page_count", 1)
        return estimate_pdf_cost(pages, model)
    
    # Binary/Artifacts
    elif content_type in ["BINARY_BLOB", "ARTIFACT", "ATTACHMENT", "FILE_REFERENCE"]:
        size = metadata.get("size_bytes", 0)
        if not size and content:
            if isinstance(content, bytes):
                size = len(content)
            elif isinstance(content, str):
                size = len(content.encode("utf-8"))
        return estimate_storage_cost(size, content_type)
    
    # Streaming (token-based)
    elif content_type in ["SSE_EVENT", "STREAM_CHUNK", "DELTA"]:
        if isinstance(content, dict):
            import json
            text = json.dumps(content)
        else:
            text = str(content) if content else ""
        return estimate_text_cost(text, content_type, model, is_input)
    
    # Special types (no cost)
    elif content_type in ["HUMAN_INPUT_REQUEST", "ERROR", "NULL", "BOOLEAN", "NUMBER"]:
        return ContentCostEstimate(
            content_type=content_type,
            pricing_model=PricingModel.PER_REQUEST.value,
            total_cost=0.0
        )
    
    # Default: token-based
    else:
        text = str(content) if content else ""
        return estimate_text_cost(text, content_type, model, is_input)


# =============================================================================
# Cost Tracker Class
# =============================================================================

@dataclass
class AgentCostSummary:
    """Cost summary for a single agent."""
    agent_id: str
    agent_name: str
    total_cost: float = 0.0
    input_cost: float = 0.0
    output_cost: float = 0.0
    processing_cost: float = 0.0
    storage_cost: float = 0.0
    call_count: int = 0
    content_type_costs: Dict[str, float] = field(default_factory=dict)
    model: Optional[str] = None


class ContentTypeCostTracker:
    """
    Tracks costs per content type across an orchestration.
    
    Provides:
    - Per-agent cost tracking
    - Per-content-type cost breakdown
    - Total orchestration cost
    - Cost alerts and warnings
    """
    
    def __init__(
        self,
        execution_id: str,
        workflow_id: str,
        budget_limit: float = None,
        warning_threshold: float = 0.8
    ):
        """
        Initialize cost tracker.
        
        Args:
            execution_id: Unique execution ID
            workflow_id: Workflow ID
            budget_limit: Optional cost limit for this execution
            warning_threshold: Percentage of budget to trigger warning
        """
        self.execution_id = execution_id
        self.workflow_id = workflow_id
        self.budget_limit = budget_limit
        self.warning_threshold = warning_threshold
        
        # Cost tracking
        self.total_cost: float = 0.0
        self.content_type_costs: Dict[str, float] = {}
        self.agent_costs: Dict[str, AgentCostSummary] = {}
        self.cost_history: List[ContentCostEstimate] = []
        
        # Metadata
        self.start_time = datetime.utcnow()
        self.warnings: List[str] = []
        
        logger.debug(f"💰 ContentTypeCostTracker initialized for {execution_id}")
    
    def record_cost(
        self,
        estimate: ContentCostEstimate,
        agent_id: str,
        agent_name: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Record a cost estimate.
        
        Args:
            estimate: The cost estimate
            agent_id: Agent ID
            agent_name: Agent name
            
        Returns:
            Tuple of (within_budget, warning_message)
        """
        # Update totals
        self.total_cost += estimate.total_cost
        
        # Update content type costs
        ct = estimate.content_type
        self.content_type_costs[ct] = self.content_type_costs.get(ct, 0.0) + estimate.total_cost
        
        # Update agent costs
        if agent_id not in self.agent_costs:
            self.agent_costs[agent_id] = AgentCostSummary(
                agent_id=agent_id,
                agent_name=agent_name
            )
        
        agent_summary = self.agent_costs[agent_id]
        agent_summary.total_cost += estimate.total_cost
        agent_summary.input_cost += estimate.input_cost
        agent_summary.output_cost += estimate.output_cost
        agent_summary.processing_cost += estimate.processing_cost
        agent_summary.storage_cost += estimate.storage_cost
        agent_summary.call_count += 1
        agent_summary.content_type_costs[ct] = agent_summary.content_type_costs.get(ct, 0.0) + estimate.total_cost
        if estimate.model:
            agent_summary.model = estimate.model
        
        # Add to history
        self.cost_history.append(estimate)
        
        # Check budget
        warning = None
        within_budget = True
        
        if self.budget_limit:
            usage_pct = self.total_cost / self.budget_limit
            
            if usage_pct >= 1.0:
                within_budget = False
                warning = f"Budget exceeded: ${self.total_cost:.4f} >= ${self.budget_limit:.4f}"
                self.warnings.append(warning)
                logger.error(f"💰 {warning}")
            elif usage_pct >= self.warning_threshold:
                warning = f"Budget warning: ${self.total_cost:.4f} ({usage_pct*100:.1f}% of ${self.budget_limit:.4f})"
                self.warnings.append(warning)
                logger.warning(f"💰 {warning}")
        
        logger.debug(
            f"💰 Cost recorded: {agent_name} - {ct} - ${estimate.total_cost:.6f} "
            f"(total: ${self.total_cost:.4f})"
        )
        
        return within_budget, warning
    
    def get_summary(self) -> Dict[str, Any]:
        """Get cost tracking summary."""
        return {
            "execution_id": self.execution_id,
            "workflow_id": self.workflow_id,
            "total_cost": round(self.total_cost, 6),
            "budget_limit": self.budget_limit,
            "budget_used_pct": round((self.total_cost / self.budget_limit * 100), 2) if self.budget_limit else None,
            "content_type_costs": {k: round(v, 6) for k, v in self.content_type_costs.items()},
            "agent_count": len(self.agent_costs),
            "call_count": sum(a.call_count for a in self.agent_costs.values()),
            "duration_seconds": (datetime.utcnow() - self.start_time).total_seconds(),
            "warnings": self.warnings
        }
    
    def get_agent_summary(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get cost summary for a specific agent."""
        if agent_id not in self.agent_costs:
            return None
        
        summary = self.agent_costs[agent_id]
        return {
            "agent_id": summary.agent_id,
            "agent_name": summary.agent_name,
            "total_cost": round(summary.total_cost, 6),
            "input_cost": round(summary.input_cost, 6),
            "output_cost": round(summary.output_cost, 6),
            "processing_cost": round(summary.processing_cost, 6),
            "storage_cost": round(summary.storage_cost, 6),
            "call_count": summary.call_count,
            "content_type_costs": {k: round(v, 6) for k, v in summary.content_type_costs.items()},
            "model": summary.model
        }
    
    def get_top_costs(self, n: int = 5) -> List[Dict[str, Any]]:
        """Get top N cost contributors."""
        sorted_agents = sorted(
            self.agent_costs.values(),
            key=lambda x: x.total_cost,
            reverse=True
        )
        
        return [
            {
                "agent_name": a.agent_name,
                "total_cost": round(a.total_cost, 6),
                "call_count": a.call_count,
                "primary_content_type": max(a.content_type_costs.items(), key=lambda x: x[1])[0] if a.content_type_costs else None
            }
            for a in sorted_agents[:n]
        ]


# =============================================================================
# OTEL Integration
# =============================================================================

def create_cost_otel_attributes(estimate: ContentCostEstimate) -> Dict[str, Any]:
    """
    Create OTEL span attributes for cost tracking.
    
    Args:
        estimate: Cost estimate
        
    Returns:
        Dictionary of OTEL attributes
    """
    attrs = {
        "phtn.cost.content_type": estimate.content_type,
        "phtn.cost.pricing_model": estimate.pricing_model,
        "phtn.cost.total_usd": estimate.total_cost,
    }
    
    if estimate.input_cost > 0:
        attrs["phtn.cost.input_usd"] = estimate.input_cost
    if estimate.output_cost > 0:
        attrs["phtn.cost.output_usd"] = estimate.output_cost
    if estimate.processing_cost > 0:
        attrs["phtn.cost.processing_usd"] = estimate.processing_cost
    if estimate.storage_cost > 0:
        attrs["phtn.cost.storage_usd"] = estimate.storage_cost
    
    if estimate.tokens_input > 0:
        attrs["phtn.cost.tokens_input"] = estimate.tokens_input
    if estimate.tokens_output > 0:
        attrs["phtn.cost.tokens_output"] = estimate.tokens_output
    if estimate.image_count > 0:
        attrs["phtn.cost.image_count"] = estimate.image_count
    if estimate.audio_minutes > 0:
        attrs["phtn.cost.audio_minutes"] = estimate.audio_minutes
    if estimate.video_minutes > 0:
        attrs["phtn.cost.video_minutes"] = estimate.video_minutes
    if estimate.page_count > 0:
        attrs["phtn.cost.page_count"] = estimate.page_count
    
    if estimate.model:
        attrs["phtn.cost.model"] = estimate.model
    
    return attrs


# =============================================================================
# Export
# =============================================================================

__all__ = [
    # Enums
    "PricingModel",
    
    # Classes
    "ContentTypePricing",
    "ContentCostEstimate",
    "AgentCostSummary",
    "ContentTypeCostTracker",
    
    # Functions
    "estimate_text_cost",
    "estimate_image_cost",
    "estimate_audio_cost",
    "estimate_video_cost",
    "estimate_pdf_cost",
    "estimate_storage_cost",
    "estimate_multimodal_cost",
    "estimate_content_cost",
    "create_cost_otel_attributes",
    
    # Constants
    "DEFAULT_CONTENT_TYPE_PRICING",
    "MODEL_PRICING_OVERRIDES",
]

