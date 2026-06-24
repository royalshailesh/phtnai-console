"""
Shared test fixtures for PHTN.AI Sub-Agent Framework.

Provides reusable mocks for:
- Agent configuration (PHTN-AGENT.json equivalent)
- Agent instance
- FastAPI test app (via httpx AsyncClient)
- Health checker with mock components
- LLM router with circuit breaker
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@dataclass
class _FakeCapability:
    name: str = "test-capability"


@dataclass
class _FakeDeploymentMeta:
    environment: str = "test"


@dataclass
class _FakeExecConfig:
    pattern: MagicMock = field(default_factory=lambda: MagicMock(value="SIMPLE"))
    enable_streaming: bool = False


@dataclass
class _FakeTool:
    tool_id: str = "tool-1"
    name: str = "TestTool"
    description: str = "A test tool"
    type: str = "FUNCTION"


@dataclass
class _FakePromptConfig:
    input_schema: Optional[Dict] = None
    output_schema: Optional[Dict] = None


@dataclass
class _FakeDomain:
    industry: str = "test-industry"


@dataclass
class _FakeMetadata:
    labels: Dict[str, str] = field(default_factory=lambda: {"team": "test-team"})


@dataclass
class _FakeObservabilityConfig:
    x_phtn_agent_id: Dict[str, str] = field(
        default_factory=lambda: {"agent_type": "SUB_AGENT"}
    )


@dataclass
class _FakeLlmConfig:
    primary_model: str = "gpt-4o-mini"


@dataclass
class _FakeCostGovernance:
    per_request_budget: Optional[float] = None
    per_agent_cost_cap: Optional[float] = None
    real_time_budget_breaker: bool = False
    pricing: Optional[Dict] = None


@dataclass
class _FakeSecurity:
    authentication: Optional[Dict] = None


@dataclass
class _FakeConfig:
    """Minimal stand-in for AgentConfig loaded from PHTN-AGENT.json."""
    agent_id: str = "sub-test-agent"
    instance_id: str = "inst-001"
    name: str = "Test Agent"
    version: str = "1.0.0"
    description: str = "A test sub-agent"
    category: str = "testing"
    owner: str = "PhotonAI"
    tenant: str = "test-tenant"
    tenant_group: str = "test-group"
    domain: _FakeDomain = field(default_factory=_FakeDomain)
    team: str = "test-team"
    project: str = "test-project"
    status: MagicMock = field(default_factory=lambda: MagicMock(value="active"))
    capabilities: List = field(default_factory=lambda: [_FakeCapability()])
    tools: List = field(default_factory=lambda: [_FakeTool()])
    skills: List = field(default_factory=list)
    deployment_metadata: _FakeDeploymentMeta = field(default_factory=_FakeDeploymentMeta)
    execution_config: _FakeExecConfig = field(default_factory=_FakeExecConfig)
    prompt_config: _FakePromptConfig = field(default_factory=_FakePromptConfig)
    metadata: _FakeMetadata = field(default_factory=_FakeMetadata)
    observability_config: _FakeObservabilityConfig = field(default_factory=_FakeObservabilityConfig)
    llm_config: _FakeLlmConfig = field(default_factory=_FakeLlmConfig)
    cost_governance: _FakeCostGovernance = field(default_factory=_FakeCostGovernance)
    security: _FakeSecurity = field(default_factory=_FakeSecurity)


@dataclass
class _FakeResult:
    success: bool = True
    content: str = "test output"
    metadata: Dict[str, Any] = field(default_factory=dict)


class _FakeAgent:
    """Minimal Agent stand-in."""

    def __init__(self, config=None):
        self.config = config
        self.state = "idle"
        self._initialized = False

    async def initialize(self):
        self._initialized = True

    async def execute(self, input_text: str):
        return _FakeResult(success=True, content=f"echo: {input_text}")

    async def close(self):
        self.state = "closed"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def fake_config():
    return _FakeConfig()


@pytest.fixture
def fake_agent(fake_config):
    return _FakeAgent(config=fake_config)


@pytest.fixture
def mock_llm_router():
    """LLMRouter mock that exposes health_check and close."""
    router = AsyncMock()
    router.health_check = AsyncMock(return_value={
        "status": "healthy",
        "providers": [{"name": "openai", "status": "up"}],
    })
    router.close = AsyncMock()
    router.primary_model = "gpt-4o-mini"
    return router


@pytest.fixture
def mock_mcp_manager():
    manager = AsyncMock()
    manager.disconnect_all = AsyncMock()
    manager._clients = {"mcp-server-1": MagicMock()}
    manager.tools = ["tool-a", "tool-b"]
    return manager


@pytest.fixture
async def app_resources():
    from src.api.app import _AppResources
    res = _AppResources()
    await res.start()
    yield res
    await res.stop()
