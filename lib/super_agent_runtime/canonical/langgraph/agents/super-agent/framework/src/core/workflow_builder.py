"""
Dynamic Workflow Builder for LangGraph

Builds LangGraph StateGraph dynamically from PHTN-SCHEMA.json configuration
Supports multiple orchestration patterns and handoff strategies
"""

import logging
from typing import Dict, Any, Callable, List, Optional
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

from .config_loader import (
    ConfigLoader,
    OrchestrationConfig,
    WorkflowNodeConfig,
    SubAgentConfig,
    HandoffStrategyConfig
)

logger = logging.getLogger(__name__)


class WorkflowState(BaseModel):
    """
    Global workflow state shared across all nodes
    Based on PHTNAI handoff strategy with ACCUMULATE data flow
    """
    # Core state
    workflow_id: str
    execution_id: str
    phtn_agent_id: str
    
    # Input/Output
    input: Dict[str, Any] = Field(default_factory=dict)
    output: Dict[str, Any] = Field(default_factory=dict)
    
    # Execution context
    current_node: str = ""
    visited_nodes: List[str] = Field(default_factory=list)
    step: int = 0
    
    # Shared state between agents (ACCUMULATE pattern)
    shared_state: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    
    # Error handling
    errors: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Tracing context
    trace_id: str = ""
    span_id: str = ""
    
    # Cost tracking
    token_usage: Dict[str, Any] = Field(default_factory=dict)
    estimated_cost: float = 0.0
    
    class Config:
        arbitrary_types_allowed = True


class WorkflowBuilder:
    """
    Builds LangGraph StateGraph dynamically from orchestration configuration
    
    Supports:
    - Multiple orchestration patterns (SEQUENTIAL, PARALLEL, CONDITIONAL, etc.)
    - Dynamic handoff strategies (DIRECT, QUEUE_BASED, etc.)
    - Input/output mapping between agents
    - Error handling and retry logic
    """
    
    def __init__(self, config: OrchestrationConfig, orchestration_tracker=None):
        """
        Initialize WorkflowBuilder
        
        Args:
            config: Orchestration configuration
            orchestration_tracker: Optional tracker for real-time status updates
        """
        self.config = config
        self.orchestration_tracker = orchestration_tracker
        self.sub_agents_map = {agent.id: agent for agent in config.subAgents}
        self.workflow_config = config.workflow
        self.handoff_strategy = config.handoffStrategy
        
        logger.info(f"WorkflowBuilder initialized for: {config.orchestrationMetadata.name}")
        logger.info(f"  Pattern: {config.superAgent.orchestrationPattern}")
        logger.info(f"  Handoff: {config.handoffStrategy.type}")
        logger.info(f"  Data Flow: {config.handoffStrategy.dataFlow}")
    
    def build(self) -> StateGraph:
        """
        Build LangGraph StateGraph from configuration
        
        Returns:
            Compiled StateGraph ready for execution
        """
        logger.info("🏗️  Building LangGraph workflow...")
        
        # Create graph
        graph = StateGraph(WorkflowState)
        
        # Add nodes
        for node_config in self.workflow_config.nodes:
            if node_config.type in ["START", "END"]:
                # Skip START/END nodes (handled by LangGraph entry/exit points)
                continue
            
            handler = self._create_node_handler(node_config)
            graph.add_node(node_config.id, handler)
            logger.info(f"  ✅ Added node: {node_config.id} ({node_config.type})")
        
        # Add edges
        for edge_config in self.workflow_config.edges:
            source = edge_config.source
            target = edge_config.target
            
            # Skip edges from/to START/END nodes
            if source == self.workflow_config.startNode:
                # Find first real node after START
                first_node = self._get_first_node_after_start()
                if first_node:
                    graph.set_entry_point(first_node)
                    logger.info(f"  ✅ Set entry point: {first_node}")
                continue
            
            if target == self.workflow_config.endNode:
                # Connect to END
                graph.add_edge(source, END)
                logger.info(f"  ✅ Added edge: {source} → END")
                continue
            
            # Regular edge
            if edge_config.condition:
                # Conditional edge
                condition_handler = self._create_condition_handler(edge_config)
                graph.add_conditional_edges(
                    source,
                    condition_handler,
                    {
                        edge_config.label or "default": target,
                        "fallback": END
                    }
                )
                logger.info(f"  ✅ Added conditional edge: {source} → {target} (condition: {edge_config.condition})")
            else:
                # Direct edge
                graph.add_edge(source, target)
                logger.info(f"  ✅ Added edge: {source} → {target}")
        
        # Compile graph
        compiled_graph = graph.compile()
        logger.info("✅ LangGraph workflow built successfully")
        
        return compiled_graph
    
    def _get_first_node_after_start(self) -> Optional[str]:
        """Get the first node after START node"""
        for edge in self.workflow_config.edges:
            if edge.source == self.workflow_config.startNode:
                return edge.target
        return None
    
    def _create_node_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """
        Create handler function for a workflow node
        
        Args:
            node_config: Node configuration
            
        Returns:
            Async handler function
        """
        node_type = node_config.type
        node_id = node_config.id
        
        if node_type == "AGENT":
            return self._create_agent_handler(node_config)
        elif node_type == "CONDITION":
            return self._create_condition_node_handler(node_config)
        elif node_type == "PARALLEL":
            return self._create_parallel_handler(node_config)
        elif node_type == "TRANSFORM":
            return self._create_transform_handler(node_config)
        elif node_type == "LOOP":
            return self._create_loop_handler(node_config)
        else:
            raise ValueError(f"Unsupported node type: {node_type}")
    
    def _create_agent_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for AGENT node"""
        agent_id = node_config.agentId
        agent_config = self.sub_agents_map.get(agent_id)
        
        if not agent_config:
            raise ValueError(f"Agent {agent_id} not found in configuration")
        
        agent_name = agent_config.name
        
        async def agent_handler(state: WorkflowState) -> WorkflowState:
            """Execute agent with handoff"""
            logger.info(f"🚀 Executing agent: {agent_name}")
            
            # Update tracker: processing
            if self.orchestration_tracker:
                self.orchestration_tracker.update_agent_status(agent_name, "processing")
            
            try:
                # Import A2A client
                from ..clients.a2a_client import A2AClient
                
                # Apply input mapping
                agent_input = self._apply_input_mapping(state, node_config.inputMapping or {})
                
                # Call agent via A2A
                client = A2AClient(agent_config.endpoint.url)
                params = {"input": agent_input, "context": state.context}
                
                result = await client.rpc("agent.execute", params)
                agent_result = result.get("result", {})
                agent_output = agent_result.get("output", {})
                agent_context = agent_result.get("context", {})
                
                # Apply output mapping based on handoff strategy
                state = self._apply_handoff_strategy(
                    state,
                    agent_output,
                    agent_context,
                    node_config.outputMapping or {}
                )
                
                # Update state
                state.current_node = node_config.id
                state.visited_nodes.append(node_config.id)
                state.step += 1
                
                # Update tracker: completed
                if self.orchestration_tracker:
                    self.orchestration_tracker.update_agent_status(agent_name, "completed")
                
                logger.info(f"✅ Agent {agent_name} completed successfully")
                return state
                
            except Exception as e:
                logger.error(f"❌ Agent {agent_name} failed: {str(e)}", exc_info=True)
                
                # Update tracker: error
                if self.orchestration_tracker:
                    self.orchestration_tracker.update_agent_status(agent_name, "error")
                
                # Handle error based on strategy
                error_strategy = node_config.errorHandling.get("strategy", "FAIL") if node_config.errorHandling else "FAIL"
                
                if error_strategy == "FAIL":
                    raise
                elif error_strategy == "SKIP":
                    logger.warning(f"⚠️  Skipping failed agent: {agent_name}")
                    state.errors.append({
                        "agent": agent_name,
                        "error": str(e),
                        "strategy": "SKIP"
                    })
                    return state
                elif error_strategy == "RETRY":
                    # Retry logic would go here
                    raise
                else:
                    raise
        
        return agent_handler
    
    def _apply_input_mapping(self, state: WorkflowState, mapping: Dict[str, str]) -> Dict[str, Any]:
        """
        Apply input mapping from state to agent input
        
        Uses JSONPath-like expressions to extract data from state
        """
        import jmespath
        
        if not mapping:
            # No mapping, pass entire input
            return state.input
        
        agent_input = {}
        state_dict = state.dict()
        
        for target_key, source_path in mapping.items():
            try:
                # Use JMESPath to extract value
                value = jmespath.search(source_path, state_dict)
                agent_input[target_key] = value
            except Exception as e:
                logger.warning(f"Failed to map {source_path} to {target_key}: {e}")
        
        return agent_input
    
    def _apply_handoff_strategy(
        self,
        state: WorkflowState,
        agent_output: Dict[str, Any],
        agent_context: Dict[str, Any],
        output_mapping: Dict[str, str]
    ) -> WorkflowState:
        """
        Apply handoff strategy to merge agent output into state
        
        Supports:
        - PASS_THROUGH: Replace state with agent output
        - ACCUMULATE: Merge agent output into state (default)
        - MERGE: Deep merge
        - SPLIT: Split output to multiple state keys
        """
        data_flow = self.handoff_strategy.dataFlow
        
        if data_flow == "PASS_THROUGH":
            # Replace input with agent output
            state.input = agent_output
            state.context = agent_context
            
        elif data_flow == "ACCUMULATE":
            # Merge agent output into input (accumulate results)
            state.input = {**state.input, **agent_output}
            state.context = {**state.context, **agent_context}
            
            # Also store in shared_state for cross-agent access
            if output_mapping:
                for state_key, output_key in output_mapping.items():
                    if output_key in agent_output:
                        state.shared_state[state_key] = agent_output[output_key]
            else:
                # Store entire output in shared_state
                state.shared_state.update(agent_output)
        
        elif data_flow == "MERGE":
            # Deep merge
            state.input = self._deep_merge(state.input, agent_output)
            state.context = self._deep_merge(state.context, agent_context)
        
        elif data_flow == "SPLIT":
            # Split output based on mapping
            if output_mapping:
                for state_key, output_key in output_mapping.items():
                    if output_key in agent_output:
                        state.shared_state[state_key] = agent_output[output_key]
        
        return state
    
    def _deep_merge(self, dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge two dictionaries"""
        result = dict1.copy()
        for key, value in dict2.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    def _create_condition_node_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for CONDITION node"""
        async def condition_handler(state: WorkflowState) -> WorkflowState:
            # Condition evaluation logic
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return condition_handler
    
    def _create_condition_handler(self, edge_config) -> Callable:
        """Create condition evaluator for conditional edges"""
        condition_expr = edge_config.condition
        
        def condition_evaluator(state: WorkflowState) -> str:
            import jmespath
            # Evaluate condition
            result = jmespath.search(condition_expr, state.dict())
            return edge_config.label if result else "fallback"
        
        return condition_evaluator
    
    def _create_parallel_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for PARALLEL node"""
        async def parallel_handler(state: WorkflowState) -> WorkflowState:
            # Parallel execution logic
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return parallel_handler
    
    def _create_transform_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for TRANSFORM node"""
        async def transform_handler(state: WorkflowState) -> WorkflowState:
            # Data transformation logic
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return transform_handler
    
    def _create_loop_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for LOOP node"""
        async def loop_handler(state: WorkflowState) -> WorkflowState:
            # Loop execution logic
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return loop_handler

