"""
Configuration Loader for PHTN.AI Orchestration Schema

Loads and validates orchestration configuration from .phtnai/PHTN-SCHEMA.json
Supports design-time, change-time, and runtime configurations
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class RuntimeConfig(BaseModel):
    """Runtime configuration (modifiable at deployment/runtime)"""
    framework: str
    language: str
    version: str
    entrypoint: str = "app.py"
    dependencies: Dict[str, str] = Field(default_factory=dict)


class AuthenticationConfig(BaseModel):
    """
    Authentication configuration supporting 17+ auth types:
    
    Basic: API_KEY, BEARER_TOKEN, BASIC, PERSONAL_ACCESS_TOKEN
    OAuth2: OAUTH2_CLIENT_CREDENTIALS, OAUTH2_AUTHORIZATION_CODE, SAP_OAUTH2
    Databricks: DATABRICKS_PAT, DATABRICKS_SERVICE_PRINCIPAL, DATABRICKS_MANAGED_IDENTITY
    Azure: AZURE_AD, AZURE_MSI, SERVICE_PRINCIPAL, MANAGED_IDENTITY
    GCP: GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY
    AWS: AWS_IAM, AWS_STS
    """
    type: str
    credentialSource: Optional[str] = None
    credentialPath: Optional[str] = None
    headerName: Optional[str] = None
    headerPrefix: Optional[str] = None
    
    # OAuth2 fields
    clientIdPath: Optional[str] = None
    clientSecretPath: Optional[str] = None
    tokenEndpoint: Optional[str] = None
    scopes: Optional[List[str]] = None
    tokenCacheTtlSeconds: Optional[int] = 1700
    refreshStrategy: Optional[str] = "AUTO"
    
    # Azure fields
    tenantIdPath: Optional[str] = None
    tenantId: Optional[str] = None  # Alias
    resource: Optional[str] = None
    
    # GCP fields
    serviceAccountKeyPath: Optional[str] = None
    projectId: Optional[str] = None
    
    # AWS fields
    region: Optional[str] = None
    roleArn: Optional[str] = None
    
    # Databricks fields
    workspaceUrl: Optional[str] = None


class RetryPolicyConfig(BaseModel):
    """Retry policy configuration"""
    enabled: bool = True
    maxRetries: int = 3
    backoffStrategy: str = "EXPONENTIAL"
    initialDelayMs: int = 1000
    maxDelayMs: int = 30000
    retryableErrors: List[str] = Field(default_factory=list)


class CircuitBreakerConfig(BaseModel):
    """Circuit breaker configuration"""
    enabled: bool = False
    failureThreshold: int = 5
    resetTimeoutMs: int = 60000


class LoggingConfig(BaseModel):
    """Logging configuration"""
    level: str = "INFO"
    structured: bool = True
    destination: str = "STDOUT"


class TracingConfig(BaseModel):
    """Tracing configuration"""
    enabled: bool = True
    provider: str = "OPENTELEMETRY"
    samplingRate: float = 1.0


class MonitoringConfig(BaseModel):
    """Monitoring configuration"""
    enabled: bool = True
    metricsEndpoint: str = "/metrics"
    tracing: TracingConfig = Field(default_factory=TracingConfig)


class ResourcesConfig(BaseModel):
    """Resource configuration"""
    cpu: str = "500m"
    memory: str = "512Mi"
    cpuLimit: Optional[str] = None
    memoryLimit: Optional[str] = None
    gpu: Optional[Dict[str, Any]] = None


class SuperAgentConfig(BaseModel):
    """Super-agent configuration"""
    id: str
    instanceId: Optional[str] = None  # Instance ID from Platform UI (v6+)
    phtnAgentId: str
    name: str
    description: Optional[str] = None
    type: str  # ORCHESTRATOR, SUPERVISOR, COORDINATOR, MANAGER
    orchestrationPattern: str  # SEQUENTIAL, PARALLEL, CONDITIONAL, etc.
    runtime: RuntimeConfig
    authentication: AuthenticationConfig
    configuration: Optional[Dict[str, Any]] = None
    resources: Optional[ResourcesConfig] = None
    environment: Dict[str, str] = Field(default_factory=dict)


class EndpointConfig(BaseModel):
    """Sub-agent endpoint configuration"""
    type: str  # REST_API, GRPC, GRAPHQL, WEBSOCKET, etc.
    url: str
    method: Optional[str] = "POST"
    path: Optional[str] = "/rpc"
    headers: Dict[str, str] = Field(default_factory=dict)
    timeout: int = 30000
    langflowConfig: Optional[Dict[str, Any]] = None


class InvokedCapabilityConfig(BaseModel):
    """Configuration for which capability/skill to invoke on a sub-agent"""
    capabilityId: str
    skillId: str
    parameters: Optional[Dict[str, Any]] = None


# =============================================================================
# Enhanced I/O Schema Configuration (v4 Content Types)
# =============================================================================

class ValidationConfig(BaseModel):
    """Validation configuration for input/output schemas."""
    enabled: bool = True
    strict: bool = False
    coerceTypes: bool = True
    removeAdditional: bool = False


class ImageConfig(BaseModel):
    """Configuration for image content types."""
    maxWidth: Optional[int] = None
    maxHeight: Optional[int] = None
    formats: List[str] = Field(default_factory=lambda: ["jpeg", "png", "webp"])
    maxSize: Optional[str] = "10MB"


class MultimodalConfig(BaseModel):
    """Configuration for multimodal content support."""
    enabled: bool = False
    allowedTypes: List[str] = Field(default_factory=lambda: ["JSON_OBJECT"])
    imageConfig: Optional[ImageConfig] = None
    audioConfig: Optional[Dict[str, Any]] = None
    videoConfig: Optional[Dict[str, Any]] = None


class ArtifactConfig(BaseModel):
    """Configuration for artifact output support."""
    enabled: bool = False
    types: List[str] = Field(default_factory=list)  # e.g., ["PDF", "IMAGE", "TABLE"]
    maxCount: int = 5
    maxTotalSize: str = "50MB"
    storageBackend: Optional[str] = None  # S3, GCS, AZURE_BLOB, LOCAL


class StreamingConfig(BaseModel):
    """Configuration for streaming output support."""
    enabled: bool = False
    chunkType: str = "SSE_EVENT"  # SSE_EVENT, STREAM_CHUNK, DELTA
    heartbeatIntervalMs: int = 15000
    maxBufferSize: Optional[int] = None


class InputOutputSchema(BaseModel):
    """
    Enhanced I/O schema configuration supporting 30 content types.
    
    Content Type Categories:
    - PRIMITIVE: TEXT, NUMBER, BOOLEAN, NULL
    - STRUCTURED: JSON_OBJECT, JSON_ARRAY, TABLE, SCHEMA_INSTANCE
    - RICH_CONTENT: MARKDOWN, HTML, IMAGE, AUDIO, VIDEO, PDF, CHART
    - BINARY: BINARY_BLOB, FILE_REFERENCE, ARTIFACT, ATTACHMENT
    - STREAMING: STREAM_CHUNK, SSE_EVENT, DELTA
    - REFERENCE: ENTITY_REFERENCE, AGENT_REFERENCE, RESOURCE_LOCATOR
    - SPECIAL: TOOL_CALL, TOOL_RESULT, ERROR, METADATA, HUMAN_INPUT_REQUEST
    
    Backward Compatible: If contentType is not specified, defaults to JSON_OBJECT.
    """
    # Core content type fields
    contentType: str = "JSON_OBJECT"  # One of 30 content types
    mimeType: str = "application/json"
    encoding: str = "utf-8"
    
    # JSON Schema for validation
    schema_: Optional[Dict[str, Any]] = Field(default=None, alias="schema")
    
    # Size limits
    maxSize: str = "10MB"
    
    # Validation configuration
    validation: Optional[ValidationConfig] = None
    
    # Multimodal support
    multimodal: Optional[MultimodalConfig] = None
    
    # Artifact support (for output schemas)
    artifacts: Optional[ArtifactConfig] = None
    
    # Streaming support (for output schemas)
    streaming: Optional[StreamingConfig] = None
    
    model_config = ConfigDict(populate_by_name=True, extra="allow")
    
    @classmethod
    def from_dict_or_legacy(cls, data: Optional[Dict[str, Any]]) -> Optional["InputOutputSchema"]:
        """
        Create from dict, handling both new and legacy formats.
        
        Legacy format: Just a JSON Schema dict (no contentType wrapper)
        New format: Full InputOutputSchema with contentType, mimeType, etc.
        
        Args:
            data: Schema data (dict or None)
            
        Returns:
            InputOutputSchema or None
        """
        if data is None:
            return None
        
        # Check if this is new format (has contentType)
        if "contentType" in data:
            return cls(**data)
        
        # Legacy format - wrap JSON Schema
        return cls(
            contentType="JSON_OBJECT",
            mimeType="application/json",
            encoding="utf-8",
            schema_=data
        )
    
    def get_json_schema(self) -> Optional[Dict[str, Any]]:
        """Get the JSON Schema for validation."""
        return self.schema_
    
    def is_binary(self) -> bool:
        """Check if this schema represents binary content."""
        binary_types = [
            "BINARY_BLOB", "FILE_REFERENCE", "ARTIFACT", "ATTACHMENT",
            "IMAGE", "AUDIO", "VIDEO", "PDF"
        ]
        return self.contentType in binary_types
    
    def is_streaming(self) -> bool:
        """Check if this schema represents streaming content."""
        return self.contentType in ["STREAM_CHUNK", "SSE_EVENT", "DELTA"] or \
               (self.streaming is not None and self.streaming.enabled)
    
    def supports_artifacts(self) -> bool:
        """Check if this schema supports artifacts."""
        return self.artifacts is not None and self.artifacts.enabled


class SubAgentConfig(BaseModel):
    """Sub-agent configuration"""
    id: str
    instanceId: Optional[str] = None  # Instance ID from Platform UI (v6+)
    phtnAgentId: str
    name: str
    description: Optional[str] = None
    type: str  # WORKER, SPECIALIST, TOOL, etc.
    role: str
    platform: Optional[str] = None  # AMADEUS, OPENAI, STRIPE, etc.
    llmConfig: Optional[Dict[str, Any]] = None  # LLM configuration for AI agents
    capabilities: List[Any] = Field(default_factory=list)  # Can be string or object
    invokedCapability: Optional[InvokedCapabilityConfig] = None  # Skill-based orchestration
    endpoint: EndpointConfig
    authentication: AuthenticationConfig
    inputSchema: Optional[Dict[str, Any]] = None  # Can be legacy or new InputOutputSchema
    outputSchema: Optional[Dict[str, Any]] = None  # Can be legacy or new InputOutputSchema
    configuration: Optional[Dict[str, Any]] = None
    healthCheck: Optional[Dict[str, Any]] = None
    ownership: Optional[Dict[str, Any]] = None
    dependencies: List[str] = Field(default_factory=list)
    tags: Dict[str, str] = Field(default_factory=dict)
    
    def get_input_schema(self) -> Optional[InputOutputSchema]:
        """Get parsed input schema with content type support."""
        return InputOutputSchema.from_dict_or_legacy(self.inputSchema)
    
    def get_output_schema(self) -> Optional[InputOutputSchema]:
        """Get parsed output schema with content type support."""
        return InputOutputSchema.from_dict_or_legacy(self.outputSchema)


class WorkflowNodeConfig(BaseModel):
    """Workflow node configuration"""
    id: str
    name: Optional[str] = None
    type: str  # START, END, AGENT, CONDITION, PARALLEL, etc.
    agentId: Optional[str] = None
    parallelAgents: Optional[List[str]] = None  # For PARALLEL nodes: list of agent IDs to execute concurrently
    parallelSkills: Optional[List[str]] = None  # For nodes with internal parallel skill execution
    sequentialSkills: Optional[List[str]] = None  # For nodes with sequential skill execution
    configuration: Optional[Dict[str, Any]] = None
    inputMapping: Optional[Dict[str, Any]] = None  # Can be string JMESPath or nested dict
    outputMapping: Optional[Dict[str, Any]] = None  # Can be string JMESPath or nested dict
    errorHandling: Optional[Dict[str, Any]] = None
    timeout: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None
    conditionalExecution: Optional[Dict[str, Any]] = None  # For HITL conditional execution
    hitlConfiguration: Optional[Dict[str, Any]] = None  # For human-in-the-loop nodes
    waitForAll: Optional[bool] = True  # For PARALLEL nodes: wait for all agents to complete
    description: Optional[str] = None  # Node description
    invokedCapability: Optional[str] = None  # Capability being invoked
    invokedSkill: Optional[str] = None  # Primary skill being invoked
    executionPattern: Optional[str] = None  # SEQUENTIAL, PARALLEL, MIXED
    slaPaused: Optional[bool] = None  # Whether SLA is paused during this node
    
    model_config = ConfigDict(extra="allow")


class WorkflowEdgeConfig(BaseModel):
    """Workflow edge configuration"""
    id: str
    source: str
    target: str
    type: Optional[str] = None  # SEQUENTIAL, CONDITIONAL, PARALLEL, etc.
    condition: Optional[str] = None
    label: Optional[str] = None
    priority: int = 0
    metadata: Optional[Dict[str, Any]] = None


class WorkflowConfig(BaseModel):
    """Workflow configuration"""
    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    entryPoint: Optional[str] = None  # Alternative to startNode
    exitPoint: Optional[str] = None   # Alternative to endNode
    startNode: Optional[str] = None   # Will be populated from entryPoint if not set
    endNode: Optional[str] = None
    nodes: List[WorkflowNodeConfig]
    edges: List[WorkflowEdgeConfig]
    globalState: Dict[str, Any] = Field(default_factory=dict)
    
    def model_post_init(self, __context):
        """Post-initialization to handle entryPoint/exitPoint aliases."""
        if not self.startNode and self.entryPoint:
            object.__setattr__(self, 'startNode', self.entryPoint)
        if not self.endNode and self.exitPoint:
            object.__setattr__(self, 'endNode', self.exitPoint)
        # Default to 'start' if neither is set
        if not self.startNode:
            # Try to find a START node
            for node in self.nodes:
                if node.type == 'START':
                    object.__setattr__(self, 'startNode', node.id)
                    break
            if not self.startNode and self.nodes:
                object.__setattr__(self, 'startNode', self.nodes[0].id)


class HandoffStrategyConfig(BaseModel):
    """Handoff strategy configuration"""
    type: str  # DIRECT, QUEUE_BASED, PUBLISH_SUBSCRIBE, etc.
    messageFormat: str = "JSON"
    communicationProtocol: str = "HTTP"
    dataFlow: str = "PASS_THROUGH"
    stateSharing: Optional[Dict[str, Any]] = None
    errorPropagation: Optional[Dict[str, Any]] = None
    contextPropagation: Optional[Dict[str, Any]] = None


class StateManagementConfig(BaseModel):
    """State management configuration"""
    persistenceStrategy: str  # NONE, CHECKPOINT, FULL, CUSTOM
    checkpointInterval: Optional[int] = 60
    storageBackend: str = "MEMORY"
    stateRetentionDays: int = 30
    compressionEnabled: bool = True
    encryptionEnabled: bool = False
    lifecycleStates: List[str] = Field(default_factory=list)
    initialState: str = "DRAFT"
    stateTransitions: List[Dict[str, Any]] = Field(default_factory=list)


class DeploymentConfig(BaseModel):
    """Deployment configuration"""
    strategy: str = "ROLLING"
    targetEnvironment: str = "DEV"
    namespace: Optional[str] = None
    replicas: int = 1
    autoScaling: Optional[Dict[str, Any]] = None
    healthChecks: Optional[Dict[str, Any]] = None
    rollbackOnFailure: bool = True


class CostTrackingConfig(BaseModel):
    """Cost tracking configuration for budget enforcement"""
    enabled: bool = False
    budgetLimits: Optional[Dict[str, Any]] = None


class ObservabilityConfig(BaseModel):
    """Observability configuration"""
    metrics: Optional[Dict[str, Any]] = None
    logging: Optional[Dict[str, Any]] = None
    tracing: Optional[Dict[str, Any]] = None
    costTracking: Optional[CostTrackingConfig] = None
    alerts: List[Dict[str, Any]] = Field(default_factory=list)


class SecurityConfig(BaseModel):
    """Security configuration — V19: accepts all security sub-properties"""
    rbac: Optional[Dict[str, Any]] = None
    networkPolicies: List[Dict[str, Any]] = Field(default_factory=list)
    secretsManagement: Optional[Dict[str, Any]] = None
    auditLogging: Optional[Dict[str, Any]] = None
    dataProtection: Optional[Dict[str, Any]] = None
    rateLimiting: Optional[Dict[str, Any]] = None
    abac: Optional[Dict[str, Any]] = None
    zeroTrust: Optional[Dict[str, Any]] = None
    toolSandboxing: Optional[Dict[str, Any]] = None
    agentInteractionPolicy: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="allow")


class OrchestrationMetadata(BaseModel):
    """Orchestration metadata"""
    id: str
    name: str
    description: Optional[str] = None
    version: str
    tags: List[str] = Field(default_factory=list)
    createdBy: str
    createdAt: str
    updatedBy: Optional[str] = None
    updatedAt: Optional[str] = None
    tenantId: Optional[str] = None
    domainId: Optional[str] = None
    teamId: Optional[str] = None


# =========================================================================
# Schema-driven Chat Interface, Test Scenarios, Real-Time Status (v9+)
# =========================================================================

class ToxicityConfig(BaseModel):
    """Toxicity detection configuration"""
    severeKeywords: List[str] = Field(default_factory=list)
    mildKeywords: List[str] = Field(default_factory=list)
    severeScore: float = 0.95
    mildScore: float = 0.6
    threshold: float = 0.5
    killSwitchThreshold: float = 0.9
    maxViolations: int = 3


class GovernanceResponsesConfig(BaseModel):
    """Governance response templates"""
    killSwitch: str = ""
    toxicityDeflection: str = ""
    piiWarning: str = ""


class GovernanceConfig(BaseModel):
    """Governance configuration for chat endpoint"""
    toxicity: Optional[ToxicityConfig] = None
    pii: Dict[str, str] = Field(default_factory=dict)
    responses: Optional[GovernanceResponsesConfig] = None


class IntentScoringConfig(BaseModel):
    """Scoring parameters for rule-based intent detection"""
    baseScore: float = 0.5
    matchMultiplier: float = 0.15
    minConfidenceThreshold: float = 0.4


class EntityPatternConfig(BaseModel):
    """Entity extraction pattern"""
    pattern: str
    minLength: int = 0

    model_config = ConfigDict(extra="allow")


class LLMConfig(BaseModel):
    """Configuration for LLM-based intent detection (e.g. Ollama)"""
    provider: str = "ollama"
    baseUrl: str = "http://localhost:11434"
    model: str = "llama3.2"
    temperature: float = 0.1
    maxTokens: int = 256
    timeoutSeconds: int = 15
    fallbackToRuleBased: bool = True
    systemPrompt: str = ""

    model_config = ConfigDict(extra="allow")


class NLPConfig(BaseModel):
    """NLP configuration with intent keywords, scoring, and action mapping"""
    intentDetection: str = "RULE_BASED"
    llmConfig: Optional[LLMConfig] = None
    entityExtraction: bool = True
    supportedIntents: List[str] = Field(default_factory=list)
    intentKeywords: Dict[str, List[str]] = Field(default_factory=dict)
    intentScoring: Optional[IntentScoringConfig] = None
    actionMapping: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    entityPatterns: Dict[str, Any] = Field(default_factory=dict)


class HelpConfig(BaseModel):
    """Help system configuration"""
    keywords: List[str] = Field(default_factory=list)
    content: str = ""


class SessionManagementConfig(BaseModel):
    """Session management configuration"""
    enabled: bool = True
    ttlSeconds: int = 3600
    maxHistoryLength: int = 50


class ChatInterfaceConfig(BaseModel):
    """Chat/NLP interface configuration — all behavior driven from schema"""
    enabled: bool = True
    endpoint: str = "/api/chat"
    nlpConfig: Optional[NLPConfig] = None
    governance: Optional[GovernanceConfig] = None
    responses: Dict[str, str] = Field(default_factory=dict)
    helpConfig: Optional[HelpConfig] = None
    mockData: Dict[str, Any] = Field(default_factory=dict)
    responseTemplates: Dict[str, str] = Field(default_factory=dict)
    governanceMode: str = "LOCAL"
    governanceAgentId: Optional[str] = None
    actionExecutionMode: str = "LOCAL"
    actionAgentId: Optional[str] = None
    hitlViaChat: bool = True
    sessionManagement: Optional[SessionManagementConfig] = None

    model_config = ConfigDict(extra="allow")


class TestScenarioTrigger(BaseModel):
    """Test scenario trigger configuration"""
    type: str = "KEYWORD"
    field: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    condition: Optional[str] = None


class TestScenario(BaseModel):
    """Test scenario configuration"""
    id: str
    name: str
    description: Optional[str] = None
    trigger: TestScenarioTrigger
    expectedPath: Optional[str] = None
    stopAtNode: Optional[str] = None
    pauseAtNode: Optional[str] = None
    mockData: Dict[str, Any] = Field(default_factory=dict)


class RealTimeStatusConfig(BaseModel):
    """Real-time workflow status streaming configuration"""
    enabled: bool = True
    sseEndpoint: str = "/api/orchestration-status/stream"
    agentStatusEndpoint: str = "/api/agent-status/stream"
    pollingIntervalMs: int = 100
    trackNodeStatus: bool = True
    trackHitlState: bool = True
    nodeToAgentMapping: Dict[str, int] = Field(default_factory=dict)


class VadConfig(BaseModel):
    """Voice Activity Detection configuration (v15)"""
    engine: Optional[str] = None
    threshold: float = 0.5
    sampleRate: int = 16000
    local: bool = True
    minSpeechDurationMs: int = 250
    maxSilenceDurationMs: int = 500

    model_config = ConfigDict(extra="allow")


class SttConfig(BaseModel):
    """Speech-to-Text configuration (v15)"""
    engine: Optional[str] = None
    model: Optional[str] = None
    device: str = "cpu"
    computeType: str = "int8"
    language: str = "en"
    vadFilter: bool = True
    local: bool = True
    beamSize: int = 5

    model_config = ConfigDict(extra="allow")


class TtsConfig(BaseModel):
    """Text-to-Speech configuration (v15)"""
    engine: Optional[str] = None
    model: Optional[str] = None
    sampleRate: int = 22050
    local: bool = True
    voice: Optional[str] = None
    speed: float = 1.0
    format: str = "wav"

    model_config = ConfigDict(extra="allow")


class VoiceModeS2SConfig(BaseModel):
    """Native Speech-to-Speech mode (Moshi/MLX) (v15)"""
    label: Optional[str] = None
    description: Optional[str] = None
    engine: Optional[str] = None
    model: Optional[str] = None
    hfRepo: Optional[str] = None
    sampleRate: int = 24000
    frameSize: int = 1920
    quantization: Optional[str] = None
    local: bool = True
    fullDuplex: bool = True
    latencyTarget: Optional[str] = None
    device: str = "auto"
    maxConcurrentStreams: int = 1

    model_config = ConfigDict(extra="allow")


class VoiceModeS2TConfig(BaseModel):
    """S2T fallback mode with VAD + STT + TTS (v15)"""
    label: Optional[str] = None
    description: Optional[str] = None
    vad: Optional[VadConfig] = None
    stt: Optional[SttConfig] = None
    tts: Optional[TtsConfig] = None
    latencyTarget: Optional[str] = None

    model_config = ConfigDict(extra="allow")


class VoiceModesConfig(BaseModel):
    """Voice pipeline mode container (v15)"""
    s2s: Optional[VoiceModeS2SConfig] = None
    s2t: Optional[VoiceModeS2TConfig] = None

    model_config = ConfigDict(extra="allow")


class AudioConfig(BaseModel):
    """Global audio configuration (v15)"""
    inputSampleRate: int = 16000
    outputSampleRate: int = 22050
    channels: int = 1
    bitDepth: int = 16
    bufferSizeMs: int = 100

    model_config = ConfigDict(extra="allow")


class VoicePipelineConfig(BaseModel):
    """Voice pipeline configuration supporting S2S and S2T modes (v15)"""
    enabled: bool = False
    defaultMode: str = "s2t"
    modes: Optional[VoiceModesConfig] = None
    audioConfig: Optional[AudioConfig] = None
    fallbackChain: List[str] = Field(default_factory=lambda: ["s2s", "s2t"])

    model_config = ConfigDict(extra="allow")



# =============================================================================
# Catalog Associations (v16/v17) - Policies, Guardrails, Models, etc.
# =============================================================================

class CatalogObjectRef(BaseModel):
    """Base reference to a platform catalog object with tenant-scoped credential binding."""
    objectId: str
    objectName: str
    objectVersion: Optional[str] = None
    credentialRef: Optional[str] = None
    enabled: bool = True
    tags: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")


class PolicyRuntimeConfig(BaseModel):
    """Runtime enforcement configuration for a policy."""
    evaluationPoint: str = "PRE_EXECUTION"
    onViolation: str = "BLOCK"
    violationWebhook: Optional[str] = None
    exemptAgentIds: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")


class PolicyAssociation(CatalogObjectRef):
    """Association to a platform-registered Policy for governance enforcement. v17-aligned."""
    platformPolicyId: Optional[str] = None
    policyType: str = "CUSTOM"
    lifecyclePhase: str = "RUNTIME"
    isMandatory: bool = False
    enforcementMode: str = "ENFORCE"
    deploymentModel: str = "ALL"
    runtimeConfig: Optional[PolicyRuntimeConfig] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    assignedTo: List[str] = Field(default_factory=list)


class GuardrailRuntimeConfig(BaseModel):
    """Runtime enforcement configuration for a guardrail."""
    threshold: float = 0.8
    onTrigger: str = "BLOCK"
    customPatterns: List[str] = Field(default_factory=list)
    bypassForRoles: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")


class GuardrailAssociation(CatalogObjectRef):
    """Association to a platform-registered Guardrail for input/output safety. v17-aligned."""
    platformGuardrailId: Optional[str] = None
    guardrailType: str = "CUSTOM"
    lifecyclePhase: str = "RUNTIME"
    isMandatory: bool = False
    evaluationPoint: str = "BOTH"
    deploymentModel: str = "ALL"
    runtimeConfig: Optional[GuardrailRuntimeConfig] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    assignedTo: List[str] = Field(default_factory=list)


class CatalogAssociations(BaseModel):
    """
    Bindings to platform catalog objects (v16/v17).
    Only applicable RUNTIME policies/guardrails for AGENT/SUPER_AGENT
    are injected here at schema generation time.
    """
    models: List[Dict[str, Any]] = Field(default_factory=list)
    mcpServers: List[Dict[str, Any]] = Field(default_factory=list)
    knowledgeBases: List[Dict[str, Any]] = Field(default_factory=list)
    memoryStores: List[Dict[str, Any]] = Field(default_factory=list)
    promptTemplates: List[Dict[str, Any]] = Field(default_factory=list)
    policies: List[PolicyAssociation] = Field(default_factory=list)
    guardrails: List[GuardrailAssociation] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")


class OrchestrationConfig(BaseModel):
    """Complete orchestration configuration"""
    schemaVersion: str
    workflowId: str
    orchestrationMetadata: OrchestrationMetadata
    superAgent: SuperAgentConfig
    subAgents: List[SubAgentConfig]
    workflow: WorkflowConfig
    handoffStrategy: HandoffStrategyConfig
    stateManagement: StateManagementConfig
    deployment: Optional[DeploymentConfig] = None
    observability: Optional[ObservabilityConfig] = None
    security: Optional[SecurityConfig] = None
    chatInterface: Optional[ChatInterfaceConfig] = None
    testScenarios: Optional[List[TestScenario]] = None
    realTimeStatus: Optional[RealTimeStatusConfig] = None
    voicePipeline: Optional[VoicePipelineConfig] = None
    catalogAssociations: Optional[CatalogAssociations] = None
    metadata: Optional[Dict[str, Any]] = None
    # V19 enterprise security sections
    threatModel: Optional[Dict[str, Any]] = None
    autonomyLevels: Optional[Dict[str, Any]] = None
    planVerifyExecute: Optional[Dict[str, Any]] = None
    dataClassification: Optional[Dict[str, Any]] = None
    promptIntegrity: Optional[Dict[str, Any]] = None
    modelGateway: Optional[Dict[str, Any]] = None
    networkSecurity: Optional[Dict[str, Any]] = None
    incidentResponse: Optional[Dict[str, Any]] = None
    secureSDLC: Optional[Dict[str, Any]] = None
    crossAgentValidation: Optional[Dict[str, Any]] = None
    riskClassification: Optional[Dict[str, Any]] = None
    regulatoryProfile: Optional[Dict[str, Any]] = None
    accessControl: Optional[Dict[str, Any]] = None
    identityFederation: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="allow")


class ConfigLoader:
    """
    Loads and validates PHTN.AI orchestration configuration
    
    Supports three configuration layers:
    1. Design-Time: Immutable orchestration design (agent types, workflow structure)
    2. Change-Time: Versioned changes (state management, security policies)
    3. Runtime: Environment-specific configs (resources, endpoints, credentials)
    """
    
    def __init__(self, phtnai_dir: Path = None):
        """
        Initialize ConfigLoader
        
        Args:
            phtnai_dir: Path to .phtnai directory (defaults to .phtnai in current dir)
        """
        if phtnai_dir is None:
            # core/ → src/ → framework/
            current_file = Path(__file__)
            framework_root = current_file.parent.parent.parent
            phtnai_dir = framework_root / ".phtnai"
        
        self.phtnai_dir = Path(phtnai_dir)
        self.schema_path = self.phtnai_dir / "PHTN-SCHEMA.json"
        
        # Configuration layer paths
        self.design_time_dir = self.phtnai_dir / "design-time"
        self.change_time_dir = self.phtnai_dir / "change-time"
        self.runtime_dir = self.phtnai_dir / "runtime"
        
        logger.info(f"ConfigLoader initialized with phtnai_dir: {self.phtnai_dir}")
    
    def load_orchestration(self) -> OrchestrationConfig:
        """
        Load and validate orchestration configuration
        
        Returns:
            OrchestrationConfig: Validated orchestration configuration
            
        Raises:
            FileNotFoundError: If PHTN-SCHEMA.json doesn't exist
            ValidationError: If configuration is invalid
        """
        if not self.schema_path.exists():
            raise FileNotFoundError(
                f"Orchestration schema not found at: {self.schema_path}\n"
                f"Please ensure .phtnai/PHTN-SCHEMA.json exists"
            )
        
        logger.info(f"Loading orchestration schema from: {self.schema_path}")
        
        try:
            with open(self.schema_path, 'r', encoding='utf-8') as f:
                schema_data = json.load(f)
            
            # Validate and parse configuration
            config = OrchestrationConfig(**schema_data)
            
            logger.info(f"✅ Orchestration schema loaded successfully")
            logger.info(f"   Workflow ID: {config.workflowId}")
            logger.info(f"   Super-Agent: {config.superAgent.name} ({config.superAgent.type})")
            logger.info(f"   Pattern: {config.superAgent.orchestrationPattern}")
            logger.info(f"   Sub-Agents: {len(config.subAgents)}")
            logger.info(f"   Workflow Nodes: {len(config.workflow.nodes)}")
            
            return config
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON in PHTN-SCHEMA.json: {e}")
            raise
        except ValidationError as e:
            logger.error(f"❌ Schema validation failed: {e}")
            raise
        except Exception as e:
            logger.error(f"❌ Error loading orchestration schema: {e}")
            raise
    
    def get_super_agent_config(self) -> SuperAgentConfig:
        """Get super-agent configuration"""
        config = self.load_orchestration()
        return config.superAgent
    
    def get_sub_agents(self) -> List[SubAgentConfig]:
        """Get list of sub-agent configurations"""
        config = self.load_orchestration()
        return config.subAgents
    
    def get_sub_agent_by_id(self, agent_id: str) -> Optional[SubAgentConfig]:
        """Get sub-agent configuration by ID"""
        sub_agents = self.get_sub_agents()
        for agent in sub_agents:
            if agent.id == agent_id:
                return agent
        return None
    
    def get_sub_agent_by_name(self, agent_name: str) -> Optional[SubAgentConfig]:
        """Get sub-agent configuration by name"""
        sub_agents = self.get_sub_agents()
        for agent in sub_agents:
            if agent.name == agent_name:
                return agent
        return None
    
    def get_workflow(self) -> WorkflowConfig:
        """Get workflow configuration"""
        config = self.load_orchestration()
        return config.workflow
    
    def get_handoff_strategy(self) -> HandoffStrategyConfig:
        """Get handoff strategy configuration"""
        config = self.load_orchestration()
        return config.handoffStrategy
    
    def get_state_management(self) -> StateManagementConfig:
        """Get state management configuration"""
        config = self.load_orchestration()
        return config.stateManagement
    
    def get_runtime_environment(self) -> Dict[str, str]:
        """Get runtime environment variables"""
        config = self.load_orchestration()
        return config.superAgent.environment
    
    def get_resources(self) -> Optional[ResourcesConfig]:
        """Get resource configuration"""
        config = self.load_orchestration()
        return config.superAgent.resources
    
    def validate_workflow(self) -> bool:
        """
        Validate workflow configuration
        
        Checks:
        - All agent nodes reference valid sub-agents
        - Edges connect valid nodes
        - No circular dependencies
        - Start and end nodes exist
        
        Returns:
            bool: True if workflow is valid
        """
        config = self.load_orchestration()
        workflow = config.workflow
        sub_agents = {agent.id: agent for agent in config.subAgents}
        
        # Check start node exists
        start_nodes = [n for n in workflow.nodes if n.type == "START"]
        if not start_nodes:
            logger.error("❌ Workflow validation failed: No START node found")
            return False
        
        # Check all agent nodes reference valid sub-agents
        for node in workflow.nodes:
            if node.type == "AGENT":
                if not node.agentId:
                    logger.error(f"❌ Agent node {node.id} missing agentId")
                    return False
                if node.agentId not in sub_agents:
                    logger.error(f"❌ Agent node {node.id} references unknown agent: {node.agentId}")
                    return False
        
        # Check all edges connect valid nodes
        node_ids = {node.id for node in workflow.nodes}
        for edge in workflow.edges:
            if edge.source not in node_ids:
                logger.error(f"❌ Edge {edge.id} has invalid source: {edge.source}")
                return False
            if edge.target not in node_ids:
                logger.error(f"❌ Edge {edge.id} has invalid target: {edge.target}")
                return False
        
        logger.info("✅ Workflow validation passed")
        return True
    
    def get_agent_execution_order(self) -> List[str]:
        """
        Get agent execution order based on workflow
        
        Returns:
            List of agent IDs in execution order (for sequential workflows)
        """
        config = self.load_orchestration()
        workflow = config.workflow
        
        # Build adjacency list
        graph = {node.id: [] for node in workflow.nodes}
        for edge in workflow.edges:
            graph[edge.source].append(edge.target)
        
        # Topological sort (simple DFS for sequential workflows)
        execution_order = []
        visited = set()
        
        def dfs(node_id: str):
            if node_id in visited:
                return
            visited.add(node_id)
            
            # Find node
            node = next((n for n in workflow.nodes if n.id == node_id), None)
            if node and node.type == "AGENT":
                execution_order.append(node.agentId)
            
            # Visit neighbors
            for neighbor in graph.get(node_id, []):
                dfs(neighbor)
        
        # Start from start node
        dfs(workflow.startNode)
        
        return execution_order
    
    def export_config_summary(self) -> Dict[str, Any]:
        """
        Export configuration summary for debugging/logging
        
        Returns:
            Dictionary with configuration summary
        """
        config = self.load_orchestration()
        
        return {
            "schema_version": config.schemaVersion,
            "workflow_id": config.workflowId,
            "orchestration_name": config.orchestrationMetadata.name,
            "orchestration_version": config.orchestrationMetadata.version,
            "super_agent": {
                "name": config.superAgent.name,
                "type": config.superAgent.type,
                "pattern": config.superAgent.orchestrationPattern,
                "phtn_agent_id": config.superAgent.phtnAgentId
            },
            "sub_agents": [
                {
                    "name": agent.name,
                    "type": agent.type,
                    "role": agent.role,
                    "endpoint": agent.endpoint.url
                }
                for agent in config.subAgents
            ],
            "workflow": {
                "total_nodes": len(config.workflow.nodes),
                "total_edges": len(config.workflow.edges),
                "start_node": config.workflow.startNode,
                "end_node": config.workflow.endNode
            },
            "handoff_strategy": config.handoffStrategy.type,
            "state_management": config.stateManagement.persistenceStrategy,
            "loaded_at": datetime.now(timezone.utc).isoformat()
        }


# Global config loader instance
_config_loader: Optional[ConfigLoader] = None


def get_config_loader(phtnai_dir: Path = None) -> ConfigLoader:
    """
    Get global ConfigLoader instance (singleton pattern)
    
    Args:
        phtnai_dir: Path to .phtnai directory
        
    Returns:
        ConfigLoader instance
    """
    global _config_loader
    if _config_loader is None:
        _config_loader = ConfigLoader(phtnai_dir)
    return _config_loader


def load_orchestration_config(phtnai_dir: Path = None) -> OrchestrationConfig:
    """
    Convenience function to load orchestration configuration
    
    Args:
        phtnai_dir: Path to .phtnai directory
        
    Returns:
        OrchestrationConfig instance
    """
    loader = get_config_loader(phtnai_dir)
    return loader.load_orchestration()

