"""
Redis State Store for HITL Workflow Checkpoints

Provides persistent storage for workflow state during Human-in-the-Loop (HITL) approvals.
Enables stateless super-agent architecture where workflows can pause and resume
across different instances.

Features:
- Save/load workflow checkpoints for HITL nodes
- List pending approvals for dashboard
- TTL-based expiration for abandoned workflows
- Fallback to in-memory storage when Redis is unavailable

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class CheckpointStatus(str, Enum):
    """Status of a workflow checkpoint."""
    PENDING = "PENDING"           # Waiting for human decision
    APPROVED = "APPROVED"         # Human approved
    REJECTED = "REJECTED"         # Human rejected
    TIMEOUT = "TIMEOUT"           # Approval timed out
    RESUMED = "RESUMED"           # Workflow resumed after approval
    CANCELLED = "CANCELLED"       # Workflow cancelled
    EXPIRED = "EXPIRED"           # Checkpoint expired (TTL)


@dataclass
class WorkflowCheckpoint:
    """Represents a saved workflow checkpoint for HITL resumption."""
    checkpoint_id: str
    workflow_id: str
    execution_id: str
    node_id: str
    agent_id: str
    agent_name: str
    status: CheckpointStatus
    created_at: str
    expires_at: str
    
    # Workflow state to restore
    workflow_state: Dict[str, Any] = field(default_factory=dict)
    
    # HITL-specific data
    hitl_request: Dict[str, Any] = field(default_factory=dict)
    approval_result: Optional[Dict[str, Any]] = None
    
    # Metadata
    correlation_id: Optional[str] = None
    tenant_id: Optional[str] = None
    
    # Callback info
    callback_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        result['status'] = self.status.value if isinstance(self.status, CheckpointStatus) else self.status
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WorkflowCheckpoint':
        """Create from dictionary."""
        data = data.copy()
        if 'status' in data and isinstance(data['status'], str):
            data['status'] = CheckpointStatus(data['status'])
        return cls(**data)


@dataclass
class PendingApproval:
    """Summary of a pending HITL approval for dashboard display."""
    checkpoint_id: str
    workflow_id: str
    agent_name: str
    status: str
    created_at: str
    expires_at: str
    request_summary: Dict[str, Any] = field(default_factory=dict)
    escalation_type: Optional[str] = None
    severity: Optional[str] = None
    urgency: str = "normal"


def resolve_env_variable(value: str) -> str:
    """
    Resolve ${VAR:-default} patterns in configuration values.
    
    Examples:
        ${REDIS_HOST:-localhost} -> "localhost" (if REDIS_HOST not set)
        ${REDIS_HOST:-localhost} -> "redis.prod.com" (if REDIS_HOST="redis.prod.com")
        ${REDIS_PASSWORD} -> "" (if REDIS_PASSWORD not set)
    """
    if not isinstance(value, str):
        return value
    
    pattern = r'\$\{([A-Z_][A-Z0-9_]*)(:-([^}]*))?\}'
    
    def replacer(match):
        var_name = match.group(1)
        default = match.group(3) if match.group(3) is not None else ""
        return os.environ.get(var_name, default)
    
    return re.sub(pattern, replacer, value)


class InMemoryStateStore:
    """
    In-memory fallback state store.
    
    Used when Redis is not configured or unavailable.
    WARNING: State is lost on restart - only for development/testing.
    """
    
    def __init__(self):
        self._checkpoints: Dict[str, WorkflowCheckpoint] = {}
        logger.warning("⚠️  Using in-memory state store - checkpoints will be lost on restart")
    
    async def save_checkpoint(self, checkpoint: WorkflowCheckpoint) -> str:
        """Save a workflow checkpoint."""
        self._checkpoints[checkpoint.checkpoint_id] = checkpoint
        logger.info(f"💾 Saved checkpoint to memory: {checkpoint.checkpoint_id}")
        return checkpoint.checkpoint_id
    
    async def load_checkpoint(self, checkpoint_id: str) -> Optional[WorkflowCheckpoint]:
        """Load a workflow checkpoint."""
        checkpoint = self._checkpoints.get(checkpoint_id)
        if checkpoint:
            # Check expiration
            if datetime.fromisoformat(checkpoint.expires_at) < datetime.utcnow():
                checkpoint.status = CheckpointStatus.EXPIRED
                logger.warning(f"⏰ Checkpoint expired: {checkpoint_id}")
        return checkpoint
    
    async def update_checkpoint(self, checkpoint_id: str, updates: Dict[str, Any]) -> bool:
        """Update a checkpoint with new data."""
        if checkpoint_id not in self._checkpoints:
            return False
        
        checkpoint = self._checkpoints[checkpoint_id]
        for key, value in updates.items():
            if hasattr(checkpoint, key):
                setattr(checkpoint, key, value)
        return True
    
    async def delete_checkpoint(self, checkpoint_id: str) -> bool:
        """Delete a checkpoint."""
        if checkpoint_id in self._checkpoints:
            del self._checkpoints[checkpoint_id]
            return True
        return False
    
    async def list_pending_approvals(self, tenant_id: Optional[str] = None) -> List[PendingApproval]:
        """List all pending approval requests."""
        pending = []
        now = datetime.utcnow()
        
        for checkpoint in self._checkpoints.values():
            if checkpoint.status != CheckpointStatus.PENDING:
                continue
            
            # Check expiration
            if datetime.fromisoformat(checkpoint.expires_at) < now:
                checkpoint.status = CheckpointStatus.EXPIRED
                continue
            
            # Filter by tenant if specified
            if tenant_id and checkpoint.tenant_id != tenant_id:
                continue
            
            hitl_request = checkpoint.hitl_request or {}
            pending.append(PendingApproval(
                checkpoint_id=checkpoint.checkpoint_id,
                workflow_id=checkpoint.workflow_id,
                agent_name=checkpoint.agent_name,
                status=checkpoint.status.value,
                created_at=checkpoint.created_at,
                expires_at=checkpoint.expires_at,
                request_summary=hitl_request.get('request_summary', hitl_request.get('booking_summary', {})),
                escalation_type=hitl_request.get('escalation_type', hitl_request.get('total_price')),
                severity=hitl_request.get('severity', hitl_request.get('traveler')),
                urgency=hitl_request.get('urgency', 'normal')
            ))
        
        return pending
    
    async def get_checkpoint_by_workflow(self, workflow_id: str) -> Optional[WorkflowCheckpoint]:
        """Get checkpoint by workflow ID."""
        for checkpoint in self._checkpoints.values():
            if checkpoint.workflow_id == workflow_id:
                return checkpoint
        return None


class RedisStateStore:
    """
    Redis-based state store for production HITL workflows.
    
    Features:
    - Persistent storage across restarts
    - TTL-based automatic expiration
    - Supports Redis Standalone, Sentinel, and Cluster modes
    - Connection pooling
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Redis state store from configuration.
        
        Config expected from PHTN-SCHEMA.json stateManagement.redis
        """
        self.config = config
        self._client = None
        self._initialized = False
        
        # Resolve environment variables in config
        self.host = resolve_env_variable(config.get('host', '${REDIS_HOST:-localhost}'))
        self.port = int(resolve_env_variable(str(config.get('port', '${REDIS_PORT:-6379}'))))
        self.password = resolve_env_variable(config.get('password', '${REDIS_PASSWORD}')) or None
        self.db = int(resolve_env_variable(str(config.get('database', '${REDIS_DB:-0}'))))
        self.key_prefix = config.get('keyPrefix', 'phtn:workflow:')
        
        # SSL config
        ssl_config = config.get('ssl', {})
        self.ssl_enabled = resolve_env_variable(str(ssl_config.get('enabled', '${REDIS_SSL_ENABLED:-false}'))).lower() == 'true'
        
        # Connection mode
        self.connection_mode = resolve_env_variable(config.get('connectionMode', '${REDIS_CONNECTION_MODE:-STANDALONE}')).upper()
        
        # Sentinel config
        sentinel_config = config.get('sentinel', {})
        self.sentinel_enabled = resolve_env_variable(str(sentinel_config.get('enabled', '${REDIS_SENTINEL_ENABLED:-false}'))).lower() == 'true'
        self.sentinel_master = resolve_env_variable(sentinel_config.get('masterName', '${REDIS_SENTINEL_MASTER}'))
        
        # Cluster config
        cluster_config = config.get('cluster', {})
        self.cluster_enabled = resolve_env_variable(str(cluster_config.get('enabled', '${REDIS_CLUSTER_ENABLED:-false}'))).lower() == 'true'
        
        logger.info(f"🔧 Redis state store configured:")
        logger.info(f"   Host: {self.host}:{self.port}")
        logger.info(f"   DB: {self.db}")
        logger.info(f"   SSL: {self.ssl_enabled}")
        logger.info(f"   Mode: {self.connection_mode}")
        logger.info(f"   Key prefix: {self.key_prefix}")
    
    async def _ensure_connected(self):
        """Ensure Redis connection is established."""
        if self._initialized:
            return
        
        try:
            import redis.asyncio as redis
            
            if self.cluster_enabled:
                # Redis Cluster mode
                from redis.asyncio.cluster import RedisCluster
                self._client = RedisCluster(
                    host=self.host,
                    port=self.port,
                    password=self.password,
                    ssl=self.ssl_enabled
                )
            elif self.sentinel_enabled:
                # Redis Sentinel mode
                from redis.asyncio.sentinel import Sentinel
                sentinel = Sentinel(
                    [(self.host, 26379)],  # Sentinel port
                    password=self.password,
                    ssl=self.ssl_enabled
                )
                self._client = sentinel.master_for(self.sentinel_master)
            else:
                # Standalone mode
                self._client = redis.Redis(
                    host=self.host,
                    port=self.port,
                    password=self.password,
                    db=self.db,
                    ssl=self.ssl_enabled,
                    decode_responses=True
                )
            
            # Test connection
            await self._client.ping()
            self._initialized = True
            logger.info(f"✅ Redis connection established: {self.host}:{self.port}")
            
        except ImportError:
            logger.error("❌ redis package not installed. Run: pip install redis[hiredis]")
            raise
        except Exception as e:
            logger.error(f"❌ Redis connection failed: {e}")
            raise
    
    def _make_key(self, checkpoint_id: str) -> str:
        """Create Redis key with prefix."""
        return f"{self.key_prefix}checkpoint:{checkpoint_id}"
    
    def _make_pending_key(self) -> str:
        """Create key for pending approvals set."""
        return f"{self.key_prefix}pending"
    
    async def save_checkpoint(self, checkpoint: WorkflowCheckpoint) -> str:
        """Save a workflow checkpoint to Redis."""
        await self._ensure_connected()
        
        key = self._make_key(checkpoint.checkpoint_id)
        data = json.dumps(checkpoint.to_dict())
        
        # Calculate TTL from expires_at
        expires_at = datetime.fromisoformat(checkpoint.expires_at)
        ttl_seconds = int((expires_at - datetime.utcnow()).total_seconds())
        ttl_seconds = max(ttl_seconds, 60)  # Minimum 1 minute
        
        # Save with TTL
        await self._client.setex(key, ttl_seconds, data)
        
        # Add to pending set if PENDING status
        if checkpoint.status == CheckpointStatus.PENDING:
            pending_key = self._make_pending_key()
            await self._client.sadd(pending_key, checkpoint.checkpoint_id)
        
        logger.info(f"💾 Saved checkpoint to Redis: {checkpoint.checkpoint_id} (TTL: {ttl_seconds}s)")
        return checkpoint.checkpoint_id
    
    async def load_checkpoint(self, checkpoint_id: str) -> Optional[WorkflowCheckpoint]:
        """Load a workflow checkpoint from Redis."""
        await self._ensure_connected()
        
        key = self._make_key(checkpoint_id)
        data = await self._client.get(key)
        
        if not data:
            logger.warning(f"⚠️  Checkpoint not found: {checkpoint_id}")
            return None
        
        checkpoint_dict = json.loads(data)
        checkpoint = WorkflowCheckpoint.from_dict(checkpoint_dict)
        
        logger.info(f"📂 Loaded checkpoint from Redis: {checkpoint_id}")
        return checkpoint
    
    async def update_checkpoint(self, checkpoint_id: str, updates: Dict[str, Any]) -> bool:
        """Update a checkpoint with new data."""
        await self._ensure_connected()
        
        checkpoint = await self.load_checkpoint(checkpoint_id)
        if not checkpoint:
            return False
        
        # Apply updates
        for key, value in updates.items():
            if hasattr(checkpoint, key):
                setattr(checkpoint, key, value)
        
        # Get remaining TTL
        key = self._make_key(checkpoint_id)
        ttl = await self._client.ttl(key)
        ttl = max(ttl, 60)
        
        # Save updated checkpoint
        await self._client.setex(key, ttl, json.dumps(checkpoint.to_dict()))
        
        # Update pending set
        pending_key = self._make_pending_key()
        if checkpoint.status != CheckpointStatus.PENDING:
            await self._client.srem(pending_key, checkpoint_id)
        
        logger.info(f"📝 Updated checkpoint: {checkpoint_id}")
        return True
    
    async def delete_checkpoint(self, checkpoint_id: str) -> bool:
        """Delete a checkpoint from Redis."""
        await self._ensure_connected()
        
        key = self._make_key(checkpoint_id)
        result = await self._client.delete(key)
        
        # Remove from pending set
        pending_key = self._make_pending_key()
        await self._client.srem(pending_key, checkpoint_id)
        
        logger.info(f"🗑️  Deleted checkpoint: {checkpoint_id}")
        return result > 0
    
    async def list_pending_approvals(self, tenant_id: Optional[str] = None) -> List[PendingApproval]:
        """List all pending approval requests."""
        await self._ensure_connected()
        
        pending_key = self._make_pending_key()
        pending_ids = await self._client.smembers(pending_key)
        
        pending = []
        expired_ids = []
        
        for checkpoint_id in pending_ids:
            checkpoint = await self.load_checkpoint(checkpoint_id)
            if not checkpoint:
                expired_ids.append(checkpoint_id)
                continue
            
            if checkpoint.status != CheckpointStatus.PENDING:
                expired_ids.append(checkpoint_id)
                continue
            
            # Filter by tenant if specified
            if tenant_id and checkpoint.tenant_id != tenant_id:
                continue
            
            hitl_request = checkpoint.hitl_request or {}
            pending.append(PendingApproval(
                checkpoint_id=checkpoint.checkpoint_id,
                workflow_id=checkpoint.workflow_id,
                agent_name=checkpoint.agent_name,
                status=checkpoint.status.value,
                created_at=checkpoint.created_at,
                expires_at=checkpoint.expires_at,
                request_summary=hitl_request.get('request_summary', hitl_request.get('booking_summary', {})),
                escalation_type=hitl_request.get('escalation_type', hitl_request.get('total_price')),
                severity=hitl_request.get('severity', hitl_request.get('traveler')),
                urgency=hitl_request.get('urgency', 'normal')
            ))
        
        # Cleanup expired from set
        for expired_id in expired_ids:
            await self._client.srem(pending_key, expired_id)
        
        return pending
    
    async def get_checkpoint_by_workflow(self, workflow_id: str) -> Optional[WorkflowCheckpoint]:
        """Get checkpoint by workflow ID (scan - use sparingly)."""
        await self._ensure_connected()
        
        # Scan for matching checkpoints
        pattern = f"{self.key_prefix}checkpoint:*"
        async for key in self._client.scan_iter(match=pattern, count=100):
            data = await self._client.get(key)
            if data:
                checkpoint_dict = json.loads(data)
                if checkpoint_dict.get('workflow_id') == workflow_id:
                    return WorkflowCheckpoint.from_dict(checkpoint_dict)
        
        return None


# Global state store instance
_state_store: Optional[Any] = None


def get_state_store():
    """Get the global state store instance."""
    global _state_store
    return _state_store


def initialize_state_store(config: Dict[str, Any]) -> Any:
    """
    Initialize the state store from PHTN-SCHEMA.json stateManagement configuration.
    
    Args:
        config: The stateManagement section from PHTN-SCHEMA.json
    
    Returns:
        Initialized state store (Redis or InMemory)
    """
    global _state_store
    
    # Resolve storage backend
    storage_backend = resolve_env_variable(config.get('storageBackend', '${STATE_STORAGE_BACKEND:-MEMORY}'))
    
    # Check if Redis is enabled
    redis_config = config.get('redis', {})
    redis_enabled = resolve_env_variable(str(redis_config.get('enabled', '${REDIS_ENABLED:-false}'))).lower() == 'true'
    
    logger.info(f"🔧 Initializing state store: backend={storage_backend}, redis_enabled={redis_enabled}")
    
    if storage_backend.upper() == 'REDIS' and redis_enabled:
        try:
            _state_store = RedisStateStore(redis_config)
            logger.info("✅ Redis state store initialized")
        except Exception as e:
            logger.warning(f"⚠️  Failed to initialize Redis, falling back to in-memory: {e}")
            _state_store = InMemoryStateStore()
    else:
        _state_store = InMemoryStateStore()
        logger.info("✅ In-memory state store initialized")
    
    return _state_store


async def create_hitl_checkpoint(
    workflow_state: Dict[str, Any],
    node_config: Dict[str, Any],
    agent_config: Dict[str, Any],
    hitl_request: Dict[str, Any],
    timeout_seconds: int = 300,
    callback_url: Optional[str] = None
) -> WorkflowCheckpoint:
    """
    Create and save a HITL checkpoint for workflow resumption.
    
    This is the main entry point for creating checkpoints when a workflow
    hits a HUMAN_IN_THE_LOOP node.
    
    Args:
        workflow_state: Current workflow state to save
        node_config: HITL node configuration
        agent_config: HITL agent configuration
        hitl_request: The request data sent to HITL agent
        timeout_seconds: How long to wait for approval
        callback_url: URL to call when approval is received
    
    Returns:
        Created WorkflowCheckpoint
    """
    store = get_state_store()
    if not store:
        raise RuntimeError("State store not initialized. Call initialize_state_store() first.")
    
    now = datetime.utcnow()
    checkpoint = WorkflowCheckpoint(
        checkpoint_id=f"chkpt-{uuid.uuid4().hex[:12]}",
        workflow_id=workflow_state.get('workflow_id', str(uuid.uuid4())),
        execution_id=workflow_state.get('execution_id', str(uuid.uuid4())),
        node_id=node_config.get('id', 'unknown'),
        agent_id=agent_config.get('id', 'unknown'),
        agent_name=agent_config.get('name', 'unknown'),
        status=CheckpointStatus.PENDING,
        created_at=now.isoformat(),
        expires_at=(now + timedelta(seconds=timeout_seconds)).isoformat(),
        workflow_state=workflow_state,
        hitl_request=hitl_request,
        correlation_id=workflow_state.get('trace_id'),
        tenant_id=workflow_state.get('tenant_id'),
        callback_url=callback_url
    )
    
    await store.save_checkpoint(checkpoint)
    logger.info(f"✅ Created HITL checkpoint: {checkpoint.checkpoint_id}")
    
    return checkpoint


async def approve_checkpoint(
    checkpoint_id: str,
    decision: str,
    approver: Dict[str, Any],
    comments: Optional[str] = None
) -> Optional[WorkflowCheckpoint]:
    """
    Approve or reject a pending checkpoint.
    
    Args:
        checkpoint_id: The checkpoint to approve/reject
        decision: "APPROVED" or "REJECTED"
        approver: Information about who made the decision
        comments: Optional comments
    
    Returns:
        Updated checkpoint or None if not found
    """
    store = get_state_store()
    if not store:
        raise RuntimeError("State store not initialized")
    
    checkpoint = await store.load_checkpoint(checkpoint_id)
    if not checkpoint:
        logger.warning(f"⚠️  Checkpoint not found for approval: {checkpoint_id}")
        return None
    
    if checkpoint.status != CheckpointStatus.PENDING:
        logger.warning(f"⚠️  Checkpoint not pending: {checkpoint_id} (status: {checkpoint.status})")
        return checkpoint
    
    # Update status
    new_status = CheckpointStatus.APPROVED if decision.upper() == "APPROVED" else CheckpointStatus.REJECTED
    
    approval_result = {
        "decision": decision.upper(),
        "approver": approver,
        "comments": comments or "",
        "decided_at": datetime.utcnow().isoformat()
    }
    
    await store.update_checkpoint(checkpoint_id, {
        "status": new_status,
        "approval_result": approval_result
    })
    
    # Reload to get updated state
    checkpoint = await store.load_checkpoint(checkpoint_id)
    logger.info(f"✅ Checkpoint {decision}: {checkpoint_id}")
    
    return checkpoint


# ============================================================================
# Chat Session Management
# ============================================================================

async def save_chat_session(session_id: str, session_data: Dict[str, Any], ttl_seconds: int = 3600) -> bool:
    """
    Save a chat session to Redis.
    
    Args:
        session_id: Unique session identifier
        session_data: Session data containing created_at and history
        ttl_seconds: Time-to-live in seconds (default: 1 hour)
    
    Returns:
        True if saved successfully
    """
    store = get_state_store()
    if not store:
        logger.warning("⚠️  State store not initialized, session not saved")
        return False
    
    # Handle in-memory store
    if isinstance(store, InMemoryStateStore):
        # Store in a simple dict attribute
        if not hasattr(store, '_chat_sessions'):
            store._chat_sessions = {}
        store._chat_sessions[session_id] = session_data
        logger.info(f"💾 Saved chat session to memory: {session_id}")
        return True
    
    # Handle Redis store
    if isinstance(store, RedisStateStore):
        try:
            await store._ensure_connected()
            key = f"{store.key_prefix}chat:{session_id}"
            data = json.dumps(session_data)
            await store._client.setex(key, ttl_seconds, data)
            logger.info(f"💾 Saved chat session to Redis: {session_id} (TTL: {ttl_seconds}s)")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to save chat session: {e}")
            return False
    
    return False


async def get_chat_session(session_id: str) -> Optional[Dict[str, Any]]:
    """
    Load a chat session from Redis.
    
    Args:
        session_id: Unique session identifier
    
    Returns:
        Session data dict or None if not found
    """
    store = get_state_store()
    if not store:
        logger.warning("⚠️  State store not initialized")
        return None
    
    # Handle in-memory store
    if isinstance(store, InMemoryStateStore):
        if not hasattr(store, '_chat_sessions'):
            store._chat_sessions = {}
        session = store._chat_sessions.get(session_id)
        if session:
            logger.info(f"📂 Loaded chat session from memory: {session_id}")
        return session
    
    # Handle Redis store
    if isinstance(store, RedisStateStore):
        try:
            await store._ensure_connected()
            key = f"{store.key_prefix}chat:{session_id}"
            data = await store._client.get(key)
            
            if not data:
                logger.warning(f"⚠️  Chat session not found: {session_id}")
                return None
            
            session_data = json.loads(data)
            logger.info(f"📂 Loaded chat session from Redis: {session_id}")
            return session_data
        except Exception as e:
            logger.error(f"❌ Failed to load chat session: {e}")
            return None
    
    return None


async def delete_chat_session(session_id: str) -> bool:
    """
    Delete a chat session from Redis.
    
    Args:
        session_id: Unique session identifier
    
    Returns:
        True if deleted successfully
    """
    store = get_state_store()
    if not store:
        return False
    
    # Handle in-memory store
    if isinstance(store, InMemoryStateStore):
        if not hasattr(store, '_chat_sessions'):
            store._chat_sessions = {}
        if session_id in store._chat_sessions:
            del store._chat_sessions[session_id]
            logger.info(f"🗑️  Deleted chat session from memory: {session_id}")
            return True
        return False
    
    # Handle Redis store
    if isinstance(store, RedisStateStore):
        try:
            await store._ensure_connected()
            key = f"{store.key_prefix}chat:{session_id}"
            result = await store._client.delete(key)
            logger.info(f"🗑️  Deleted chat session from Redis: {session_id}")
            return result > 0
        except Exception as e:
            logger.error(f"❌ Failed to delete chat session: {e}")
            return False
    
    return False


async def update_chat_history(session_id: str, new_message: Dict[str, Any]) -> bool:
    """
    Add a new message to chat session history.
    
    Args:
        session_id: Unique session identifier
        new_message: Message dict with role, content, timestamp
    
    Returns:
        True if updated successfully
    """
    session = await get_chat_session(session_id)
    if not session:
        logger.warning(f"⚠️  Cannot update history - session not found: {session_id}")
        return False
    
    # Append new message
    if 'history' not in session:
        session['history'] = []
    session['history'].append(new_message)
    
    # Save back with TTL refresh (1 hour)
    return await save_chat_session(session_id, session, ttl_seconds=3600)


async def list_active_chat_sessions() -> List[str]:
    """
    List all active chat sessions.
    
    Returns:
        List of session IDs
    """
    store = get_state_store()
    if not store:
        return []
    
    # Handle in-memory store
    if isinstance(store, InMemoryStateStore):
        if not hasattr(store, '_chat_sessions'):
            return []
        return list(store._chat_sessions.keys())
    
    # Handle Redis store
    if isinstance(store, RedisStateStore):
        try:
            await store._ensure_connected()
            pattern = f"{store.key_prefix}chat:*"
            session_ids = []
            async for key in store._client.scan_iter(match=pattern, count=100):
                # Extract session_id from key
                session_id = key.replace(f"{store.key_prefix}chat:", "")
                session_ids.append(session_id)
            return session_ids
        except Exception as e:
            logger.error(f"❌ Failed to list chat sessions: {e}")
            return []
    
    return []

