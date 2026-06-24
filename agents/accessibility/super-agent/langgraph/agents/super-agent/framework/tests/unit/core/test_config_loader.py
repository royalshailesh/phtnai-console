"""
Test script for ConfigLoader

Demonstrates loading and using PHTNAI_ORCHESTRATION.json configuration
"""

import sys
import logging
from pathlib import Path

# Add framework root to path
framework_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(framework_root))

from core.config_loader import ConfigLoader, load_orchestration_config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_config_loader():
    """Test ConfigLoader functionality"""
    
    print("=" * 80)
    print("PHTN.AI ConfigLoader Test")
    print("=" * 80)
    print()
    
    # Initialize ConfigLoader
    print("1. Initializing ConfigLoader...")
    loader = ConfigLoader()
    print(f"   ✅ ConfigLoader initialized")
    print(f"   📁 .phtnai directory: {loader.phtnai_dir}")
    print(f"   📄 Schema path: {loader.schema_path}")
    print()
    
    # Load orchestration configuration
    print("2. Loading orchestration configuration...")
    try:
        config = loader.load_orchestration()
        print(f"   ✅ Configuration loaded successfully")
        print()
    except Exception as e:
        print(f"   ❌ Failed to load configuration: {e}")
        return
    
    # Display orchestration metadata
    print("3. Orchestration Metadata:")
    print(f"   Schema Version: {config.schemaVersion}")
    print(f"   Workflow ID: {config.workflowId}")
    print(f"   Name: {config.orchestrationMetadata.name}")
    print(f"   Version: {config.orchestrationMetadata.version}")
    print(f"   Created By: {config.orchestrationMetadata.createdBy}")
    print(f"   Created At: {config.orchestrationMetadata.createdAt}")
    print(f"   Tags: {', '.join(config.orchestrationMetadata.tags)}")
    print()
    
    # Display super-agent configuration
    print("4. Super-Agent Configuration:")
    print(f"   Name: {config.superAgent.name}")
    print(f"   Type: {config.superAgent.type}")
    print(f"   Pattern: {config.superAgent.orchestrationPattern}")
    print(f"   PHTN Agent ID: {config.superAgent.phtnAgentId}")
    print(f"   Framework: {config.superAgent.runtime.framework}")
    print(f"   Language: {config.superAgent.runtime.language} {config.superAgent.runtime.version}")
    print(f"   Entrypoint: {config.superAgent.runtime.entrypoint}")
    print()
    
    # Display resources
    if config.superAgent.resources:
        print("5. Resource Configuration:")
        print(f"   CPU: {config.superAgent.resources.cpu}")
        print(f"   Memory: {config.superAgent.resources.memory}")
        print(f"   CPU Limit: {config.superAgent.resources.cpuLimit}")
        print(f"   Memory Limit: {config.superAgent.resources.memoryLimit}")
        print()
    
    # Display sub-agents
    print(f"6. Sub-Agents ({len(config.subAgents)} total):")
    for i, agent in enumerate(config.subAgents, 1):
        print(f"   {i}. {agent.name}")
        print(f"      Type: {agent.type}")
        print(f"      Role: {agent.role}")
        print(f"      Endpoint: {agent.endpoint.type} - {agent.endpoint.url}")
        print(f"      PHTN Agent ID: {agent.phtnAgentId}")
        print(f"      Capabilities: {', '.join(agent.capabilities[:3])}...")
        print()
    
    # Display workflow
    print(f"7. Workflow Configuration:")
    print(f"   Start Node: {config.workflow.startNode}")
    print(f"   End Node: {config.workflow.endNode}")
    print(f"   Total Nodes: {len(config.workflow.nodes)}")
    print(f"   Total Edges: {len(config.workflow.edges)}")
    print()
    
    print("   Workflow Nodes:")
    for node in config.workflow.nodes:
        if node.type == "AGENT":
            agent = next((a for a in config.subAgents if a.id == node.agentId), None)
            agent_name = agent.name if agent else "Unknown"
            print(f"      - {node.id} ({node.type}): {agent_name}")
        else:
            print(f"      - {node.id} ({node.type})")
    print()
    
    print("   Workflow Edges:")
    for edge in config.workflow.edges:
        print(f"      - {edge.source} → {edge.target} ({edge.label or 'direct'})")
    print()
    
    # Display handoff strategy
    print("8. Handoff Strategy:")
    print(f"   Type: {config.handoffStrategy.type}")
    print(f"   Message Format: {config.handoffStrategy.messageFormat}")
    print(f"   Protocol: {config.handoffStrategy.communicationProtocol}")
    print(f"   Data Flow: {config.handoffStrategy.dataFlow}")
    print()
    
    # Display state management
    print("9. State Management:")
    print(f"   Persistence: {config.stateManagement.persistenceStrategy}")
    print(f"   Storage Backend: {config.stateManagement.storageBackend}")
    print(f"   Checkpoint Interval: {config.stateManagement.checkpointInterval}s")
    print(f"   Retention: {config.stateManagement.stateRetentionDays} days")
    print(f"   Compression: {config.stateManagement.compressionEnabled}")
    print(f"   Encryption: {config.stateManagement.encryptionEnabled}")
    print()
    
    # Display deployment configuration
    if config.deployment:
        print("10. Deployment Configuration:")
        print(f"    Strategy: {config.deployment.strategy}")
        print(f"    Environment: {config.deployment.targetEnvironment}")
        print(f"    Namespace: {config.deployment.namespace}")
        print(f"    Replicas: {config.deployment.replicas}")
        if config.deployment.autoScaling:
            print(f"    Auto-Scaling: {config.deployment.autoScaling.get('enabled', False)}")
            if config.deployment.autoScaling.get('enabled'):
                print(f"      Min: {config.deployment.autoScaling.get('minReplicas')}")
                print(f"      Max: {config.deployment.autoScaling.get('maxReplicas')}")
        print()
    
    # Display observability
    if config.observability:
        print("11. Observability Configuration:")
        if config.observability.metrics:
            print(f"    Metrics: {config.observability.metrics.get('enabled', False)}")
        if config.observability.logging:
            print(f"    Logging: {config.observability.logging.get('enabled', False)}")
            print(f"    Log Level: {config.observability.logging.get('level', 'INFO')}")
        if config.observability.tracing:
            print(f"    Tracing: {config.observability.tracing.get('enabled', False)}")
            print(f"    Sampling Rate: {config.observability.tracing.get('samplingRate', 1.0)}")
        print()
    
    # Test validation
    print("12. Validating Workflow...")
    is_valid = loader.validate_workflow()
    if is_valid:
        print("    ✅ Workflow validation passed")
    else:
        print("    ❌ Workflow validation failed")
    print()
    
    # Get execution order
    print("13. Agent Execution Order:")
    execution_order = loader.get_agent_execution_order()
    for i, agent_id in enumerate(execution_order, 1):
        agent = next((a for a in config.subAgents if a.id == agent_id), None)
        if agent:
            print(f"    {i}. {agent.name}")
    print()
    
    # Export summary
    print("14. Configuration Summary:")
    summary = loader.export_config_summary()
    print(f"    Orchestration: {summary['orchestration_name']} v{summary['orchestration_version']}")
    print(f"    Super-Agent: {summary['super_agent']['name']} ({summary['super_agent']['type']})")
    print(f"    Pattern: {summary['super_agent']['pattern']}")
    print(f"    Sub-Agents: {len(summary['sub_agents'])}")
    print(f"    Workflow Nodes: {summary['workflow']['total_nodes']}")
    print(f"    Workflow Edges: {summary['workflow']['total_edges']}")
    print(f"    Handoff: {summary['handoff_strategy']}")
    print(f"    State Management: {summary['state_management']}")
    print()
    
    print("=" * 80)
    print("✅ ConfigLoader test completed successfully!")
    print("=" * 80)


if __name__ == "__main__":
    test_config_loader()

