from typing import Any, Dict, Optional
from langgraph.graph import StateGraph, END
from pydantic import BaseModel
from config import SUB_AGENTS, GOVERNANCE_ENFORCEMENT_ENABLED, GOVERNANCE_POLICIES, GOVERNANCE_GUARDRAILS, GOVERNANCE_FAIL_MODE
from clients.a2a_client import A2AClient
import logging

logger = logging.getLogger(__name__)

# Global reference to orchestration tracker (will be set by app.py)
_orchestration_tracker = None

# Governance enforcer (lazy-initialized)
_governance_enforcer = None


def set_orchestration_tracker(tracker):
    """Set the global orchestration tracker"""
    global _orchestration_tracker
    _orchestration_tracker = tracker


def _get_governance_enforcer():
    """Lazy-initialize the governance enforcer from schema config."""
    global _governance_enforcer
    if _governance_enforcer is not None:
        return _governance_enforcer
    if not GOVERNANCE_ENFORCEMENT_ENABLED:
        return None
    try:
        from core.governance_enforcer import GovernanceEnforcer
        _governance_enforcer = GovernanceEnforcer(
            policies=GOVERNANCE_POLICIES,
            guardrails=GOVERNANCE_GUARDRAILS,
            enabled=True,
            fail_mode=GOVERNANCE_FAIL_MODE,
        )
        return _governance_enforcer
    except Exception as e:
        logger.warning(f"Failed to initialize GovernanceEnforcer: {e}")
        return None


class OrchestratorState(BaseModel):
    input: Dict[str, Any]
    context: Dict[str, Any] = {}
    step: int = 0

async def call_agent(state: OrchestratorState, agent_index: int) -> OrchestratorState:
    agent = SUB_AGENTS[agent_index]
    agent_name = agent["name"]
    agent_id = agent.get("id", agent_name)
    
    # Emit "processing" status to tracker
    if _orchestration_tracker:
        _orchestration_tracker.update_agent_status(agent_name, "processing")
        logger.info(f"Agent {agent_name} started processing")
    
    try:
        # ── Pre-Execution Governance Check ────────────────────────────────
        enforcer = _get_governance_enforcer()
        if enforcer:
            try:
                enforcer.pre_execution_check(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    input_data=state.input,
                    context=state.context,
                )
            except Exception as gov_error:
                from core.governance_enforcer import GovernanceViolation
                if isinstance(gov_error, GovernanceViolation):
                    if _orchestration_tracker:
                        _orchestration_tracker.update_agent_status(agent_name, "blocked")
                    logger.error(
                        f"Agent {agent_name} BLOCKED by governance: "
                        f"{gov_error.policy_name} ({gov_error.violation_type})"
                    )
                    raise
                logger.warning(f"Governance pre-check error for {agent_name}: {gov_error}")

        # ── A2A Call ──────────────────────────────────────────────────────
        client = A2AClient(agent["url"])
        params = {"input": state.input, "context": state.context}
        result = await client.rpc("agent.execute", params)
        res = result.get("result", {})
        output = res.get("output", {})
        context = res.get("context", {})

        # ── Post-Execution Governance Check ───────────────────────────────
        if enforcer and output:
            try:
                enforcer.post_execution_check(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    input_data=state.input,
                    output_data=output,
                    context=state.context,
                )
            except Exception as gov_error:
                from core.governance_enforcer import GovernanceViolation
                if isinstance(gov_error, GovernanceViolation):
                    if _orchestration_tracker:
                        _orchestration_tracker.update_agent_status(agent_name, "blocked")
                    logger.error(
                        f"Agent {agent_name} output BLOCKED by governance: "
                        f"{gov_error.policy_name} ({gov_error.violation_type})"
                    )
                    raise
                logger.warning(f"Governance post-check error for {agent_name}: {gov_error}")
        
        # Emit "completed" status to tracker
        if _orchestration_tracker:
            _orchestration_tracker.update_agent_status(agent_name, "completed")
            logger.info(f"Agent {agent_name} completed successfully")
        
        # Merge output with previous state to accumulate results from all agents
        merged_input = {**state.input, **(output if output else {})}
        merged_context = {**state.context, **(context if context else {})}
        
        next_state = OrchestratorState(input=merged_input, context=merged_context, step=agent_index + 1)
        return next_state
        
    except Exception as e:
        from core.governance_enforcer import GovernanceViolation
        if isinstance(e, GovernanceViolation):
            raise

        # Emit "error" status to tracker
        if _orchestration_tracker:
            _orchestration_tracker.update_agent_status(agent_name, "error")
            logger.error(f"Agent {agent_name} failed: {str(e)}", exc_info=True)
        
        # Log full exception for debugging
        import traceback
        logger.error(f"Full traceback for {agent_name}:\n{traceback.format_exc()}")
        
        # Re-raise to maintain error handling
        raise

class Orchestrator:
    def __init__(self):
        self.graph = StateGraph(OrchestratorState)
        
        # Create individual async functions for each agent to properly handle awaiting
        async def agent_0_handler(state: OrchestratorState) -> OrchestratorState:
            return await call_agent(state, 0)
        
        async def agent_1_handler(state: OrchestratorState) -> OrchestratorState:
            return await call_agent(state, 1)
            
        async def agent_2_handler(state: OrchestratorState) -> OrchestratorState:
            return await call_agent(state, 2)
            
        async def agent_3_handler(state: OrchestratorState) -> OrchestratorState:
            return await call_agent(state, 3)
            
        async def agent_4_handler(state: OrchestratorState) -> OrchestratorState:
            return await call_agent(state, 4)
        
        # Add nodes with proper async handlers
        handlers = [agent_0_handler, agent_1_handler, agent_2_handler, agent_3_handler, agent_4_handler]
        for i in range(min(len(SUB_AGENTS), len(handlers))):
            self.graph.add_node(f"agent_{i}", handlers[i])
            
        # Add edges (only for agents that were actually added as nodes)
        num_agents = min(len(SUB_AGENTS), len(handlers))
        for i in range(num_agents - 1):
            self.graph.add_edge(f"agent_{i}", f"agent_{i+1}")
        self.graph.add_edge(f"agent_{num_agents-1}", END)
        self.graph.set_entry_point("agent_0")
        self.app = self.graph.compile()

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Start orchestration tracking
        if _orchestration_tracker:
            _orchestration_tracker.start_orchestration()
            logger.info("Orchestration started - tracking enabled")
        
        try:
            state = OrchestratorState(input=payload, context={})
            final = await self.app.ainvoke(state)
            
            # Complete orchestration tracking
            if _orchestration_tracker:
                _orchestration_tracker.complete_orchestration()
                logger.info("Orchestration completed successfully")
            
            # Handle both dict and OrchestratorState returns
            if isinstance(final, dict):
                return {"output": final.get("input", final), "context": final.get("context", {})}
            else:
                return {"output": final.input, "context": final.context}
            
        except Exception as e:
            # Mark orchestration as completed even on error
            if _orchestration_tracker:
                _orchestration_tracker.complete_orchestration()
                logger.error(f"Orchestration failed: {str(e)}")
            raise
