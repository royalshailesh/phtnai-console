"""
Artifact Storage System for PHTN.AI Super-Agent Framework

Provides abstraction for storing and retrieving artifacts produced by agents.
Supports multiple storage backends:
- LOCAL: Local filesystem (development)
- S3: Amazon S3 (production AWS)
- GCS: Google Cloud Storage (production GCP)
- AZURE_BLOB: Azure Blob Storage (production Azure)
- INLINE: Base64 encoded in response (small artifacts only)

Features:
- Async operations for non-blocking I/O
- Automatic URI generation
- Checksum verification
- TTL/expiration support
- Presigned URLs for secure access

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import base64
import hashlib
import logging
import os
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field

from .content_types import Artifact, ContentType

logger = logging.getLogger(__name__)


# =============================================================================
# Storage Backend Enum
# =============================================================================

class StorageBackend:
    """Supported storage backends."""
    LOCAL = "LOCAL"
    S3 = "S3"
    GCS = "GCS"
    AZURE_BLOB = "AZURE_BLOB"
    INLINE = "INLINE"
    MEMORY = "MEMORY"  # For testing


# =============================================================================
# Artifact Metadata
# =============================================================================

@dataclass
class ArtifactMetadata:
    """Metadata for a stored artifact."""
    artifact_id: str
    name: str
    uri: str
    content_type: ContentType
    mime_type: str
    size: int
    checksum: str
    version: str = "1.0"
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    expires_at: Optional[str] = None
    storage_backend: str = StorageBackend.LOCAL
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "artifact_id": self.artifact_id,
            "name": self.name,
            "uri": self.uri,
            "content_type": self.content_type.value if isinstance(self.content_type, ContentType) else self.content_type,
            "mime_type": self.mime_type,
            "size": self.size,
            "checksum": self.checksum,
            "version": self.version,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "storage_backend": self.storage_backend,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ArtifactMetadata":
        """Create from dictionary."""
        content_type_str = data.get("content_type", "ARTIFACT")
        try:
            content_type = ContentType(content_type_str)
        except ValueError:
            content_type = ContentType.ARTIFACT
        
        return cls(
            artifact_id=data["artifact_id"],
            name=data["name"],
            uri=data["uri"],
            content_type=content_type,
            mime_type=data.get("mime_type", "application/octet-stream"),
            size=data.get("size", 0),
            checksum=data.get("checksum", ""),
            version=data.get("version", "1.0"),
            created_at=data.get("created_at", datetime.utcnow().isoformat()),
            expires_at=data.get("expires_at"),
            storage_backend=data.get("storage_backend", StorageBackend.LOCAL),
            metadata=data.get("metadata", {})
        )


# =============================================================================
# Base Artifact Store (Abstract)
# =============================================================================

class BaseArtifactStore(ABC):
    """
    Abstract base class for artifact storage.
    
    All storage backends must implement these methods.
    """
    
    @abstractmethod
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """
        Upload artifact data to storage.
        
        Args:
            artifact: Artifact metadata
            data: Binary data to store
            workflow_id: Optional workflow context
            agent_id: Optional agent context
            
        Returns:
            ArtifactMetadata with URI
        """
        pass
    
    @abstractmethod
    async def download(self, uri: str) -> bytes:
        """
        Download artifact data from storage.
        
        Args:
            uri: Artifact URI
            
        Returns:
            Binary data
        """
        pass
    
    @abstractmethod
    async def delete(self, uri: str) -> bool:
        """
        Delete artifact from storage.
        
        Args:
            uri: Artifact URI
            
        Returns:
            True if deleted, False otherwise
        """
        pass
    
    @abstractmethod
    async def exists(self, uri: str) -> bool:
        """
        Check if artifact exists.
        
        Args:
            uri: Artifact URI
            
        Returns:
            True if exists
        """
        pass
    
    @abstractmethod
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """
        List artifacts with optional prefix filter.
        
        Args:
            prefix: URI prefix to filter
            limit: Maximum results
            
        Returns:
            List of ArtifactMetadata
        """
        pass
    
    @abstractmethod
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """
        Get presigned URL for temporary access.
        
        Args:
            uri: Artifact URI
            expires_in: Expiration time in seconds
            
        Returns:
            Presigned URL or None if not supported
        """
        pass
    
    @staticmethod
    def calculate_checksum(data: bytes) -> str:
        """Calculate SHA256 checksum of data."""
        return hashlib.sha256(data).hexdigest()


# =============================================================================
# Local Filesystem Store
# =============================================================================

class LocalArtifactStore(BaseArtifactStore):
    """
    Local filesystem artifact storage for development.
    
    Stores artifacts in a local directory with structured paths:
    {base_path}/{workflow_id}/{agent_id}/{artifact_id}_{name}
    """
    
    def __init__(
        self,
        base_path: str = None,
        base_url: str = None
    ):
        """
        Initialize local store.
        
        Args:
            base_path: Base directory for artifacts (default: ./artifacts)
            base_url: Base URL for accessing artifacts (optional)
        """
        if base_path is None:
            base_path = os.environ.get("ARTIFACT_STORE_PATH", "./artifacts")
        
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        self.base_url = base_url or os.environ.get(
            "ARTIFACT_BASE_URL",
            f"file://{self.base_path.absolute()}"
        )
        
        # In-memory index for fast listing
        self._index: Dict[str, ArtifactMetadata] = {}
        
        logger.info(f"📁 LocalArtifactStore initialized at {self.base_path}")
    
    def _generate_path(
        self,
        artifact: Artifact,
        workflow_id: str = None,
        agent_id: str = None
    ) -> Path:
        """Generate file path for artifact."""
        artifact_id = str(uuid.uuid4())[:8]
        
        # Sanitize name for filesystem
        safe_name = "".join(
            c for c in artifact.name if c.isalnum() or c in "._-"
        ) or "artifact"
        
        # Add extension based on mime type
        ext = self._get_extension(artifact.mimeType)
        filename = f"{artifact_id}_{safe_name}{ext}"
        
        # Build path
        if workflow_id and agent_id:
            path = self.base_path / workflow_id / agent_id / filename
        elif workflow_id:
            path = self.base_path / workflow_id / filename
        else:
            path = self.base_path / filename
        
        return path
    
    def _get_extension(self, mime_type: str) -> str:
        """Get file extension for MIME type."""
        mime_to_ext = {
            "application/pdf": ".pdf",
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/gif": ".gif",
            "image/webp": ".webp",
            "text/html": ".html",
            "text/markdown": ".md",
            "text/plain": ".txt",
            "application/json": ".json",
            "text/csv": ".csv",
            "audio/mpeg": ".mp3",
            "audio/wav": ".wav",
            "video/mp4": ".mp4",
            "video/webm": ".webm",
        }
        return mime_to_ext.get(mime_type, "")
    
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """Upload artifact to local filesystem."""
        file_path = self._generate_path(artifact, workflow_id, agent_id)
        
        # Ensure directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write file
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, file_path.write_bytes, data)
        
        # Generate URI
        uri = f"{self.base_url}/{file_path.relative_to(self.base_path)}"
        
        # Create metadata
        metadata = ArtifactMetadata(
            artifact_id=file_path.stem.split("_")[0],
            name=artifact.name,
            uri=uri,
            content_type=artifact.type,
            mime_type=artifact.mimeType,
            size=len(data),
            checksum=self.calculate_checksum(data),
            version=artifact.version or "1.0",
            storage_backend=StorageBackend.LOCAL,
            metadata={
                "local_path": str(file_path),
                "workflow_id": workflow_id,
                "agent_id": agent_id,
                **artifact.metadata
            }
        )
        
        # Store in index
        self._index[uri] = metadata
        
        # Add OTEL span event for artifact upload
        try:
            from opentelemetry import trace as otel_trace
            current_span = otel_trace.get_current_span()
            if current_span and current_span.is_recording():
                artifact_type = artifact.type.value if hasattr(artifact.type, 'value') else str(artifact.type)
                current_span.add_event(
                    "artifact.uploaded",
                    attributes={
                        "artifact.name": artifact.name,
                        "artifact.type": artifact_type,
                        "artifact.size_bytes": len(data),
                        "artifact.storage_backend": StorageBackend.LOCAL,
                        "artifact.uri_scheme": "file"
                    }
                )
        except Exception:
            pass  # Don't fail upload due to OTEL errors
        
        logger.info(f"📤 Artifact uploaded: {artifact.name} -> {uri} ({len(data)} bytes)")
        
        return metadata
    
    async def download(self, uri: str) -> bytes:
        """Download artifact from local filesystem."""
        # Extract file path from URI
        if uri.startswith("file://"):
            file_path = Path(uri[7:])
        elif uri.startswith(self.base_url):
            relative_path = uri[len(self.base_url):].lstrip("/")
            file_path = self.base_path / relative_path
        else:
            file_path = self.base_path / uri
        
        if not file_path.exists():
            raise FileNotFoundError(f"Artifact not found: {uri}")
        
        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, file_path.read_bytes)
        
        logger.debug(f"📥 Artifact downloaded: {uri} ({len(data)} bytes)")
        
        return data
    
    async def delete(self, uri: str) -> bool:
        """Delete artifact from local filesystem."""
        # Extract file path from URI
        if uri.startswith("file://"):
            file_path = Path(uri[7:])
        elif uri.startswith(self.base_url):
            relative_path = uri[len(self.base_url):].lstrip("/")
            file_path = self.base_path / relative_path
        else:
            file_path = self.base_path / uri
        
        try:
            if file_path.exists():
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, file_path.unlink)
                
                # Remove from index
                if uri in self._index:
                    del self._index[uri]
                
                logger.info(f"🗑️ Artifact deleted: {uri}")
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to delete artifact {uri}: {e}")
            return False
    
    async def exists(self, uri: str) -> bool:
        """Check if artifact exists."""
        if uri.startswith("file://"):
            file_path = Path(uri[7:])
        elif uri.startswith(self.base_url):
            relative_path = uri[len(self.base_url):].lstrip("/")
            file_path = self.base_path / relative_path
        else:
            file_path = self.base_path / uri
        
        return file_path.exists()
    
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """List artifacts with optional prefix filter."""
        results = []
        
        for uri, metadata in self._index.items():
            if prefix and not uri.startswith(prefix):
                continue
            results.append(metadata)
            if len(results) >= limit:
                break
        
        return results
    
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """
        Get presigned URL - for local storage, just returns the URI.
        
        In production, this would generate a time-limited URL.
        """
        # For local storage, we can't really create presigned URLs
        # Just return the file:// URI
        return uri


# =============================================================================
# In-Memory Store (for testing)
# =============================================================================

class MemoryArtifactStore(BaseArtifactStore):
    """
    In-memory artifact storage for testing.
    
    Stores artifacts in memory - not persistent across restarts.
    """
    
    def __init__(self):
        self._storage: Dict[str, bytes] = {}
        self._metadata: Dict[str, ArtifactMetadata] = {}
        logger.info("🧠 MemoryArtifactStore initialized")
    
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """Upload artifact to memory."""
        artifact_id = str(uuid.uuid4())[:8]
        uri = f"memory://{workflow_id or 'default'}/{agent_id or 'agent'}/{artifact_id}_{artifact.name}"
        
        self._storage[uri] = data
        
        metadata = ArtifactMetadata(
            artifact_id=artifact_id,
            name=artifact.name,
            uri=uri,
            content_type=artifact.type,
            mime_type=artifact.mimeType,
            size=len(data),
            checksum=self.calculate_checksum(data),
            version=artifact.version or "1.0",
            storage_backend=StorageBackend.MEMORY,
            metadata=artifact.metadata
        )
        
        self._metadata[uri] = metadata
        
        logger.debug(f"📤 [Memory] Artifact stored: {uri} ({len(data)} bytes)")
        
        return metadata
    
    async def download(self, uri: str) -> bytes:
        """Download artifact from memory."""
        if uri not in self._storage:
            raise FileNotFoundError(f"Artifact not found: {uri}")
        return self._storage[uri]
    
    async def delete(self, uri: str) -> bool:
        """Delete artifact from memory."""
        if uri in self._storage:
            del self._storage[uri]
            if uri in self._metadata:
                del self._metadata[uri]
            return True
        return False
    
    async def exists(self, uri: str) -> bool:
        """Check if artifact exists in memory."""
        return uri in self._storage
    
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """List artifacts in memory."""
        results = []
        for uri, metadata in self._metadata.items():
            if prefix and not uri.startswith(prefix):
                continue
            results.append(metadata)
            if len(results) >= limit:
                break
        return results
    
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """Memory store doesn't support presigned URLs."""
        return None


# =============================================================================
# S3 Artifact Store
# =============================================================================

class S3ArtifactStore(BaseArtifactStore):
    """
    Amazon S3 artifact storage for production.
    
    Requires:
    - boto3 or aioboto3 library
    - AWS credentials configured
    
    Environment variables:
    - ARTIFACT_S3_BUCKET: S3 bucket name
    - ARTIFACT_S3_PREFIX: Optional key prefix
    - ARTIFACT_S3_REGION: AWS region
    """
    
    def __init__(
        self,
        bucket: str = None,
        prefix: str = "",
        region: str = None
    ):
        self.bucket = bucket or os.environ.get("ARTIFACT_S3_BUCKET", "phtn-artifacts")
        self.prefix = prefix or os.environ.get("ARTIFACT_S3_PREFIX", "")
        self.region = region or os.environ.get("ARTIFACT_S3_REGION", "us-east-1")
        
        self._client = None
        self._initialized = False
        
        logger.info(f"☁️ S3ArtifactStore configured: s3://{self.bucket}/{self.prefix}")
    
    async def _get_client(self):
        """Get or create S3 client."""
        if self._client is None:
            try:
                import aioboto3
                session = aioboto3.Session()
                self._client = await session.client("s3", region_name=self.region).__aenter__()
                self._initialized = True
            except ImportError:
                logger.warning("aioboto3 not installed - S3 storage will not work")
                raise ImportError("aioboto3 required for S3 storage. Install with: pip install aioboto3")
        return self._client
    
    def _get_key(self, artifact: Artifact, workflow_id: str = None, agent_id: str = None) -> str:
        """Generate S3 key for artifact."""
        artifact_id = str(uuid.uuid4())[:8]
        safe_name = "".join(c for c in artifact.name if c.isalnum() or c in "._-") or "artifact"
        
        parts = [self.prefix] if self.prefix else []
        if workflow_id:
            parts.append(workflow_id)
        if agent_id:
            parts.append(agent_id)
        parts.append(f"{artifact_id}_{safe_name}")
        
        return "/".join(parts)
    
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """Upload artifact to S3."""
        client = await self._get_client()
        key = self._get_key(artifact, workflow_id, agent_id)
        
        await client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=artifact.mimeType,
            Metadata={
                "artifact_name": artifact.name,
                "artifact_type": artifact.type.value if isinstance(artifact.type, ContentType) else str(artifact.type),
                "workflow_id": workflow_id or "",
                "agent_id": agent_id or "",
            }
        )
        
        uri = f"s3://{self.bucket}/{key}"
        
        metadata = ArtifactMetadata(
            artifact_id=key.split("/")[-1].split("_")[0],
            name=artifact.name,
            uri=uri,
            content_type=artifact.type,
            mime_type=artifact.mimeType,
            size=len(data),
            checksum=self.calculate_checksum(data),
            version=artifact.version or "1.0",
            storage_backend=StorageBackend.S3,
            metadata={
                "s3_key": key,
                "s3_bucket": self.bucket,
                "workflow_id": workflow_id,
                "agent_id": agent_id,
            }
        )
        
        logger.info(f"☁️ Artifact uploaded to S3: {uri} ({len(data)} bytes)")
        
        return metadata
    
    async def download(self, uri: str) -> bytes:
        """Download artifact from S3."""
        client = await self._get_client()
        
        # Parse S3 URI
        if uri.startswith("s3://"):
            parts = uri[5:].split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
        else:
            bucket = self.bucket
            key = uri
        
        response = await client.get_object(Bucket=bucket, Key=key)
        data = await response["Body"].read()
        
        logger.debug(f"☁️ Artifact downloaded from S3: {uri} ({len(data)} bytes)")
        
        return data
    
    async def delete(self, uri: str) -> bool:
        """Delete artifact from S3."""
        client = await self._get_client()
        
        if uri.startswith("s3://"):
            parts = uri[5:].split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
        else:
            bucket = self.bucket
            key = uri
        
        try:
            await client.delete_object(Bucket=bucket, Key=key)
            logger.info(f"☁️ Artifact deleted from S3: {uri}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete S3 artifact {uri}: {e}")
            return False
    
    async def exists(self, uri: str) -> bool:
        """Check if artifact exists in S3."""
        client = await self._get_client()
        
        if uri.startswith("s3://"):
            parts = uri[5:].split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
        else:
            bucket = self.bucket
            key = uri
        
        try:
            await client.head_object(Bucket=bucket, Key=key)
            return True
        except:
            return False
    
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """List artifacts in S3."""
        client = await self._get_client()
        
        response = await client.list_objects_v2(
            Bucket=self.bucket,
            Prefix=f"{self.prefix}/{prefix}" if self.prefix else prefix,
            MaxKeys=limit
        )
        
        results = []
        for obj in response.get("Contents", []):
            results.append(ArtifactMetadata(
                artifact_id=obj["Key"].split("/")[-1].split("_")[0],
                name=obj["Key"].split("/")[-1],
                uri=f"s3://{self.bucket}/{obj['Key']}",
                content_type=ContentType.ARTIFACT,
                mime_type="application/octet-stream",
                size=obj["Size"],
                checksum="",  # Would need to fetch metadata
                storage_backend=StorageBackend.S3
            ))
        
        return results
    
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """Generate presigned URL for S3 object."""
        client = await self._get_client()
        
        if uri.startswith("s3://"):
            parts = uri[5:].split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
        else:
            bucket = self.bucket
            key = uri
        
        url = await client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in
        )
        
        return url


# =============================================================================
# Google Cloud Storage (GCS) Artifact Store
# =============================================================================

class GCSArtifactStore(BaseArtifactStore):
    """
    Google Cloud Storage artifact storage for production.
    
    Requires:
    - google-cloud-storage library
    - GCP credentials configured (GOOGLE_APPLICATION_CREDENTIALS or default credentials)
    
    Environment variables:
    - ARTIFACT_GCS_BUCKET: GCS bucket name
    - ARTIFACT_GCS_PREFIX: Optional key prefix
    - ARTIFACT_GCS_PROJECT: GCP project ID (optional, uses default if not set)
    - GOOGLE_APPLICATION_CREDENTIALS: Path to service account JSON (if not using default credentials)
    """
    
    def __init__(
        self,
        bucket: str = None,
        prefix: str = "",
        project: str = None
    ):
        self.bucket_name = bucket or os.environ.get("ARTIFACT_GCS_BUCKET", "phtn-artifacts")
        self.prefix = prefix or os.environ.get("ARTIFACT_GCS_PREFIX", "")
        self.project = project or os.environ.get("ARTIFACT_GCS_PROJECT")
        
        self._client = None
        self._bucket = None
        self._initialized = False
        
        logger.info(f"☁️ GCSArtifactStore configured: gs://{self.bucket_name}/{self.prefix}")
    
    def _get_client(self):
        """Get or create GCS client (synchronous)."""
        if self._client is None:
            try:
                from google.cloud import storage
                self._client = storage.Client(project=self.project)
                self._bucket = self._client.bucket(self.bucket_name)
                self._initialized = True
                logger.info(f"☁️ GCS client initialized for bucket: {self.bucket_name}")
            except ImportError:
                logger.warning("google-cloud-storage not installed - GCS storage will not work")
                raise ImportError(
                    "google-cloud-storage required for GCS storage. "
                    "Install with: pip install google-cloud-storage"
                )
        return self._client, self._bucket
    
    def _get_blob_name(self, artifact: Artifact, workflow_id: str = None, agent_id: str = None) -> str:
        """Generate GCS blob name for artifact."""
        artifact_id = str(uuid.uuid4())[:8]
        safe_name = "".join(c for c in artifact.name if c.isalnum() or c in "._-") or "artifact"
        
        # Add extension based on mime type
        ext = self._get_extension(artifact.mimeType)
        
        parts = [self.prefix] if self.prefix else []
        if workflow_id:
            parts.append(workflow_id)
        if agent_id:
            parts.append(agent_id)
        parts.append(f"{artifact_id}_{safe_name}{ext}")
        
        return "/".join(filter(None, parts))
    
    def _get_extension(self, mime_type: str) -> str:
        """Get file extension for MIME type."""
        mime_to_ext = {
            "application/pdf": ".pdf",
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/gif": ".gif",
            "image/webp": ".webp",
            "text/html": ".html",
            "text/markdown": ".md",
            "text/plain": ".txt",
            "application/json": ".json",
            "text/csv": ".csv",
            "audio/mpeg": ".mp3",
            "audio/wav": ".wav",
            "video/mp4": ".mp4",
            "video/webm": ".webm",
        }
        return mime_to_ext.get(mime_type, "")
    
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """Upload artifact to GCS."""
        loop = asyncio.get_event_loop()
        
        def _upload():
            client, bucket = self._get_client()
            blob_name = self._get_blob_name(artifact, workflow_id, agent_id)
            blob = bucket.blob(blob_name)
            
            # Set metadata
            blob.metadata = {
                "artifact_name": artifact.name,
                "artifact_type": artifact.type.value if isinstance(artifact.type, ContentType) else str(artifact.type),
                "workflow_id": workflow_id or "",
                "agent_id": agent_id or "",
            }
            
            # Upload
            blob.upload_from_string(data, content_type=artifact.mimeType)
            
            return blob_name
        
        blob_name = await loop.run_in_executor(None, _upload)
        
        uri = f"gs://{self.bucket_name}/{blob_name}"
        
        metadata = ArtifactMetadata(
            artifact_id=blob_name.split("/")[-1].split("_")[0],
            name=artifact.name,
            uri=uri,
            content_type=artifact.type,
            mime_type=artifact.mimeType,
            size=len(data),
            checksum=self.calculate_checksum(data),
            version=artifact.version or "1.0",
            storage_backend=StorageBackend.GCS,
            metadata={
                "gcs_blob": blob_name,
                "gcs_bucket": self.bucket_name,
                "workflow_id": workflow_id,
                "agent_id": agent_id,
            }
        )
        
        # Add OTEL span event for artifact upload
        try:
            from opentelemetry import trace as otel_trace
            current_span = otel_trace.get_current_span()
            if current_span and current_span.is_recording():
                artifact_type = artifact.type.value if hasattr(artifact.type, 'value') else str(artifact.type)
                current_span.add_event(
                    "artifact.uploaded",
                    attributes={
                        "artifact.name": artifact.name,
                        "artifact.type": artifact_type,
                        "artifact.size_bytes": len(data),
                        "artifact.storage_backend": StorageBackend.GCS,
                        "artifact.uri_scheme": "gs"
                    }
                )
        except Exception:
            pass  # Don't fail upload due to OTEL errors
        
        logger.info(f"☁️ Artifact uploaded to GCS: {uri} ({len(data)} bytes)")
        
        return metadata
    
    async def download(self, uri: str) -> bytes:
        """Download artifact from GCS."""
        loop = asyncio.get_event_loop()
        
        def _download():
            client, bucket = self._get_client()
            
            # Parse GCS URI
            if uri.startswith("gs://"):
                parts = uri[5:].split("/", 1)
                bucket_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if bucket_name != self.bucket_name:
                    # Different bucket
                    bucket = client.bucket(bucket_name)
            else:
                blob_name = uri
            
            blob = bucket.blob(blob_name)
            return blob.download_as_bytes()
        
        data = await loop.run_in_executor(None, _download)
        
        logger.debug(f"☁️ Artifact downloaded from GCS: {uri} ({len(data)} bytes)")
        
        return data
    
    async def delete(self, uri: str) -> bool:
        """Delete artifact from GCS."""
        loop = asyncio.get_event_loop()
        
        def _delete():
            client, bucket = self._get_client()
            
            if uri.startswith("gs://"):
                parts = uri[5:].split("/", 1)
                bucket_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if bucket_name != self.bucket_name:
                    bucket = client.bucket(bucket_name)
            else:
                blob_name = uri
            
            blob = bucket.blob(blob_name)
            blob.delete()
            return True
        
        try:
            result = await loop.run_in_executor(None, _delete)
            logger.info(f"☁️ Artifact deleted from GCS: {uri}")
            return result
        except Exception as e:
            logger.error(f"Failed to delete GCS artifact {uri}: {e}")
            return False
    
    async def exists(self, uri: str) -> bool:
        """Check if artifact exists in GCS."""
        loop = asyncio.get_event_loop()
        
        def _exists():
            client, bucket = self._get_client()
            
            if uri.startswith("gs://"):
                parts = uri[5:].split("/", 1)
                bucket_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if bucket_name != self.bucket_name:
                    bucket = client.bucket(bucket_name)
            else:
                blob_name = uri
            
            blob = bucket.blob(blob_name)
            return blob.exists()
        
        return await loop.run_in_executor(None, _exists)
    
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """List artifacts in GCS."""
        loop = asyncio.get_event_loop()
        
        def _list():
            client, bucket = self._get_client()
            
            full_prefix = f"{self.prefix}/{prefix}" if self.prefix else prefix
            blobs = bucket.list_blobs(prefix=full_prefix, max_results=limit)
            
            results = []
            for blob in blobs:
                results.append(ArtifactMetadata(
                    artifact_id=blob.name.split("/")[-1].split("_")[0],
                    name=blob.name.split("/")[-1],
                    uri=f"gs://{self.bucket_name}/{blob.name}",
                    content_type=ContentType.ARTIFACT,
                    mime_type=blob.content_type or "application/octet-stream",
                    size=blob.size or 0,
                    checksum=blob.md5_hash or "",
                    storage_backend=StorageBackend.GCS
                ))
            
            return results
        
        return await loop.run_in_executor(None, _list)
    
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """Generate signed URL for GCS object."""
        loop = asyncio.get_event_loop()
        
        def _get_signed_url():
            client, bucket = self._get_client()
            
            if uri.startswith("gs://"):
                parts = uri[5:].split("/", 1)
                bucket_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if bucket_name != self.bucket_name:
                    bucket = client.bucket(bucket_name)
            else:
                blob_name = uri
            
            blob = bucket.blob(blob_name)
            url = blob.generate_signed_url(
                expiration=timedelta(seconds=expires_in),
                method="GET"
            )
            return url
        
        try:
            return await loop.run_in_executor(None, _get_signed_url)
        except Exception as e:
            logger.error(f"Failed to generate signed URL for {uri}: {e}")
            return None


# =============================================================================
# Azure Blob Storage Artifact Store
# =============================================================================

class AzureBlobArtifactStore(BaseArtifactStore):
    """
    Azure Blob Storage artifact storage for production.
    
    Requires:
    - azure-storage-blob library
    - Azure credentials configured
    
    Environment variables:
    - ARTIFACT_AZURE_CONNECTION_STRING: Azure Storage connection string (preferred)
    - ARTIFACT_AZURE_ACCOUNT_NAME: Storage account name (if not using connection string)
    - ARTIFACT_AZURE_ACCOUNT_KEY: Storage account key (if not using connection string)
    - ARTIFACT_AZURE_CONTAINER: Container name
    - ARTIFACT_AZURE_PREFIX: Optional blob prefix
    - ARTIFACT_AZURE_SAS_TOKEN: SAS token (alternative to account key)
    """
    
    def __init__(
        self,
        connection_string: str = None,
        account_name: str = None,
        account_key: str = None,
        container: str = None,
        prefix: str = "",
        sas_token: str = None
    ):
        self.connection_string = connection_string or os.environ.get("ARTIFACT_AZURE_CONNECTION_STRING")
        self.account_name = account_name or os.environ.get("ARTIFACT_AZURE_ACCOUNT_NAME")
        self.account_key = account_key or os.environ.get("ARTIFACT_AZURE_ACCOUNT_KEY")
        self.sas_token = sas_token or os.environ.get("ARTIFACT_AZURE_SAS_TOKEN")
        self.container_name = container or os.environ.get("ARTIFACT_AZURE_CONTAINER", "phtn-artifacts")
        self.prefix = prefix or os.environ.get("ARTIFACT_AZURE_PREFIX", "")
        
        self._client = None
        self._container_client = None
        self._initialized = False
        
        logger.info(f"☁️ AzureBlobArtifactStore configured: azure://{self.container_name}/{self.prefix}")
    
    def _get_client(self):
        """Get or create Azure Blob client (synchronous)."""
        if self._client is None:
            try:
                from azure.storage.blob import BlobServiceClient, ContainerClient
                
                if self.connection_string:
                    self._client = BlobServiceClient.from_connection_string(self.connection_string)
                elif self.account_name and self.account_key:
                    account_url = f"https://{self.account_name}.blob.core.windows.net"
                    self._client = BlobServiceClient(account_url=account_url, credential=self.account_key)
                elif self.account_name and self.sas_token:
                    account_url = f"https://{self.account_name}.blob.core.windows.net"
                    self._client = BlobServiceClient(account_url=account_url, credential=self.sas_token)
                else:
                    raise ValueError(
                        "Azure Blob credentials not configured. "
                        "Set ARTIFACT_AZURE_CONNECTION_STRING or "
                        "ARTIFACT_AZURE_ACCOUNT_NAME + ARTIFACT_AZURE_ACCOUNT_KEY"
                    )
                
                self._container_client = self._client.get_container_client(self.container_name)
                
                # Try to create container if it doesn't exist
                try:
                    self._container_client.create_container()
                    logger.info(f"☁️ Created Azure container: {self.container_name}")
                except Exception:
                    pass  # Container already exists
                
                self._initialized = True
                logger.info(f"☁️ Azure Blob client initialized for container: {self.container_name}")
                
            except ImportError:
                logger.warning("azure-storage-blob not installed - Azure Blob storage will not work")
                raise ImportError(
                    "azure-storage-blob required for Azure Blob storage. "
                    "Install with: pip install azure-storage-blob"
                )
        
        return self._client, self._container_client
    
    def _get_blob_name(self, artifact: Artifact, workflow_id: str = None, agent_id: str = None) -> str:
        """Generate Azure blob name for artifact."""
        artifact_id = str(uuid.uuid4())[:8]
        safe_name = "".join(c for c in artifact.name if c.isalnum() or c in "._-") or "artifact"
        
        # Add extension based on mime type
        ext = self._get_extension(artifact.mimeType)
        
        parts = [self.prefix] if self.prefix else []
        if workflow_id:
            parts.append(workflow_id)
        if agent_id:
            parts.append(agent_id)
        parts.append(f"{artifact_id}_{safe_name}{ext}")
        
        return "/".join(filter(None, parts))
    
    def _get_extension(self, mime_type: str) -> str:
        """Get file extension for MIME type."""
        mime_to_ext = {
            "application/pdf": ".pdf",
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/gif": ".gif",
            "image/webp": ".webp",
            "text/html": ".html",
            "text/markdown": ".md",
            "text/plain": ".txt",
            "application/json": ".json",
            "text/csv": ".csv",
            "audio/mpeg": ".mp3",
            "audio/wav": ".wav",
            "video/mp4": ".mp4",
            "video/webm": ".webm",
        }
        return mime_to_ext.get(mime_type, "")
    
    async def upload(
        self,
        artifact: Artifact,
        data: bytes,
        workflow_id: str = None,
        agent_id: str = None
    ) -> ArtifactMetadata:
        """Upload artifact to Azure Blob Storage."""
        loop = asyncio.get_event_loop()
        
        def _upload():
            client, container = self._get_client()
            blob_name = self._get_blob_name(artifact, workflow_id, agent_id)
            blob_client = container.get_blob_client(blob_name)
            
            # Upload with metadata
            blob_client.upload_blob(
                data,
                overwrite=True,
                content_settings={
                    "content_type": artifact.mimeType
                },
                metadata={
                    "artifact_name": artifact.name,
                    "artifact_type": artifact.type.value if isinstance(artifact.type, ContentType) else str(artifact.type),
                    "workflow_id": workflow_id or "",
                    "agent_id": agent_id or "",
                }
            )
            
            return blob_name
        
        blob_name = await loop.run_in_executor(None, _upload)
        
        uri = f"azure://{self.container_name}/{blob_name}"
        
        metadata = ArtifactMetadata(
            artifact_id=blob_name.split("/")[-1].split("_")[0],
            name=artifact.name,
            uri=uri,
            content_type=artifact.type,
            mime_type=artifact.mimeType,
            size=len(data),
            checksum=self.calculate_checksum(data),
            version=artifact.version or "1.0",
            storage_backend=StorageBackend.AZURE_BLOB,
            metadata={
                "azure_blob": blob_name,
                "azure_container": self.container_name,
                "workflow_id": workflow_id,
                "agent_id": agent_id,
            }
        )
        
        # Add OTEL span event for artifact upload
        try:
            from opentelemetry import trace as otel_trace
            current_span = otel_trace.get_current_span()
            if current_span and current_span.is_recording():
                artifact_type = artifact.type.value if hasattr(artifact.type, 'value') else str(artifact.type)
                current_span.add_event(
                    "artifact.uploaded",
                    attributes={
                        "artifact.name": artifact.name,
                        "artifact.type": artifact_type,
                        "artifact.size_bytes": len(data),
                        "artifact.storage_backend": StorageBackend.AZURE_BLOB,
                        "artifact.uri_scheme": "azure"
                    }
                )
        except Exception:
            pass  # Don't fail upload due to OTEL errors
        
        logger.info(f"☁️ Artifact uploaded to Azure: {uri} ({len(data)} bytes)")
        
        return metadata
    
    async def download(self, uri: str) -> bytes:
        """Download artifact from Azure Blob Storage."""
        loop = asyncio.get_event_loop()
        
        def _download():
            client, container = self._get_client()
            
            # Parse Azure URI
            if uri.startswith("azure://"):
                parts = uri[8:].split("/", 1)
                container_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if container_name != self.container_name:
                    container = client.get_container_client(container_name)
            else:
                blob_name = uri
            
            blob_client = container.get_blob_client(blob_name)
            return blob_client.download_blob().readall()
        
        data = await loop.run_in_executor(None, _download)
        
        logger.debug(f"☁️ Artifact downloaded from Azure: {uri} ({len(data)} bytes)")
        
        return data
    
    async def delete(self, uri: str) -> bool:
        """Delete artifact from Azure Blob Storage."""
        loop = asyncio.get_event_loop()
        
        def _delete():
            client, container = self._get_client()
            
            if uri.startswith("azure://"):
                parts = uri[8:].split("/", 1)
                container_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if container_name != self.container_name:
                    container = client.get_container_client(container_name)
            else:
                blob_name = uri
            
            blob_client = container.get_blob_client(blob_name)
            blob_client.delete_blob()
            return True
        
        try:
            result = await loop.run_in_executor(None, _delete)
            logger.info(f"☁️ Artifact deleted from Azure: {uri}")
            return result
        except Exception as e:
            logger.error(f"Failed to delete Azure artifact {uri}: {e}")
            return False
    
    async def exists(self, uri: str) -> bool:
        """Check if artifact exists in Azure Blob Storage."""
        loop = asyncio.get_event_loop()
        
        def _exists():
            client, container = self._get_client()
            
            if uri.startswith("azure://"):
                parts = uri[8:].split("/", 1)
                container_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
                if container_name != self.container_name:
                    container = client.get_container_client(container_name)
            else:
                blob_name = uri
            
            blob_client = container.get_blob_client(blob_name)
            return blob_client.exists()
        
        return await loop.run_in_executor(None, _exists)
    
    async def list(self, prefix: str = "", limit: int = 100) -> List[ArtifactMetadata]:
        """List artifacts in Azure Blob Storage."""
        loop = asyncio.get_event_loop()
        
        def _list():
            client, container = self._get_client()
            
            full_prefix = f"{self.prefix}/{prefix}" if self.prefix else prefix
            blobs = container.list_blobs(name_starts_with=full_prefix)
            
            results = []
            count = 0
            for blob in blobs:
                if count >= limit:
                    break
                results.append(ArtifactMetadata(
                    artifact_id=blob.name.split("/")[-1].split("_")[0],
                    name=blob.name.split("/")[-1],
                    uri=f"azure://{self.container_name}/{blob.name}",
                    content_type=ContentType.ARTIFACT,
                    mime_type=blob.content_settings.content_type if blob.content_settings else "application/octet-stream",
                    size=blob.size or 0,
                    checksum=blob.content_settings.content_md5.hex() if blob.content_settings and blob.content_settings.content_md5 else "",
                    storage_backend=StorageBackend.AZURE_BLOB
                ))
                count += 1
            
            return results
        
        return await loop.run_in_executor(None, _list)
    
    async def get_presigned_url(
        self,
        uri: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """Generate SAS URL for Azure blob."""
        loop = asyncio.get_event_loop()
        
        def _get_sas_url():
            from azure.storage.blob import generate_blob_sas, BlobSasPermissions
            
            client, container = self._get_client()
            
            if uri.startswith("azure://"):
                parts = uri[8:].split("/", 1)
                container_name = parts[0]
                blob_name = parts[1] if len(parts) > 1 else ""
            else:
                container_name = self.container_name
                blob_name = uri
            
            # Generate SAS token
            sas_token = generate_blob_sas(
                account_name=self.account_name,
                container_name=container_name,
                blob_name=blob_name,
                account_key=self.account_key,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.utcnow() + timedelta(seconds=expires_in)
            )
            
            # Construct full URL
            url = f"https://{self.account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"
            return url
        
        try:
            return await loop.run_in_executor(None, _get_sas_url)
        except Exception as e:
            logger.error(f"Failed to generate SAS URL for {uri}: {e}")
            return None


# =============================================================================
# Artifact Store Factory
# =============================================================================

_artifact_store: Optional[BaseArtifactStore] = None


def create_artifact_store(
    backend: str = None,
    config: Dict[str, Any] = None
) -> BaseArtifactStore:
    """
    Create artifact store based on backend type.
    
    Args:
        backend: Storage backend type (LOCAL, S3, GCS, AZURE_BLOB, MEMORY)
        config: Backend-specific configuration
        
    Returns:
        Configured BaseArtifactStore instance
        
    Environment Variables:
        ARTIFACT_STORAGE_BACKEND: Default backend type if not specified
        
        For LOCAL:
            ARTIFACT_STORE_PATH: Base path for local artifacts
            ARTIFACT_BASE_URL: Base URL for accessing artifacts
        
        For S3:
            ARTIFACT_S3_BUCKET: S3 bucket name
            ARTIFACT_S3_PREFIX: Optional key prefix
            ARTIFACT_S3_REGION: AWS region
        
        For GCS:
            ARTIFACT_GCS_BUCKET: GCS bucket name
            ARTIFACT_GCS_PREFIX: Optional key prefix
            ARTIFACT_GCS_PROJECT: GCP project ID
            GOOGLE_APPLICATION_CREDENTIALS: Path to service account JSON
        
        For AZURE_BLOB:
            ARTIFACT_AZURE_CONNECTION_STRING: Azure Storage connection string
            ARTIFACT_AZURE_ACCOUNT_NAME: Storage account name
            ARTIFACT_AZURE_ACCOUNT_KEY: Storage account key
            ARTIFACT_AZURE_CONTAINER: Container name
            ARTIFACT_AZURE_PREFIX: Optional blob prefix
            ARTIFACT_AZURE_SAS_TOKEN: SAS token (alternative to account key)
    """
    if backend is None:
        backend = os.environ.get("ARTIFACT_STORAGE_BACKEND", StorageBackend.LOCAL)
    
    # Normalize backend name
    backend = backend.upper() if isinstance(backend, str) else backend
    
    config = config or {}
    
    logger.info(f"🏗️ Creating artifact store with backend: {backend}")
    
    if backend == StorageBackend.LOCAL or backend == "LOCAL":
        return LocalArtifactStore(
            base_path=config.get("base_path"),
            base_url=config.get("base_url")
        )
    
    if backend == StorageBackend.MEMORY or backend == "MEMORY":
        return MemoryArtifactStore()
    
    if backend == StorageBackend.S3 or backend == "S3":
        return S3ArtifactStore(
            bucket=config.get("bucket"),
            prefix=config.get("prefix", ""),
            region=config.get("region")
        )
    
    if backend == StorageBackend.GCS or backend == "GCS":
        return GCSArtifactStore(
            bucket=config.get("bucket"),
            prefix=config.get("prefix", ""),
            project=config.get("project")
        )
    
    if backend == StorageBackend.AZURE_BLOB or backend == "AZURE_BLOB" or backend == "AZURE":
        return AzureBlobArtifactStore(
            connection_string=config.get("connection_string"),
            account_name=config.get("account_name"),
            account_key=config.get("account_key"),
            container=config.get("container"),
            prefix=config.get("prefix", ""),
            sas_token=config.get("sas_token")
        )
    
    # Default to local
    logger.warning(f"Unknown artifact storage backend '{backend}', using LOCAL")
    return LocalArtifactStore()


def initialize_artifact_store(
    backend: str = None,
    config: Dict[str, Any] = None
) -> BaseArtifactStore:
    """
    Initialize global artifact store.
    
    Args:
        backend: Storage backend type
        config: Backend-specific configuration
        
    Returns:
        Initialized artifact store
    """
    global _artifact_store
    _artifact_store = create_artifact_store(backend, config)
    logger.info(f"✅ Artifact store initialized: {type(_artifact_store).__name__}")
    return _artifact_store


def get_artifact_store() -> BaseArtifactStore:
    """
    Get global artifact store instance.
    
    Returns:
        Artifact store (initializes local store if not set)
    """
    global _artifact_store
    if _artifact_store is None:
        _artifact_store = create_artifact_store()
    return _artifact_store


# =============================================================================
# Convenience Functions
# =============================================================================

async def upload_artifact(
    name: str,
    data: bytes,
    content_type: ContentType = ContentType.ARTIFACT,
    mime_type: str = "application/octet-stream",
    workflow_id: str = None,
    agent_id: str = None
) -> ArtifactMetadata:
    """
    Convenience function to upload an artifact.
    
    Args:
        name: Artifact name
        data: Binary data
        content_type: Content type
        mime_type: MIME type
        workflow_id: Optional workflow context
        agent_id: Optional agent context
        
    Returns:
        ArtifactMetadata with URI
    """
    store = get_artifact_store()
    artifact = Artifact(
        name=name,
        type=content_type,
        mimeType=mime_type
    )
    return await store.upload(artifact, data, workflow_id, agent_id)


async def download_artifact(uri: str) -> bytes:
    """
    Convenience function to download an artifact.
    
    Args:
        uri: Artifact URI
        
    Returns:
        Binary data
    """
    store = get_artifact_store()
    return await store.download(uri)


# =============================================================================
# Artifact Lifecycle Management
# =============================================================================

class ArtifactLifecycleState(str):
    """Artifact lifecycle states."""
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    EXPIRING = "EXPIRING"  # Within warning threshold of expiration
    EXPIRED = "EXPIRED"
    DELETED = "DELETED"
    ARCHIVED = "ARCHIVED"


@dataclass
class ArtifactRegistryEntry:
    """
    Registry entry for tracking artifact lifecycle.
    
    Stored in Redis or in-memory for lifecycle management.
    """
    artifact_id: str
    uri: str
    name: str
    content_type: str
    mime_type: str
    size: int
    checksum: str
    
    # Lifecycle metadata
    state: str = ArtifactLifecycleState.CREATED
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    expires_at: Optional[str] = None
    ttl_seconds: Optional[int] = None
    last_accessed_at: Optional[str] = None
    access_count: int = 0
    
    # Ownership
    execution_id: Optional[str] = None
    workflow_id: Optional[str] = None
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    
    # Storage info
    storage_backend: str = StorageBackend.LOCAL
    version: str = "1.0"
    
    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "artifact_id": self.artifact_id,
            "uri": self.uri,
            "name": self.name,
            "content_type": self.content_type,
            "mime_type": self.mime_type,
            "size": self.size,
            "checksum": self.checksum,
            "state": self.state,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "ttl_seconds": self.ttl_seconds,
            "last_accessed_at": self.last_accessed_at,
            "access_count": self.access_count,
            "execution_id": self.execution_id,
            "workflow_id": self.workflow_id,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "storage_backend": self.storage_backend,
            "version": self.version,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ArtifactRegistryEntry":
        """Create from dictionary."""
        return cls(
            artifact_id=data["artifact_id"],
            uri=data["uri"],
            name=data["name"],
            content_type=data.get("content_type", "ARTIFACT"),
            mime_type=data.get("mime_type", "application/octet-stream"),
            size=data.get("size", 0),
            checksum=data.get("checksum", ""),
            state=data.get("state", ArtifactLifecycleState.CREATED),
            created_at=data.get("created_at", datetime.utcnow().isoformat()),
            expires_at=data.get("expires_at"),
            ttl_seconds=data.get("ttl_seconds"),
            last_accessed_at=data.get("last_accessed_at"),
            access_count=data.get("access_count", 0),
            execution_id=data.get("execution_id"),
            workflow_id=data.get("workflow_id"),
            agent_id=data.get("agent_id"),
            agent_name=data.get("agent_name"),
            storage_backend=data.get("storage_backend", StorageBackend.LOCAL),
            version=data.get("version", "1.0"),
            metadata=data.get("metadata", {})
        )
    
    def is_expired(self) -> bool:
        """Check if artifact has expired."""
        if not self.expires_at:
            return False
        try:
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            return datetime.utcnow() > expires.replace(tzinfo=None)
        except Exception:
            return False
    
    def time_to_expiry_seconds(self) -> Optional[int]:
        """Get seconds until expiration."""
        if not self.expires_at:
            return None
        try:
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            delta = expires.replace(tzinfo=None) - datetime.utcnow()
            return max(0, int(delta.total_seconds()))
        except Exception:
            return None


class ArtifactLifecycleManager:
    """
    Manages artifact lifecycle including TTL, expiration, and cleanup.
    
    Features:
    - Artifact registry (in-memory or Redis)
    - TTL-based expiration
    - Automatic cleanup of expired artifacts
    - Access tracking
    - Lifecycle state transitions
    - OTEL metrics and events
    
    Storage Options:
    - In-memory: For development/testing (session-scoped)
    - Redis: For production (persistent across restarts)
    
    Usage:
        manager = ArtifactLifecycleManager(
            artifact_store=get_artifact_store(),
            use_redis=True,
            default_ttl_seconds=3600
        )
        
        # Register artifact
        entry = await manager.register_artifact(
            artifact_id="art-001",
            uri="s3://bucket/artifacts/art-001.pdf",
            name="itinerary.pdf",
            ttl_seconds=7200
        )
        
        # Track access
        await manager.record_access(artifact_id="art-001")
        
        # Cleanup expired
        deleted = await manager.cleanup_expired()
    """
    
    def __init__(
        self,
        artifact_store: BaseArtifactStore = None,
        use_redis: bool = False,
        redis_client = None,
        redis_prefix: str = "phtn:artifact:",
        default_ttl_seconds: int = 3600,  # 1 hour default
        expiry_warning_threshold: float = 0.1,  # Warn when 10% time remaining
        cleanup_interval_seconds: int = 300,  # 5 minutes
        max_artifacts_per_execution: int = 100
    ):
        """
        Initialize lifecycle manager.
        
        Args:
            artifact_store: Artifact storage backend
            use_redis: Use Redis for registry (vs in-memory)
            redis_client: Redis client instance (if use_redis=True)
            redis_prefix: Key prefix for Redis storage
            default_ttl_seconds: Default TTL for artifacts
            expiry_warning_threshold: Fraction of TTL remaining to trigger warning
            cleanup_interval_seconds: How often to run cleanup
            max_artifacts_per_execution: Max artifacts per workflow execution
        """
        self.artifact_store = artifact_store or get_artifact_store()
        self.use_redis = use_redis
        self.redis_client = redis_client
        self.redis_prefix = redis_prefix
        self.default_ttl_seconds = default_ttl_seconds
        self.expiry_warning_threshold = expiry_warning_threshold
        self.cleanup_interval_seconds = cleanup_interval_seconds
        self.max_artifacts_per_execution = max_artifacts_per_execution
        
        # In-memory registry (used if not using Redis)
        self._registry: Dict[str, ArtifactRegistryEntry] = {}
        
        # Execution-to-artifacts mapping
        self._execution_artifacts: Dict[str, List[str]] = {}
        
        # Cleanup task
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False
        
        # Statistics
        self._stats = {
            "total_registered": 0,
            "total_deleted": 0,
            "total_expired": 0,
            "total_accessed": 0,
            "cleanup_runs": 0,
            "last_cleanup_at": None
        }
        
        logger.info(
            f"📦 ArtifactLifecycleManager initialized "
            f"(redis={use_redis}, ttl={default_ttl_seconds}s, cleanup_interval={cleanup_interval_seconds}s)"
        )
    
    async def start(self):
        """Start the lifecycle manager (begins cleanup scheduler)."""
        if self._running:
            return
        
        self._running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info("🚀 Artifact lifecycle manager started")
    
    async def stop(self):
        """Stop the lifecycle manager."""
        self._running = False
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        logger.info("🛑 Artifact lifecycle manager stopped")
    
    async def _cleanup_loop(self):
        """Background task to cleanup expired artifacts."""
        while self._running:
            try:
                await asyncio.sleep(self.cleanup_interval_seconds)
                deleted_count = await self.cleanup_expired()
                self._stats["cleanup_runs"] += 1
                self._stats["last_cleanup_at"] = datetime.utcnow().isoformat()
                
                if deleted_count > 0:
                    logger.info(f"🧹 Cleanup: Deleted {deleted_count} expired artifacts")
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"❌ Cleanup error: {e}")
    
    # =========================================================================
    # Registry Operations
    # =========================================================================
    
    async def register_artifact(
        self,
        artifact_id: str,
        uri: str,
        name: str,
        content_type: str = "ARTIFACT",
        mime_type: str = "application/octet-stream",
        size: int = 0,
        checksum: str = "",
        ttl_seconds: int = None,
        execution_id: str = None,
        workflow_id: str = None,
        agent_id: str = None,
        agent_name: str = None,
        metadata: Dict[str, Any] = None
    ) -> ArtifactRegistryEntry:
        """
        Register an artifact in the lifecycle registry.
        
        Args:
            artifact_id: Unique artifact ID
            uri: Storage URI
            name: Human-readable name
            content_type: Content type
            mime_type: MIME type
            size: Size in bytes
            checksum: SHA256 checksum
            ttl_seconds: Time-to-live (None = no expiration)
            execution_id: Owning execution ID
            workflow_id: Owning workflow ID
            agent_id: Creating agent ID
            agent_name: Creating agent name
            metadata: Additional metadata
            
        Returns:
            Registry entry
        """
        ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl_seconds
        expires_at = None
        if ttl > 0:
            expires_at = (datetime.utcnow() + timedelta(seconds=ttl)).isoformat()
        
        entry = ArtifactRegistryEntry(
            artifact_id=artifact_id,
            uri=uri,
            name=name,
            content_type=content_type,
            mime_type=mime_type,
            size=size,
            checksum=checksum,
            state=ArtifactLifecycleState.ACTIVE,
            expires_at=expires_at,
            ttl_seconds=ttl if ttl > 0 else None,
            execution_id=execution_id,
            workflow_id=workflow_id,
            agent_id=agent_id,
            agent_name=agent_name,
            storage_backend=type(self.artifact_store).__name__.replace("ArtifactStore", "").upper(),
            metadata=metadata or {}
        )
        
        # Store in registry
        await self._save_entry(entry)
        
        # Track by execution
        if execution_id:
            if execution_id not in self._execution_artifacts:
                self._execution_artifacts[execution_id] = []
            self._execution_artifacts[execution_id].append(artifact_id)
            
            # Check limit
            if len(self._execution_artifacts[execution_id]) > self.max_artifacts_per_execution:
                logger.warning(
                    f"⚠️ Execution {execution_id} has {len(self._execution_artifacts[execution_id])} "
                    f"artifacts (limit: {self.max_artifacts_per_execution})"
                )
        
        self._stats["total_registered"] += 1
        
        logger.debug(
            f"📦 Artifact registered: {artifact_id} ({name}) "
            f"expires_at={expires_at}, execution={execution_id}"
        )
        
        return entry
    
    async def get_artifact(self, artifact_id: str) -> Optional[ArtifactRegistryEntry]:
        """Get artifact registry entry."""
        entry = await self._load_entry(artifact_id)
        
        if entry and entry.is_expired():
            entry.state = ArtifactLifecycleState.EXPIRED
            await self._save_entry(entry)
        
        return entry
    
    async def record_access(self, artifact_id: str) -> Optional[ArtifactRegistryEntry]:
        """Record artifact access (updates last_accessed_at and access_count)."""
        entry = await self._load_entry(artifact_id)
        
        if not entry:
            return None
        
        entry.last_accessed_at = datetime.utcnow().isoformat()
        entry.access_count += 1
        
        # Check expiry warning
        ttl_remaining = entry.time_to_expiry_seconds()
        if ttl_remaining is not None and entry.ttl_seconds:
            if ttl_remaining < entry.ttl_seconds * self.expiry_warning_threshold:
                entry.state = ArtifactLifecycleState.EXPIRING
                logger.warning(
                    f"⚠️ Artifact {artifact_id} expiring soon: {ttl_remaining}s remaining"
                )
        
        await self._save_entry(entry)
        self._stats["total_accessed"] += 1
        
        return entry
    
    async def extend_ttl(
        self, 
        artifact_id: str, 
        additional_seconds: int
    ) -> Optional[ArtifactRegistryEntry]:
        """Extend artifact TTL."""
        entry = await self._load_entry(artifact_id)
        
        if not entry:
            return None
        
        if entry.expires_at:
            current_expiry = datetime.fromisoformat(entry.expires_at.replace("Z", "+00:00"))
            new_expiry = current_expiry.replace(tzinfo=None) + timedelta(seconds=additional_seconds)
            entry.expires_at = new_expiry.isoformat()
            entry.state = ArtifactLifecycleState.ACTIVE
            
            logger.info(f"⏰ Extended TTL for {artifact_id}: new expiry={entry.expires_at}")
        
        await self._save_entry(entry)
        return entry
    
    async def delete_artifact(self, artifact_id: str, delete_from_storage: bool = True) -> bool:
        """
        Delete artifact from registry and optionally from storage.
        
        Args:
            artifact_id: Artifact ID
            delete_from_storage: Also delete from storage backend
            
        Returns:
            True if deleted
        """
        entry = await self._load_entry(artifact_id)
        
        if not entry:
            return False
        
        # Delete from storage
        if delete_from_storage:
            try:
                await self.artifact_store.delete(entry.uri)
                logger.debug(f"🗑️ Deleted artifact from storage: {entry.uri}")
            except Exception as e:
                logger.error(f"❌ Failed to delete artifact from storage: {e}")
        
        # Update state and remove from registry
        entry.state = ArtifactLifecycleState.DELETED
        await self._delete_entry(artifact_id)
        
        # Remove from execution tracking
        if entry.execution_id and entry.execution_id in self._execution_artifacts:
            if artifact_id in self._execution_artifacts[entry.execution_id]:
                self._execution_artifacts[entry.execution_id].remove(artifact_id)
        
        self._stats["total_deleted"] += 1
        
        logger.info(f"🗑️ Artifact deleted: {artifact_id}")
        return True
    
    async def cleanup_expired(self) -> int:
        """
        Cleanup all expired artifacts.
        
        Returns:
            Number of artifacts deleted
        """
        deleted_count = 0
        expired_entries = await self._get_expired_entries()
        
        for entry in expired_entries:
            try:
                await self.delete_artifact(entry.artifact_id, delete_from_storage=True)
                deleted_count += 1
                self._stats["total_expired"] += 1
            except Exception as e:
                logger.error(f"❌ Failed to cleanup artifact {entry.artifact_id}: {e}")
        
        return deleted_count
    
    async def cleanup_execution(self, execution_id: str) -> int:
        """
        Cleanup all artifacts for a specific execution.
        
        Args:
            execution_id: Execution ID
            
        Returns:
            Number of artifacts deleted
        """
        deleted_count = 0
        
        artifact_ids = self._execution_artifacts.get(execution_id, []).copy()
        
        for artifact_id in artifact_ids:
            try:
                await self.delete_artifact(artifact_id, delete_from_storage=True)
                deleted_count += 1
            except Exception as e:
                logger.error(f"❌ Failed to cleanup artifact {artifact_id}: {e}")
        
        # Remove execution tracking
        if execution_id in self._execution_artifacts:
            del self._execution_artifacts[execution_id]
        
        logger.info(f"🧹 Cleaned up {deleted_count} artifacts for execution {execution_id}")
        return deleted_count
    
    async def list_artifacts(
        self,
        execution_id: str = None,
        workflow_id: str = None,
        agent_name: str = None,
        state: str = None,
        include_expired: bool = False
    ) -> List[ArtifactRegistryEntry]:
        """
        List artifacts with optional filters.
        
        Args:
            execution_id: Filter by execution
            workflow_id: Filter by workflow
            agent_name: Filter by agent
            state: Filter by lifecycle state
            include_expired: Include expired artifacts
            
        Returns:
            List of matching entries
        """
        entries = await self._get_all_entries()
        
        results = []
        for entry in entries:
            # Apply filters
            if execution_id and entry.execution_id != execution_id:
                continue
            if workflow_id and entry.workflow_id != workflow_id:
                continue
            if agent_name and entry.agent_name != agent_name:
                continue
            if state and entry.state != state:
                continue
            if not include_expired and entry.is_expired():
                continue
            
            results.append(entry)
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get lifecycle manager statistics."""
        return {
            **self._stats,
            "registry_size": len(self._registry),
            "active_executions": len(self._execution_artifacts),
            "use_redis": self.use_redis,
            "default_ttl_seconds": self.default_ttl_seconds,
            "cleanup_interval_seconds": self.cleanup_interval_seconds
        }
    
    # =========================================================================
    # Storage Backend (In-Memory or Redis)
    # =========================================================================
    
    async def _save_entry(self, entry: ArtifactRegistryEntry):
        """Save entry to registry."""
        if self.use_redis and self.redis_client:
            import json
            key = f"{self.redis_prefix}{entry.artifact_id}"
            ttl = entry.ttl_seconds or self.default_ttl_seconds
            await self.redis_client.set(
                key, 
                json.dumps(entry.to_dict()),
                ex=ttl if ttl > 0 else None
            )
        else:
            self._registry[entry.artifact_id] = entry
    
    async def _load_entry(self, artifact_id: str) -> Optional[ArtifactRegistryEntry]:
        """Load entry from registry."""
        if self.use_redis and self.redis_client:
            import json
            key = f"{self.redis_prefix}{artifact_id}"
            data = await self.redis_client.get(key)
            if data:
                return ArtifactRegistryEntry.from_dict(json.loads(data))
            return None
        else:
            return self._registry.get(artifact_id)
    
    async def _delete_entry(self, artifact_id: str):
        """Delete entry from registry."""
        if self.use_redis and self.redis_client:
            key = f"{self.redis_prefix}{artifact_id}"
            await self.redis_client.delete(key)
        else:
            if artifact_id in self._registry:
                del self._registry[artifact_id]
    
    async def _get_all_entries(self) -> List[ArtifactRegistryEntry]:
        """Get all entries from registry."""
        if self.use_redis and self.redis_client:
            import json
            keys = await self.redis_client.keys(f"{self.redis_prefix}*")
            entries = []
            for key in keys:
                data = await self.redis_client.get(key)
                if data:
                    entries.append(ArtifactRegistryEntry.from_dict(json.loads(data)))
            return entries
        else:
            return list(self._registry.values())
    
    async def _get_expired_entries(self) -> List[ArtifactRegistryEntry]:
        """Get all expired entries."""
        all_entries = await self._get_all_entries()
        return [e for e in all_entries if e.is_expired()]


# =============================================================================
# Global Lifecycle Manager
# =============================================================================

_lifecycle_manager: Optional[ArtifactLifecycleManager] = None


def initialize_lifecycle_manager(
    artifact_store: BaseArtifactStore = None,
    use_redis: bool = False,
    redis_client = None,
    default_ttl_seconds: int = 3600
) -> ArtifactLifecycleManager:
    """
    Initialize global artifact lifecycle manager.
    
    Args:
        artifact_store: Artifact storage backend
        use_redis: Use Redis for registry
        redis_client: Redis client instance
        default_ttl_seconds: Default TTL
        
    Returns:
        Initialized lifecycle manager
    """
    global _lifecycle_manager
    _lifecycle_manager = ArtifactLifecycleManager(
        artifact_store=artifact_store,
        use_redis=use_redis,
        redis_client=redis_client,
        default_ttl_seconds=default_ttl_seconds
    )
    logger.info("✅ Artifact lifecycle manager initialized")
    return _lifecycle_manager


def get_lifecycle_manager() -> Optional[ArtifactLifecycleManager]:
    """Get global lifecycle manager instance."""
    return _lifecycle_manager


# =============================================================================
# OTEL Integration for Lifecycle Events
# =============================================================================

def create_artifact_lifecycle_otel_attributes(entry: ArtifactRegistryEntry) -> Dict[str, Any]:
    """Create OTEL span attributes for artifact lifecycle events."""
    attrs = {
        "phtn.artifact.id": entry.artifact_id,
        "phtn.artifact.name": entry.name,
        "phtn.artifact.state": entry.state,
        "phtn.artifact.content_type": entry.content_type,
        "phtn.artifact.size_bytes": entry.size,
        "phtn.artifact.storage_backend": entry.storage_backend,
    }
    
    if entry.ttl_seconds:
        attrs["phtn.artifact.ttl_seconds"] = entry.ttl_seconds
    
    if entry.expires_at:
        attrs["phtn.artifact.expires_at"] = entry.expires_at
        ttl_remaining = entry.time_to_expiry_seconds()
        if ttl_remaining is not None:
            attrs["phtn.artifact.ttl_remaining_seconds"] = ttl_remaining
    
    if entry.execution_id:
        attrs["phtn.artifact.execution_id"] = entry.execution_id
    
    if entry.agent_name:
        attrs["phtn.artifact.agent_name"] = entry.agent_name
    
    if entry.access_count > 0:
        attrs["phtn.artifact.access_count"] = entry.access_count
    
    return attrs


# =============================================================================
# Export
# =============================================================================

__all__ = [
    # Enums/Constants
    "StorageBackend",
    "ArtifactLifecycleState",
    
    # Classes
    "ArtifactMetadata",
    "ArtifactRegistryEntry",
    "BaseArtifactStore",
    "LocalArtifactStore",
    "MemoryArtifactStore",
    "S3ArtifactStore",
    "GCSArtifactStore",
    "AzureBlobArtifactStore",
    "ArtifactLifecycleManager",
    
    # Factory Functions
    "create_artifact_store",
    "initialize_artifact_store",
    "get_artifact_store",
    "initialize_lifecycle_manager",
    "get_lifecycle_manager",
    
    # Convenience Functions
    "upload_artifact",
    "download_artifact",
    
    # OTEL
    "create_artifact_lifecycle_otel_attributes",
]

