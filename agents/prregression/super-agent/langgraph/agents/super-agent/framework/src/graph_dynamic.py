"""
Dynamic Graph Builder - Schema-Driven Orchestration

This module replaces the hardcoded graph.py with a dynamic version that reads
configuration from .phtnai/PHTN-SCHEMA.json

Usage:
    from graph_dynamic import DynamicOrchestrator
    
    orch = DynamicOrchestrator()
    result = await orch.run(payload)
"""

from typing import Any, Dict
from langgraph.graph import StateGraph, END
from pydantic import BaseModel
import logging
import uuid
from datetime import datetime

from core.config_loader import ConfigLoader, load_orchestration_config
from core.workflow_builder_v2 import WorkflowBuilderV2, WorkflowState
from core.otel_instrumentation import initialize_otel, get_otel
from core.observability import get_metrics_collector
from clients.a2a_client import A2AClient

logger = logging.getLogger(__name__)

# Global reference to orchestration tracker (will be set by app.py)
_orchestration_tracker = None


def set_orchestration_tracker(tracker):
    """Set the global orchestration tracker"""
    global _orchestration_tracker
    _orchestration_tracker = tracker


class DynamicOrchestrator:
    """
    Dynamic orchestrator that builds workflow from PHTN-SCHEMA.json
    
    This replaces the hardcoded Orchestrator class with a schema-driven version
    that reads configuration from .phtnai/PHTN-SCHEMA.json
    """
    
    def __init__(self, config_path: str = None, enable_otel: bool = True):
        """
        Initialize DynamicOrchestrator
        
        Args:
            config_path: Optional path to .phtnai directory (defaults to auto-detect)
            enable_otel: Enable OpenTelemetry instrumentation (default: True)
        """
        logger.info("Initializing DynamicOrchestrator (v2 with parallel execution)...")
        
        # Load configuration
        try:
            if config_path:
                self.config_loader = ConfigLoader(config_path)
            else:
                self.config_loader = ConfigLoader()
            
            self.config = self.config_loader.load_orchestration()
            logger.info(f"Loaded orchestration: {self.config.orchestrationMetadata.name}")
            logger.info(f"   Pattern: {self.config.superAgent.orchestrationPattern}")
            logger.info(f"   Sub-Agents: {len(self.config.subAgents)}")
            
        except Exception as e:
            logger.error(f"Failed to load orchestration config: {e}")
            logger.warning("Falling back to legacy hardcoded configuration")
            raise
        
        # Initialize OTEL if enabled
        self.enable_otel = enable_otel
        if enable_otel:
            try:
                # Get OTEL config from schema
                otel_config = self.config.superAgent.configuration.get("monitoring", {})
                tracing_config = otel_config.get("tracing", {})
                
                if tracing_config.get("enabled", True):
                    otel_endpoint = self.config.superAgent.environment.get("OTEL_EXPORTER_OTLP_ENDPOINT")
                    service_name = self.config.superAgent.environment.get("OTEL_SERVICE_NAME", self.config.superAgent.name)
                    
                    initialize_otel(
                        service_name=service_name,
                        service_version=self.config.orchestrationMetadata.version,
                        environment=self.config.superAgent.environment.get("ENVIRONMENT", "production"),
                        otlp_endpoint=otel_endpoint,
                        enable_console_export=True,  # For debugging
                        logs_dir=os.path.join(os.getcwd(), "logs")
                    )
                    logger.info(f"OTEL instrumentation initialized for {service_name}")
            except Exception as e:
                logger.warning(f"Failed to initialize OTEL: {e}")
                logger.warning("Continuing without OTEL instrumentation")
        
        # Build workflow with v2 builder (supports parallel execution)
        try:
            self.workflow_builder = WorkflowBuilderV2(
                self.config, 
                _orchestration_tracker,
                enable_otel=enable_otel
            )
            self.app = self.workflow_builder.build()
            logger.info("LangGraph workflow built successfully (v2 with parallel execution)")
            
            # Log parallel groups if any
            if self.workflow_builder.parallel_groups:
                logger.info(f"   Parallel Groups: {len(self.workflow_builder.parallel_groups)}")
                for group_id, agents in self.workflow_builder.parallel_groups.items():
                    logger.info(f"     - {group_id}: {len(agents)} agents")
            
        except Exception as e:
            logger.error(f"Failed to build workflow: {e}")
            raise
    
    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the orchestration workflow with OTEL tracing
        
        Args:
            payload: Input data for the workflow
            
        Returns:
            Dictionary with output and context
        """
        # Generate execution ID
        execution_id = str(uuid.uuid4())
        
        logger.info(f"🎯 Starting orchestration execution: {execution_id}")
        logger.info(f"   Workflow: {self.config.workflowId}")
        logger.info(f"   Pattern: {self.config.superAgent.orchestrationPattern}")
        
        # Start orchestration tracking
        if _orchestration_tracker:
            _orchestration_tracker.start_orchestration()
            logger.info("✅ Orchestration tracking started")
        
        # Record orchestration start metrics
        metrics_collector = get_metrics_collector()
        if metrics_collector:
            metrics_collector.record_orchestration_start(self.config.workflowId)
        
        # Get OTEL instrumentation
        otel = get_otel() if self.enable_otel else None
        
        try:
            # Create initial state from schema configuration
            # Uses workflow.globalState, stateManagement.initialState, etc.
            initial_state = self.workflow_builder.create_initial_state(payload)
            
            # Update execution_id to the one we generated
            initial_state.execution_id = execution_id
            
            logger.info(f"📋 Initial state created from schema:")
            logger.info(f"   Workflow ID: {initial_state.workflow_id}")
            logger.info(f"   Execution ID: {initial_state.execution_id}")
            logger.info(f"   Lifecycle State: {initial_state.lifecycle_state}")
            logger.info(f"   Tenant ID: {initial_state.tenant_id}")
            logger.info(f"   Input keys: {list(initial_state.input.keys())}")
            
            # Execute workflow with OTEL tracing
            if otel:
                with otel.trace_orchestration(
                    workflow_id=self.config.workflowId,
                    workflow_name=self.config.orchestrationMetadata.name,
                    orchestration_pattern=self.config.superAgent.orchestrationPattern,
                    metadata={
                        "execution_id": execution_id,
                        "sub_agents_count": len(self.config.subAgents)
                    }
                ):
                    logger.info("⚡ Executing LangGraph workflow with OTEL tracing...")
                    final_state = await self.app.ainvoke(initial_state)
            else:
                logger.info("⚡ Executing LangGraph workflow...")
                final_state = await self.app.ainvoke(initial_state)
            
            # Complete orchestration tracking
            if _orchestration_tracker:
                _orchestration_tracker.complete_orchestration()
                logger.info("✅ Orchestration tracking completed")
            
            # Extract result based on data flow strategy
            data_flow = self.config.handoffStrategy.dataFlow
            
            # final_state is a dict from LangGraph
            if data_flow == "ACCUMULATE":
                # Return accumulated results from all agents
                output = final_state.get("input", {})  # Accumulated in input
            elif data_flow == "PASS_THROUGH":
                # Return last agent's output
                output = final_state.get("output", {})
            elif data_flow == "MERGE":
                # Return merged shared_state
                output = final_state.get("shared_state", {})
            else:
                # Default: return both
                output = {
                    **final_state.get("input", {}),
                    **final_state.get("output", {}),
                    **final_state.get("shared_state", {})
                }
            
            # Calculate total duration
            start_time = final_state.get("start_time")
            end_time = datetime.utcnow().isoformat()
            node_durations = final_state.get("node_durations", {})
            total_duration = sum(node_durations.values()) if node_durations else 0
            
            # =============================================================
            # PHASE 2: Extract Human-in-the-Loop information
            # =============================================================
            # Extract HITL approval details from agent_outputs or shared_state
            human_in_the_loop_info = self._extract_hitl_info(final_state)
            
            result = {
                "output": output,
                "context": final_state.get("context", {}),
                "agent_outputs": final_state.get("agent_outputs", {}),
                "shared_state": final_state.get("shared_state", {}),
                "humanInTheLoop": human_in_the_loop_info,  # PHASE 2: Add HITL info to response
                "metadata": {
                    **final_state.get("metadata", {}),
                    "execution_id": execution_id,
                    "workflow_id": final_state.get("workflow_id"),
                    "tenant_id": final_state.get("tenant_id"),
                    "started_at": start_time,
                    "completed_at": end_time,
                    "visited_nodes": final_state.get("visited_nodes", []),
                    "total_steps": final_state.get("step", 0),
                    "node_durations": node_durations,
                    "total_duration": total_duration,
                    "lifecycle_state": "COMPLETED"
                },
                "errors": final_state.get("errors", []),
                "warnings": final_state.get("warnings", [])
            }
            
            # Record orchestration completion metrics
            if metrics_collector:
                metrics_collector.record_orchestration_end(
                    workflow_id=self.config.workflowId,
                    duration=total_duration,
                    status="success"
                )
            
            logger.info(f"✅ Orchestration completed successfully")
            logger.info(f"   Execution ID: {execution_id}")
            logger.info(f"   Steps: {final_state.get('step', 0)}")
            logger.info(f"   Nodes visited: {len(final_state.get('visited_nodes', []))}")
            logger.info(f"   Total duration: {total_duration:.2f}s")
            logger.info(f"   Node durations: {node_durations}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Orchestration failed: {str(e)}", exc_info=True)
            
            # Record orchestration failure metrics
            if metrics_collector:
                metrics_collector.record_orchestration_end(
                    workflow_id=self.config.workflowId,
                    duration=0,
                    status="error"
                )
            
            # Mark orchestration as completed even on error
            if _orchestration_tracker:
                _orchestration_tracker.complete_orchestration()
            
            # Build governance-aware error response
            from core.governance_enforcer import GovernanceViolation
            error_response = {
                "output": {},
                "context": {},
                "error": str(e),
                "metadata": {
                    "execution_id": execution_id,
                    "failed_at": datetime.utcnow().isoformat(),
                    "error_type": type(e).__name__
                }
            }
            if isinstance(e, GovernanceViolation):
                phase = getattr(e, 'phase', 'PRE_EXECUTION')
                error_response["governance_violation"] = {
                    "policy_id": e.policy_id,
                    "policy_name": e.policy_name,
                    "violation_type": e.violation_type,
                    "action": e.action,
                    "details": e.details,
                    "phase": phase,
                }
                error_response["error"] = (
                    f"Governance violation ({phase.lower().replace('_', '-')}): {e.policy_name} - {e.details}"
                )
                error_response["metadata"]["error_type"] = "GovernanceViolation"
            return error_response
    
    def _extract_hitl_info(self, final_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract Human-in-the-Loop (HITL) information from workflow state.
        
        Phase 2 Implementation: Enriches the super-agent response with HITL details.
        
        This method searches for HITL approval information in:
        1. agent_outputs - direct output from HITL agent
        2. shared_state - accumulated state with approval_result
        3. output - final merged output
        
        Args:
            final_state: The final workflow state after execution
            
        Returns:
            Dictionary containing HITL information if found, empty dict otherwise
        """
        hitl_info = {}
        
        # Get agent outputs
        agent_outputs = final_state.get("agent_outputs", {})
        shared_state = final_state.get("shared_state", {})
        output = final_state.get("input", {})  # For ACCUMULATE, input has the merged data
        
        # Check for HITL agents in workflow
        hitl_agent_names = []
        for agent in self.config.subAgents:
            if agent.type == "HUMAN_IN_THE_LOOP":
                hitl_agent_names.append(agent.name)
                hitl_agent_names.append(agent.id)
        
        # If no HITL agents configured, return empty
        if not hitl_agent_names:
            return hitl_info
        
        # Search for HITL output in agent_outputs
        for agent_key in hitl_agent_names:
            if agent_key in agent_outputs:
                hitl_output = agent_outputs[agent_key]
                
                # Extract key HITL fields
                hitl_info = {
                    "requestId": hitl_output.get("request_id"),
                    "executionId": hitl_output.get("execution_id"),
                    "decision": hitl_output.get("decision"),
                    "approver": hitl_output.get("approver"),
                    "decisionTimestamp": hitl_output.get("decision_timestamp"),
                    "comments": hitl_output.get("comments"),
                    "conditions": hitl_output.get("conditions", []),
                    "auditTrail": hitl_output.get("audit_trail"),
                    "status": hitl_output.get("status", "completed")
                }
                
                # Calculate wait time if we have timestamps
                audit_trail = hitl_output.get("audit_trail", {})
                request_received = audit_trail.get("request_received_at")
                decision_made = audit_trail.get("decision_made_at")
                
                if request_received and decision_made:
                    try:
                        from datetime import datetime as dt
                        # Parse ISO format timestamps
                        start = dt.fromisoformat(request_received.replace('Z', '+00:00'))
                        end = dt.fromisoformat(decision_made.replace('Z', '+00:00'))
                        wait_seconds = (end - start).total_seconds()
                        hitl_info["waitTimeSeconds"] = round(wait_seconds, 2)
                        hitl_info["waitTime"] = f"{wait_seconds:.1f}s"
                    except Exception as e:
                        logger.debug(f"Could not calculate HITL wait time: {e}")
                
                logger.info(f"🧑‍💼 HITL info extracted from agent: {agent_key}")
                logger.info(f"   Decision: {hitl_info.get('decision')}")
                approver = hitl_info.get('approver')
                approver_name = approver.get('name', 'Unknown') if isinstance(approver, dict) else 'Unknown'
                logger.info(f"   Approver: {approver_name}")
                logger.info(f"   Wait time: {hitl_info.get('waitTime', 'N/A')}")
                
                break
        
        # Also check shared_state for approval_result (from output mapping)
        if not hitl_info and "approval_result" in shared_state:
            approval_result = shared_state["approval_result"]
            hitl_info = {
                "decision": approval_result.get("decision"),
                "approver": approval_result.get("approver"),
                "decisionTimestamp": approval_result.get("timestamp"),
                "comments": approval_result.get("comments"),
                "conditions": approval_result.get("conditions", []),
                "status": "completed"
            }
            logger.info(f"🧑‍💼 HITL info extracted from shared_state.approval_result")
        
        # Check output for decision (from ACCUMULATE pattern)
        if not hitl_info and "decision" in output:
            decision = output.get("decision")
            if decision in ["APPROVED", "REJECTED", "NEEDS_REVIEW", "ESCALATED", "TIMEOUT"]:
                hitl_info = {
                    "decision": decision,
                    "approver": output.get("approver"),
                    "decisionTimestamp": output.get("decision_timestamp"),
                    "comments": output.get("comments"),
                    "conditions": output.get("conditions", []),
                    "status": "completed"
                }
                logger.info(f"🧑‍💼 HITL info extracted from output")
        
        return hitl_info
    
    def get_config_summary(self) -> Dict[str, Any]:
        """Get configuration summary for debugging"""
        return self.config_loader.export_config_summary()
    
    def get_sub_agents(self) -> list:
        """Get list of sub-agent configurations"""
        return [
            {
                "name": agent.name,
                "type": agent.type,
                "role": agent.role,
                "url": agent.endpoint.url,
                "phtn_agent_id": agent.phtnAgentId
            }
            for agent in self.config.subAgents
        ]
    
    def get_workflow_info(self) -> Dict[str, Any]:
        """Get workflow information"""
        return {
            "workflow_id": self.config.workflowId,
            "orchestration_name": self.config.orchestrationMetadata.name,
            "orchestration_version": self.config.orchestrationMetadata.version,
            "pattern": self.config.superAgent.orchestrationPattern,
            "total_nodes": len(self.config.workflow.nodes),
            "total_edges": len(self.config.workflow.edges),
            "handoff_strategy": self.config.handoffStrategy.type,
            "data_flow": self.config.handoffStrategy.dataFlow
        }


# Backward compatibility: Keep the old class name
class Orchestrator(DynamicOrchestrator):
    """
    Backward compatible Orchestrator class
    
    This is an alias to DynamicOrchestrator to maintain compatibility
    with existing code that imports 'Orchestrator'
    """
    pass

