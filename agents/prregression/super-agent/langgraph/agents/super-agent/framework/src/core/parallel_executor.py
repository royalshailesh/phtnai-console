"""
Parallel Executor for PHTN.AI Super-Agent Framework

Handles parallel execution of multiple agents with:
- BROADCAST handoff (1-to-many)
- GATHER handoff (many-to-1)
- Partial success support
- Timeout management
- Error handling strategies

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


logger = logging.getLogger(__name__)


class FailureStrategy(Enum):
    """Failure handling strategies for parallel execution."""
    FAIL_FAST = "FAIL_FAST"  # Stop on first failure
    FAIL_SLOW = "FAIL_SLOW"  # Wait for all, then fail if any failed
    IGNORE = "IGNORE"  # Ignore failures, return partial results


@dataclass
class ParallelExecutionResult:
    """Result of parallel execution."""
    success: bool
    results: Dict[str, Any]  # agent_id -> result
    errors: Dict[str, Exception]  # agent_id -> error
    execution_times: Dict[str, float]  # agent_id -> duration
    total_duration: float
    partial_success: bool  # True if some succeeded


class ParallelExecutor:
    """
    Executes multiple agents in parallel with advanced handoff strategies.
    
    Features:
    - Concurrent execution using asyncio
    - BROADCAST: Send same input to all agents
    - GATHER: Collect all results into single output
    - Partial success: Continue if minimum agents succeed
    - Timeout per agent
    - Error handling strategies
    """
    
    def __init__(
        self,
        max_concurrency: int = 10,
        default_timeout: int = 30,
        failure_strategy: FailureStrategy = FailureStrategy.FAIL_FAST
    ):
        """
        Initialize parallel executor.
        
        Args:
            max_concurrency: Maximum number of concurrent agent executions
            default_timeout: Default timeout per agent (seconds)
            failure_strategy: How to handle failures
        """
        self.max_concurrency = max_concurrency
        self.default_timeout = default_timeout
        self.failure_strategy = failure_strategy
        self.semaphore = asyncio.Semaphore(max_concurrency)
    
    async def execute_parallel(
        self,
        agents: List[Dict[str, Any]],
        input_data: Dict[str, Any],
        agent_executor_func: callable,
        min_success_count: Optional[int] = None,
        timeout_per_agent: Optional[int] = None,
        failure_strategy: Optional[FailureStrategy] = None
    ) -> ParallelExecutionResult:
        """
        Execute multiple agents in parallel with BROADCAST/GATHER pattern.
        
        Args:
            agents: List of agent configurations
            input_data: Input data to broadcast to all agents
            agent_executor_func: Async function to execute each agent
            min_success_count: Minimum agents that must succeed (for partial success)
            timeout_per_agent: Timeout per agent (overrides default)
            failure_strategy: Failure handling strategy (overrides default)
            
        Returns:
            ParallelExecutionResult with results, errors, and timing info
        """
        import time
        start_time = time.time()
        
        timeout = timeout_per_agent or self.default_timeout
        strategy = failure_strategy or self.failure_strategy
        
        logger.info(
            f"Starting parallel execution of {len(agents)} agents "
            f"(max_concurrency={self.max_concurrency}, timeout={timeout}s, "
            f"strategy={strategy.value})"
        )
        
        # Create tasks for all agents
        tasks = []
        for agent in agents:
            task = self._execute_single_agent(
                agent=agent,
                input_data=input_data,
                agent_executor_func=agent_executor_func,
                timeout=timeout
            )
            tasks.append((agent['id'], task))
        
        # Execute based on failure strategy
        if strategy == FailureStrategy.FAIL_FAST:
            results, errors, exec_times = await self._execute_fail_fast(tasks)
        else:
            results, errors, exec_times = await self._execute_fail_slow(tasks)
        
        total_duration = time.time() - start_time
        
        # Determine success
        success_count = len(results)
        total_count = len(agents)
        
        if min_success_count:
            # Partial success mode
            success = success_count >= min_success_count
            partial_success = success_count > 0 and success_count < total_count
        else:
            # All-or-nothing mode
            success = success_count == total_count
            partial_success = False
        
        logger.info(
            f"Parallel execution completed: {success_count}/{total_count} succeeded "
            f"in {total_duration:.2f}s (success={success}, partial={partial_success})"
        )
        
        return ParallelExecutionResult(
            success=success,
            results=results,
            errors=errors,
            execution_times=exec_times,
            total_duration=total_duration,
            partial_success=partial_success
        )
    
    async def _execute_single_agent(
        self,
        agent: Dict[str, Any],
        input_data: Dict[str, Any],
        agent_executor_func: callable,
        timeout: int
    ) -> Tuple[str, Any, float]:
        """
        Execute a single agent with timeout and semaphore control.
        
        Args:
            agent: Agent configuration
            input_data: Input data for agent
            agent_executor_func: Function to execute agent
            timeout: Timeout in seconds
            
        Returns:
            Tuple of (agent_id, result, execution_time)
            
        Raises:
            Exception: Any error during execution
        """
        import time
        agent_id = agent['id']
        agent_name = agent['name']
        
        async with self.semaphore:
            logger.debug(f"Executing agent: {agent_name} (id={agent_id})")
            start_time = time.time()
            
            try:
                # Execute with timeout
                result = await asyncio.wait_for(
                    agent_executor_func(agent, input_data),
                    timeout=timeout
                )
                
                execution_time = time.time() - start_time
                logger.debug(
                    f"Agent {agent_name} completed successfully in {execution_time:.2f}s"
                )
                
                return (agent_id, result, execution_time)
                
            except asyncio.TimeoutError:
                execution_time = time.time() - start_time
                logger.error(
                    f"Agent {agent_name} timed out after {timeout}s"
                )
                raise TimeoutError(
                    f"Agent {agent_name} execution timed out after {timeout}s"
                )
                
            except Exception as e:
                execution_time = time.time() - start_time
                logger.error(
                    f"Agent {agent_name} failed after {execution_time:.2f}s: {str(e)}"
                )
                raise
    
    async def _execute_fail_fast(
        self,
        tasks: List[Tuple[str, asyncio.Task]]
    ) -> Tuple[Dict[str, Any], Dict[str, Exception], Dict[str, float]]:
        """
        Execute tasks with FAIL_FAST strategy.
        
        Stops on first error and cancels remaining tasks.
        
        Args:
            tasks: List of (agent_id, task) tuples
            
        Returns:
            Tuple of (results, errors, execution_times)
        """
        results = {}
        errors = {}
        execution_times = {}
        
        # Wait for first completion or error
        pending = [task for _, task in tasks]
        agent_id_map = {task: agent_id for agent_id, task in tasks}
        
        while pending:
            done, pending = await asyncio.wait(
                pending,
                return_when=asyncio.FIRST_COMPLETED
            )
            
            for task in done:
                agent_id = agent_id_map[task]
                
                try:
                    agent_id_result, result, exec_time = await task
                    results[agent_id] = result
                    execution_times[agent_id] = exec_time
                    
                except Exception as e:
                    errors[agent_id] = e
                    execution_times[agent_id] = 0.0
                    
                    # Cancel all pending tasks
                    for pending_task in pending:
                        pending_task.cancel()
                    
                    logger.warning(
                        f"FAIL_FAST: Agent {agent_id} failed, cancelling {len(pending)} pending tasks"
                    )
                    
                    # Wait for cancellations
                    if pending:
                        await asyncio.gather(*pending, return_exceptions=True)
                    
                    return results, errors, execution_times
        
        return results, errors, execution_times
    
    async def _execute_fail_slow(
        self,
        tasks: List[Tuple[str, asyncio.Task]]
    ) -> Tuple[Dict[str, Any], Dict[str, Exception], Dict[str, float]]:
        """
        Execute tasks with FAIL_SLOW or IGNORE strategy.
        
        Waits for all tasks to complete regardless of errors.
        
        Args:
            tasks: List of (agent_id, task) tuples
            
        Returns:
            Tuple of (results, errors, execution_times)
        """
        results = {}
        errors = {}
        execution_times = {}
        
        # Wait for all tasks
        task_results = await asyncio.gather(
            *[task for _, task in tasks],
            return_exceptions=True
        )
        
        # Process results
        for (agent_id, _), task_result in zip(tasks, task_results):
            if isinstance(task_result, Exception):
                errors[agent_id] = task_result
                execution_times[agent_id] = 0.0
            else:
                agent_id_result, result, exec_time = task_result
                results[agent_id] = result
                execution_times[agent_id] = exec_time
        
        return results, errors, execution_times
    
    def gather_results(
        self,
        execution_result: ParallelExecutionResult,
        merge_strategy: str = "merge"
    ) -> Dict[str, Any]:
        """
        Gather results from parallel execution into single output.
        
        Args:
            execution_result: Result from execute_parallel
            merge_strategy: How to merge results ("merge", "array", "dict")
            
        Returns:
            Merged output data
        """
        if merge_strategy == "merge":
            # Merge all results into single dict
            gathered = {}
            for agent_id, result in execution_result.results.items():
                if isinstance(result, dict):
                    gathered.update(result)
                else:
                    gathered[agent_id] = result
            return gathered
            
        elif merge_strategy == "array":
            # Return results as array
            return {
                "results": list(execution_result.results.values()),
                "agent_ids": list(execution_result.results.keys())
            }
            
        elif merge_strategy == "dict":
            # Return results as dict keyed by agent_id
            return {
                "results": execution_result.results,
                "errors": {k: str(v) for k, v in execution_result.errors.items()},
                "execution_times": execution_result.execution_times,
                "total_duration": execution_result.total_duration,
                "success": execution_result.success,
                "partial_success": execution_result.partial_success
            }
        
        else:
            raise ValueError(f"Unknown merge strategy: {merge_strategy}")
    
    def broadcast_input(
        self,
        input_data: Dict[str, Any],
        agents: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Broadcast input data to all agents (1-to-many).
        
        Args:
            input_data: Input data to broadcast
            agents: List of agent configurations
            
        Returns:
            Dict mapping agent_id to input data
        """
        # For now, simple broadcast (same data to all)
        # Can be enhanced with per-agent input mapping
        return {agent['id']: input_data for agent in agents}

