"""
PHTN.AI Super-Agent Framework

A production-ready, schema-driven multi-agent orchestration framework
built on LangGraph with enterprise features including:

- Schema-driven orchestration (PHTN-SCHEMA.json)
- Real-time observability and metrics
- Circuit breaker pattern for resilience
- Human-in-the-loop (HITL) support
- Parallel and sequential execution patterns
- A2A (Agent-to-Agent) JSON-RPC communication

Project Structure:
==================
framework/
├── src/                          # Source code (new structure)
│   ├── api/                      # FastAPI application
│   ├── config/                   # Configuration management
│   └── orchestration/            # LangGraph workflow
├── core/                         # Core utilities
├── clients/                      # External service clients
├── tests/                        # Test suite
│   ├── unit/                     # Unit tests
│   └── load/                     # Load tests (JMeter)
├── dashboard/                    # React monitoring dashboard
├── cicd/                         # CI/CD configuration
├── docs/                         # Documentation
├── scripts/                      # Operational scripts
├── .phtnai/                      # Schema configuration
│   └── PHTN-SCHEMA.json          # Orchestration schema
├── app.py                        # FastAPI entry point (legacy compat)
├── config.py                     # Config module (legacy compat)
├── graph.py                      # Legacy orchestrator
├── graph_dynamic.py              # Dynamic orchestrator
└── enhanced_orchestrator.py      # RCA-specific orchestrator

Usage:
======
    # Using the new structure (recommended)
    from src.orchestration import Orchestrator
    
    # Or for backward compatibility
    from graph_dynamic import DynamicOrchestrator
    
    orch = DynamicOrchestrator()
    result = await orch.run(payload)
"""

__version__ = "1.0.0"
__author__ = "PHTN.AI Team"
__all__ = [
    "app",
    "Orchestrator",
    "DynamicOrchestrator",
]

