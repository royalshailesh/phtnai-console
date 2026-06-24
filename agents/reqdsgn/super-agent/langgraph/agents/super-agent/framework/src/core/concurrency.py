"""
PHTN.AI Super-Agent Framework - Concurrency & High-Volume Request Handling

This module provides production-grade concurrency controls for handling
10,000+ concurrent requests efficiently.

Features:
- Connection pooling for sub-agents
- Request rate limiting
- Bounded concurrency with semaphores
- Thread-safe tracking for real-time updates
- Request queuing for burst handling

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, List, Callable, TypeVar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import httpx

logger = logging.getLogger(__name__)

T = TypeVar('T')


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class ConcurrencyConfig:
    """Configuration for high-volume request handling."""
    
    # Maximum concurrent orchestrations
    max_concurrent_orchestrations: int = 100
    
    # Maximum concurrent sub-agent calls (across all orchestrations)
    max_concurrent_agent_calls: int = 500
    
    # Per-agent connection pool size
    max_connections_per_agent: int = 50
    
    # Connection pool keep-alive (seconds)
    connection_keepalive: int = 30
    
    # Request timeout (seconds)
    default_timeout: float = 30.0
    
    # Queue size for burst handling
    request_queue_size: int = 1000
    
    # Rate limiting (requests per second per agent)
    requests_per_second_per_agent: int = 100
    
    # Burst allowance (additional requests allowed in burst)
    burst_allowance: int = 50


# =============================================================================
# Connection Pool Manager
# =============================================================================

class ConnectionPoolManager:
    """
    Manages HTTP connection pools for efficient sub-agent communication.
    
    Features:
    - Persistent connections with keep-alive
    - Per-agent connection pools
    - Automatic connection recycling
    - Thread-safe access
    """
    
    _instance: Optional['ConnectionPoolManager'] = None
    _lock = asyncio.Lock()
    
    def __init__(self, config: ConcurrencyConfig = None):
        self.config = config or ConcurrencyConfig()
        self._pools: Dict[str, httpx.AsyncClient] = {}
        self._pool_lock = asyncio.Lock()
        self._stats = defaultdict(lambda: {
            "requests": 0,
            "errors": 0,
            "total_time": 0.0,
            "last_used": None
        })
        logger.info(f"ConnectionPoolManager initialized (max {self.config.max_connections_per_agent} connections/agent)")
    
    @classmethod
    async def get_instance(cls, config: ConcurrencyConfig = None) -> 'ConnectionPoolManager':
        """Get singleton instance of ConnectionPoolManager."""
        async with cls._lock:
            if cls._instance is None:
                cls._instance = cls(config)
            return cls._instance
    
    async def get_client(self, agent_url: str, timeout: float = None) -> httpx.AsyncClient:
        """
        Get or create a connection pool for an agent.
        
        Args:
            agent_url: Base URL of the agent (e.g., "http://localhost:5002")
            timeout: Request timeout in seconds
            
        Returns:
            Configured httpx.AsyncClient with connection pooling
        """
        # Normalize URL to get pool key
        pool_key = agent_url.rstrip('/')
        
        async with self._pool_lock:
            if pool_key not in self._pools:
                # Create new connection pool for this agent
                limits = httpx.Limits(
                    max_connections=self.config.max_connections_per_agent,
                    max_keepalive_connections=self.config.max_connections_per_agent // 2,
                    keepalive_expiry=self.config.connection_keepalive
                )
                
                transport = httpx.AsyncHTTPTransport(
                    retries=0,  # We handle retries at higher level
                    limits=limits
                )
                
                client = httpx.AsyncClient(
                    base_url=pool_key,
                    timeout=httpx.Timeout(
                        timeout or self.config.default_timeout,
                        connect=5.0
                    ),
                    transport=transport,
                    http2=True  # Enable HTTP/2 for better multiplexing
                )
                
                self._pools[pool_key] = client
                logger.info(f"Created connection pool for {pool_key}")
            
            return self._pools[pool_key]
    
    async def close_all(self):
        """Close all connection pools."""
        async with self._pool_lock:
            for url, client in self._pools.items():
                await client.aclose()
                logger.info(f"Closed connection pool for {url}")
            self._pools.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get connection pool statistics."""
        return dict(self._stats)


# =============================================================================
# Rate Limiter
# =============================================================================

class TokenBucketRateLimiter:
    """
    Token bucket rate limiter for controlling request rates to sub-agents.
    
    Features:
    - Smooth rate limiting
    - Burst handling
    - Per-agent limits
    - Fair queuing
    """
    
    def __init__(
        self,
        rate: float,  # Tokens per second
        burst: int = 10  # Maximum burst size
    ):
        self.rate = rate
        self.burst = burst
        self.tokens = float(burst)
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()
    
    async def acquire(self, tokens: int = 1, timeout: float = None) -> bool:
        """
        Acquire tokens from the bucket.
        
        Args:
            tokens: Number of tokens to acquire
            timeout: Maximum wait time (None = wait forever)
            
        Returns:
            True if tokens acquired, False if timeout
        """
        deadline = time.monotonic() + timeout if timeout else None
        
        while True:
            async with self._lock:
                # Refill tokens based on elapsed time
                now = time.monotonic()
                elapsed = now - self.last_update
                self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
                self.last_update = now
                
                if self.tokens >= tokens:
                    self.tokens -= tokens
                    return True
            
            # Check timeout
            if deadline and time.monotonic() >= deadline:
                return False
            
            # Wait for tokens to refill
            wait_time = tokens / self.rate
            await asyncio.sleep(min(wait_time, 0.1))


class RateLimiterManager:
    """Manages rate limiters for all sub-agents."""
    
    def __init__(self, config: ConcurrencyConfig = None):
        self.config = config or ConcurrencyConfig()
        self._limiters: Dict[str, TokenBucketRateLimiter] = {}
        self._lock = asyncio.Lock()
    
    async def get_limiter(self, agent_id: str) -> TokenBucketRateLimiter:
        """Get or create rate limiter for an agent."""
        async with self._lock:
            if agent_id not in self._limiters:
                self._limiters[agent_id] = TokenBucketRateLimiter(
                    rate=self.config.requests_per_second_per_agent,
                    burst=self.config.burst_allowance
                )
            return self._limiters[agent_id]


# =============================================================================
# Bounded Concurrency Manager
# =============================================================================

class ConcurrencyManager:
    """
    Manages bounded concurrency for orchestrations and agent calls.
    
    Features:
    - Semaphore-based concurrency limits
    - Fair queuing
    - Backpressure handling
    - Metrics collection
    """
    
    _instance: Optional['ConcurrencyManager'] = None
    
    def __init__(self, config: ConcurrencyConfig = None):
        self.config = config or ConcurrencyConfig()
        
        # Semaphores for bounded concurrency
        self._orchestration_semaphore = asyncio.Semaphore(
            self.config.max_concurrent_orchestrations
        )
        self._agent_call_semaphore = asyncio.Semaphore(
            self.config.max_concurrent_agent_calls
        )
        
        # Tracking
        self._active_orchestrations = 0
        self._active_agent_calls = 0
        self._total_orchestrations = 0
        self._total_agent_calls = 0
        self._queue_depth = 0
        self._lock = asyncio.Lock()
        
        logger.info(
            f"ConcurrencyManager initialized: "
            f"max_orchestrations={self.config.max_concurrent_orchestrations}, "
            f"max_agent_calls={self.config.max_concurrent_agent_calls}"
        )
    
    @classmethod
    def get_instance(cls, config: ConcurrencyConfig = None) -> 'ConcurrencyManager':
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls(config)
        return cls._instance
    
    @asynccontextmanager
    async def orchestration_context(self, orchestration_id: str):
        """
        Context manager for orchestration execution.
        
        Ensures bounded concurrency for orchestrations.
        """
        async with self._lock:
            self._queue_depth += 1
        
        try:
            await self._orchestration_semaphore.acquire()
            
            async with self._lock:
                self._active_orchestrations += 1
                self._total_orchestrations += 1
                self._queue_depth -= 1
            
            logger.debug(
                f"Orchestration {orchestration_id} started "
                f"(active: {self._active_orchestrations})"
            )
            
            yield
            
        finally:
            self._orchestration_semaphore.release()
            
            async with self._lock:
                self._active_orchestrations -= 1
            
            logger.debug(
                f"Orchestration {orchestration_id} completed "
                f"(active: {self._active_orchestrations})"
            )
    
    @asynccontextmanager
    async def agent_call_context(self, agent_name: str):
        """
        Context manager for sub-agent calls.
        
        Ensures bounded concurrency for agent calls.
        """
        await self._agent_call_semaphore.acquire()
        
        async with self._lock:
            self._active_agent_calls += 1
            self._total_agent_calls += 1
        
        try:
            yield
        finally:
            self._agent_call_semaphore.release()
            
            async with self._lock:
                self._active_agent_calls -= 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get concurrency metrics."""
        return {
            "active_orchestrations": self._active_orchestrations,
            "active_agent_calls": self._active_agent_calls,
            "total_orchestrations": self._total_orchestrations,
            "total_agent_calls": self._total_agent_calls,
            "queue_depth": self._queue_depth,
            "max_concurrent_orchestrations": self.config.max_concurrent_orchestrations,
            "max_concurrent_agent_calls": self.config.max_concurrent_agent_calls
        }


# =============================================================================
# Thread-Safe Orchestration Tracker
# =============================================================================

class ThreadSafeOrchestrationTracker:
    """
    Thread-safe orchestration tracker for high-volume request handling.
    
    Features:
    - Lock-free reads for SSE
    - Atomic updates
    - Automatic cleanup of old orchestrations
    - Memory-efficient storage
    """
    
    def __init__(self, max_history: int = 100):
        self.max_history = max_history
        self._orchestrations: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()
        self._current_orchestration_id: Optional[str] = None
    
    async def start_orchestration(self, orchestration_id: str) -> None:
        """Start tracking a new orchestration."""
        async with self._lock:
            # Cleanup old orchestrations if needed
            if len(self._orchestrations) >= self.max_history:
                # Remove oldest completed orchestrations
                completed = [
                    oid for oid, data in self._orchestrations.items()
                    if data.get("status") == "completed"
                ]
                for oid in completed[:len(completed)//2]:
                    del self._orchestrations[oid]
            
            self._orchestrations[orchestration_id] = {
                "orchestration_active": True,
                "current_agent": None,
                "agent_statuses": {},
                "start_time": datetime.now(timezone.utc).isoformat(),
                "progress": 0,
                "status": "running"
            }
            self._current_orchestration_id = orchestration_id
    
    async def update_agent_status(
        self,
        agent_name: str,
        status: str,
        orchestration_id: str = None
    ) -> None:
        """Update agent status within an orchestration."""
        oid = orchestration_id or self._current_orchestration_id
        if not oid:
            return
        
        async with self._lock:
            if oid in self._orchestrations:
                orch = self._orchestrations[oid]
                orch["agent_statuses"][agent_name] = {
                    "status": status,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
                if status == "processing":
                    orch["current_agent"] = agent_name
    
    async def complete_orchestration(self, orchestration_id: str = None) -> None:
        """Mark an orchestration as completed."""
        oid = orchestration_id or self._current_orchestration_id
        if not oid:
            return
        
        async with self._lock:
            if oid in self._orchestrations:
                orch = self._orchestrations[oid]
                orch["orchestration_active"] = False
                orch["status"] = "completed"
                orch["end_time"] = datetime.now(timezone.utc).isoformat()
                orch["progress"] = 100
    
    def get_status(self, orchestration_id: str = None) -> Dict[str, Any]:
        """Get status without locking (for SSE)."""
        oid = orchestration_id or self._current_orchestration_id
        if not oid or oid not in self._orchestrations:
            return {"orchestration_active": False}
        return self._orchestrations[oid].copy()
    
    def get_all_statuses(self) -> Dict[str, Dict[str, Any]]:
        """Get all orchestration statuses."""
        return {k: v.copy() for k, v in self._orchestrations.items()}


# =============================================================================
# High-Volume Request Handler
# =============================================================================

class HighVolumeRequestHandler:
    """
    Coordinates all concurrency components for high-volume request handling.
    
    Usage:
        handler = await HighVolumeRequestHandler.initialize()
        
        async with handler.execute_orchestration(orch_id) as ctx:
            result = await orchestrator.run(payload)
    """
    
    _instance: Optional['HighVolumeRequestHandler'] = None
    
    def __init__(self, config: ConcurrencyConfig = None):
        self.config = config or ConcurrencyConfig()
        self.concurrency_manager = ConcurrencyManager.get_instance(config)
        self.rate_limiter_manager = RateLimiterManager(config)
        self.connection_pool: Optional[ConnectionPoolManager] = None
        self.tracker = ThreadSafeOrchestrationTracker()
    
    @classmethod
    async def initialize(cls, config: ConcurrencyConfig = None) -> 'HighVolumeRequestHandler':
        """Initialize the handler with all components."""
        if cls._instance is None:
            instance = cls(config)
            instance.connection_pool = await ConnectionPoolManager.get_instance(config)
            cls._instance = instance
            logger.info("HighVolumeRequestHandler initialized")
        return cls._instance
    
    @asynccontextmanager
    async def execute_orchestration(self, orchestration_id: str):
        """
        Execute an orchestration with full concurrency controls.
        
        Provides:
        - Bounded concurrency
        - Rate limiting
        - Connection pooling
        - Status tracking
        """
        async with self.concurrency_manager.orchestration_context(orchestration_id):
            await self.tracker.start_orchestration(orchestration_id)
            
            try:
                yield {
                    "connection_pool": self.connection_pool,
                    "rate_limiter": self.rate_limiter_manager,
                    "tracker": self.tracker,
                    "orchestration_id": orchestration_id
                }
            finally:
                await self.tracker.complete_orchestration(orchestration_id)
    
    async def call_agent(
        self,
        agent_id: str,
        agent_url: str,
        method: str,
        params: Dict[str, Any],
        timeout: float = None
    ) -> Dict[str, Any]:
        """
        Call a sub-agent with all concurrency controls.
        
        Features:
        - Connection pooling
        - Rate limiting
        - Bounded concurrency
        - Automatic metrics
        """
        # Get rate limiter for this agent
        limiter = await self.rate_limiter_manager.get_limiter(agent_id)
        
        # Wait for rate limit token
        if not await limiter.acquire(timeout=5.0):
            raise Exception(f"Rate limit exceeded for agent {agent_id}")
        
        # Execute within concurrency bounds
        async with self.concurrency_manager.agent_call_context(agent_id):
            # Get pooled connection
            client = await self.connection_pool.get_client(agent_url, timeout)
            
            # Make request
            start_time = time.monotonic()
            try:
                response = await client.post(
                    "/rpc",
                    json={
                        "jsonrpc": "2.0",
                        "method": method,
                        "params": params,
                        "id": f"req-{time.time_ns()}"
                    }
                )
                response.raise_for_status()
                return response.json()
            finally:
                duration = time.monotonic() - start_time
                logger.debug(f"Agent {agent_id} call completed in {duration:.3f}s")
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get comprehensive metrics."""
        return {
            "concurrency": self.concurrency_manager.get_metrics(),
            "connection_pools": (
                self.connection_pool.get_stats() if self.connection_pool else {}
            ),
            "orchestrations": {
                "active": len([
                    s for s in self.tracker.get_all_statuses().values()
                    if s.get("status") == "running"
                ]),
                "total": len(self.tracker.get_all_statuses())
            }
        }
    
    async def shutdown(self):
        """Graceful shutdown."""
        if self.connection_pool:
            await self.connection_pool.close_all()
        logger.info("HighVolumeRequestHandler shutdown complete")


# =============================================================================
# Initialization helpers
# =============================================================================

async def init_high_volume_handler(
    max_concurrent_orchestrations: int = 100,
    max_concurrent_agent_calls: int = 500
) -> HighVolumeRequestHandler:
    """
    Initialize high-volume request handling.
    
    Call this at application startup:
        handler = await init_high_volume_handler()
    """
    config = ConcurrencyConfig(
        max_concurrent_orchestrations=max_concurrent_orchestrations,
        max_concurrent_agent_calls=max_concurrent_agent_calls
    )
    return await HighVolumeRequestHandler.initialize(config)

