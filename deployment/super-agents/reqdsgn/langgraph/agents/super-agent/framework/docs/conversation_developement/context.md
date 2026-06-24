# PHTN.AI Super-Agent Framework: Codebase and Use Case Overview

## Overview

The PHTN.AI Super-Agent Framework is an enterprise-grade, multi-agent orchestration platform designed for complex, compliance-driven workflows such as Know Your Supplier (KYS) and root cause analysis. It leverages advanced orchestration, observability, and human-in-the-loop (HITL) capabilities, with a strong focus on GDPR compliance and modular agentic AI architecture.

## Main Use Case

- **KYS (Know Your Supplier) Automation**: Automates supplier onboarding, risk assessment, and compliance checks by orchestrating multiple specialized AI agents and deterministic modules.
- **Root Cause Analysis**: Provides trace, log, and metrics analysis for incident investigation and resolution.
- **Human-on-Exception**: Supports escalation to human reviewers for approvals or ambiguous cases.

## Architecture Summary

- **Super-Agent (Orchestrator)**: Central controller managing workflow state, routing, decision logic, error handling, audit logging, and human escalation.
- **Sub-Agents**: Specialized agents for discrete tasks (e.g., work allocation, preliminary checks, data collection, outreach, document analysis, screening, mitigation).
- **Data Sources**: Integrates with official registries, commercial data providers, compliance sources, internal systems, supplier documents, and operational artifacts.
- **Observability**: Enterprise-grade metrics, tracing, and logging with PII sanitization and OpenTelemetry support.
- **Concurrency & Circuit Breakers**: High-volume request handling, kill switches, degradation controllers, and step budget enforcement for reliability.
- **HITL Workflow**: State store for workflow checkpoints, approval/rejection endpoints, and escalation management.

## Key Modules

- `core/`: Orchestration, observability, concurrency, state management, PII sanitization, schema validation, budget enforcement.
- `app.py`: Main FastAPI application, API endpoints for orchestration, health, metrics, HITL, chat, and diagnostics.
- `dashboard/`: Frontend dashboard for monitoring and interaction.
- `clients/`: API clients and authentication handlers.
- `config/`: Configuration files and prompt templates.
- `docs/`: Architecture diagrams, process flows, and requirements.

## Agentic AI Architecture (LangGraph-based)

- **Super-Agent** orchestrates multiple streams, each with its own sub-agent and task modules.
- **Sub-Agents** handle specific workflow segments (e.g., allocation, checks, collection, outreach, analysis, screening).
- **Human-in-the-Loop** is triggered on exceptions or ambiguous cases, pausing workflows for manual review.

## Compliance & Observability

- All observability data is PII-free by design.
- GDPR Article 30 audit trail support.
- Prometheus and OpenTelemetry integration for metrics and tracing.

## Extensibility

- Modular agent design allows easy addition of new agents or data sources.
- Jinja2-based prompt templating for LLM-powered agents.
- API endpoints for orchestration, chat, metrics, health, and diagnostics.

---

This document provides a high-level context for future development and requirements related to conversation and orchestration features.
