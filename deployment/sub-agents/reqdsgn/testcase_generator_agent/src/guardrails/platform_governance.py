"""
Platform Governance Client for PHTN.AI Sub-Agent Framework

Fetches effective (merged) policies and guardrails from the platform
governance API at runtime, merging with static JSON config per the
enforcementStrategy (MERGE_PLATFORM_WINS, MERGE_LOCAL_WINS, etc.).

Supports periodic refresh and fail-safe fallback behavior.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from ..observability.otel_logging import get_logger

if TYPE_CHECKING:
    from ..core.config_loader import PlatformGovernanceConfig

logger = get_logger(__name__)

try:
    import aiohttp
    HAS_AIOHTTP = True
except ImportError:
    HAS_AIOHTTP = False


@dataclass
class EffectivePolicy:
    """A resolved effective policy from the platform governance API."""
    policy_id: str
    name: str
    category: str
    severity: str
    enforcement_mode: str
    lifecycle_phase: str
    is_mandatory: bool
    config: Dict[str, Any]
    effective_config: Dict[str, Any]
    resolved_from_scope: str
    applies_to: List[str] = field(default_factory=list)


@dataclass
class EffectiveGuardrail:
    """A resolved effective guardrail from the platform governance API."""
    guardrail_id: str
    name: str
    guardrail_type: str
    severity: str
    enforcement_mode: str
    lifecycle_phase: str
    is_mandatory: bool
    config: Dict[str, Any]
    effective_config: Dict[str, Any]
    resolved_from_scope: str
    applies_to: List[str] = field(default_factory=list)


class PlatformGovernanceClient:
    """
    Fetches effective policies/guardrails from the platform ALM governance API.

    Lifecycle:
    1. initialize() — first fetch at agent startup
    2. get_effective_policies() / get_effective_guardrails() — cached access
    3. Background refresh loop (if refreshIntervalSeconds > 0)
    4. shutdown() — cleanup
    """

    def __init__(self, config: "PlatformGovernanceConfig"):
        self._config = config
        self._policies: List[EffectivePolicy] = []
        self._guardrails: List[EffectiveGuardrail] = []
        self._last_fetch_ts: float = 0
        self._session: Optional[Any] = None
        self._refresh_task: Optional[asyncio.Task] = None
        self._initialized = False

    @property
    def enabled(self) -> bool:
        return self._config.enabled and bool(self._config.apiBaseUrl)

    async def initialize(self) -> None:
        """Perform initial fetch of effective policies and guardrails."""
        if not self.enabled:
            logger.info("Platform governance disabled or no apiBaseUrl configured — using local config only")
            return

        if not HAS_AIOHTTP:
            logger.warning("aiohttp not installed — platform governance API unavailable, falling back to local config")
            return

        try:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
            )
            await self._fetch_all()
            self._initialized = True

            if self._config.refreshIntervalSeconds > 0:
                self._refresh_task = asyncio.create_task(self._refresh_loop())

            logger.info(
                f"Platform governance initialized: "
                f"{len(self._policies)} policies, {len(self._guardrails)} guardrails"
            )
        except Exception as e:
            logger.error(f"Platform governance initialization failed: {e}")
            self._handle_api_failure()

    async def shutdown(self) -> None:
        """Cleanup resources."""
        if self._refresh_task:
            self._refresh_task.cancel()
            try:
                await self._refresh_task
            except asyncio.CancelledError:
                pass
        if self._session:
            await self._session.close()

    def get_effective_policies(self, lifecycle_phase: Optional[str] = None) -> List[EffectivePolicy]:
        """Return cached effective policies, optionally filtered by lifecycle phase."""
        if lifecycle_phase and lifecycle_phase != "ALL":
            return [
                p for p in self._policies
                if p.lifecycle_phase in (lifecycle_phase, "ALL")
            ]
        return list(self._policies)

    def get_effective_guardrails(self, lifecycle_phase: Optional[str] = None) -> List[EffectiveGuardrail]:
        """Return cached effective guardrails, optionally filtered by lifecycle phase."""
        if lifecycle_phase and lifecycle_phase != "ALL":
            return [
                g for g in self._guardrails
                if g.lifecycle_phase in (lifecycle_phase, "ALL")
            ]
        return list(self._guardrails)

    def get_runtime_policies(self) -> List[EffectivePolicy]:
        """Convenience: return only RUNTIME + ALL policies."""
        return self.get_effective_policies("RUNTIME")

    def get_runtime_guardrails(self) -> List[EffectiveGuardrail]:
        """Convenience: return only RUNTIME + ALL guardrails."""
        return self.get_effective_guardrails("RUNTIME")

    def get_mandatory_policies(self) -> List[EffectivePolicy]:
        """Return only mandatory (cannot be disabled) policies."""
        return [p for p in self._policies if p.is_mandatory]

    def get_mandatory_guardrails(self) -> List[EffectiveGuardrail]:
        """Return only mandatory guardrails."""
        return [g for g in self._guardrails if g.is_mandatory]

    async def _fetch_all(self) -> None:
        """Fetch both effective policies and guardrails from the platform API."""
        await asyncio.gather(
            self._fetch_policies(),
            self._fetch_guardrails(),
        )
        self._last_fetch_ts = time.time()

    async def _fetch_policies(self) -> None:
        """Fetch effective policies from the platform API."""
        url = f"{self._config.apiBaseUrl}{self._config.effectivePoliciesEndpoint}"
        params = self._build_scope_params()
        params["object_type"] = "AGENT"

        try:
            async with self._session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    items = data if isinstance(data, list) else data.get("policies", data.get("items", []))
                    self._policies = [self._parse_policy(p) for p in items]
                    logger.debug(f"Fetched {len(self._policies)} effective policies")
                else:
                    body = await resp.text()
                    logger.error(f"Governance policies API returned {resp.status}: {body[:200]}")
                    raise RuntimeError(f"API returned {resp.status}")
        except aiohttp.ClientError as e:
            logger.error(f"Failed to fetch effective policies: {e}")
            raise

    async def _fetch_guardrails(self) -> None:
        """Fetch effective guardrails from the platform API."""
        url = f"{self._config.apiBaseUrl}{self._config.effectiveGuardrailsEndpoint}"
        params = self._build_scope_params()
        params["object_type"] = "AGENT"

        try:
            async with self._session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    items = data if isinstance(data, list) else data.get("guardrails", data.get("items", []))
                    self._guardrails = [self._parse_guardrail(g) for g in items]
                    logger.debug(f"Fetched {len(self._guardrails)} effective guardrails")
                else:
                    body = await resp.text()
                    logger.error(f"Governance guardrails API returned {resp.status}: {body[:200]}")
                    raise RuntimeError(f"API returned {resp.status}")
        except aiohttp.ClientError as e:
            logger.error(f"Failed to fetch effective guardrails: {e}")
            raise

    def _build_scope_params(self) -> Dict[str, str]:
        """Build query params from scopeContext."""
        params: Dict[str, str] = {}
        ctx = self._config.scopeContext
        if not ctx:
            return params
        if ctx.tenantGroupId:
            params["scope_level"] = "tenant_group"
            params["scope_id"] = ctx.tenantGroupId
        if ctx.tenantId:
            params["scope_level"] = "tenant"
            params["scope_id"] = ctx.tenantId
        if ctx.domainId:
            params["scope_level"] = "domain"
            params["scope_id"] = ctx.domainId
        if ctx.projectId:
            params["scope_level"] = "project"
            params["scope_id"] = ctx.projectId
        if ctx.teamId:
            params["scope_level"] = "team"
            params["scope_id"] = ctx.teamId
        return params

    @staticmethod
    def _parse_policy(data: Dict[str, Any]) -> EffectivePolicy:
        return EffectivePolicy(
            policy_id=data.get("policy_id", data.get("id", "")),
            name=data.get("name", ""),
            category=data.get("category", ""),
            severity=data.get("severity", "LOW"),
            enforcement_mode=data.get("effective_enforcement", data.get("enforcement_mode", "AUDIT")),
            lifecycle_phase=data.get("lifecycle_phase", "RUNTIME"),
            is_mandatory=data.get("is_mandatory", False),
            config=data.get("config", {}),
            effective_config=data.get("effective_config", data.get("config", {})),
            resolved_from_scope=data.get("resolved_from_scope", ""),
            applies_to=data.get("applies_to", []),
        )

    @staticmethod
    def _parse_guardrail(data: Dict[str, Any]) -> EffectiveGuardrail:
        return EffectiveGuardrail(
            guardrail_id=data.get("guardrail_id", data.get("id", "")),
            name=data.get("name", ""),
            guardrail_type=data.get("guardrail_type", ""),
            severity=data.get("severity", "LOW"),
            enforcement_mode=data.get("effective_enforcement", data.get("enforcement_mode", "AUDIT")),
            lifecycle_phase=data.get("lifecycle_phase", "RUNTIME"),
            is_mandatory=data.get("is_mandatory", False),
            config=data.get("config", {}),
            effective_config=data.get("effective_config", data.get("config", {})),
            resolved_from_scope=data.get("resolved_from_scope", ""),
            applies_to=data.get("applies_to", []),
        )

    def _handle_api_failure(self) -> None:
        """Handle API failure per onApiFailure strategy."""
        strategy = self._config.onApiFailure
        if strategy == "FAIL_CLOSED":
            raise RuntimeError("Platform governance API unavailable and onApiFailure=FAIL_CLOSED")
        elif strategy == "FAIL_OPEN":
            logger.warning("Platform governance API unavailable — FAIL_OPEN: skipping enforcement")
            self._policies = []
            self._guardrails = []
        else:
            logger.warning("Platform governance API unavailable — using local config fallback")

    async def _refresh_loop(self) -> None:
        """Background task that periodically refreshes effective policies/guardrails."""
        interval = self._config.refreshIntervalSeconds
        while True:
            await asyncio.sleep(interval)
            try:
                await self._fetch_all()
                logger.debug(f"Governance refresh complete: {len(self._policies)}P / {len(self._guardrails)}G")
            except Exception as e:
                logger.warning(f"Governance refresh failed (will retry in {interval}s): {e}")
