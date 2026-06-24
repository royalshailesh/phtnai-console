# PHTN.AI Super-Agent Framework

**Version:** 7.0  
**Last Updated:** February 12, 2026  
**Status:** Production Ready

---

## Overview

The **PHTN.AI Super-Agent Framework** is a production-ready, schema-driven multi-agent orchestration platform built on **LangGraph**. It enables enterprises to orchestrate multiple AI agents in complex workflows with enterprise-grade features.

### Key Features

- **Schema-Driven Configuration**: All workflows, agents, and behaviors defined in `PHTNAI_ORCHESTRATION.json`
- **Parallel & Sequential Execution**: Support for parallel agent execution with gather/broadcast patterns
- **Real-Time Observability**: OpenTelemetry instrumentation, custom metrics, distributed tracing
- **Resilience Patterns**: Circuit breakers, retry policies, timeout management, budget enforcement
- **Human-in-the-Loop (HITL)**: Workflow checkpoints for human approval/rejection
- **Enterprise Authentication**: 17+ authentication types (OAuth2, Azure AD, GCP, AWS, Databricks)
- **30+ Content Types**: Standardized I/O types for agent communication
- **High-Volume Performance**: Optimized for 10,000+ concurrent requests

---

## Architecture

### Core Components

1. **Super-Agent (Orchestrator)**: Coordinates multiple sub-agents using LangGraph
2. **Sub-Agents**: Individual AI agents that perform specific tasks
3. **Workflow Engine**: Graph-based execution with dynamic routing
4. **A2A Communication**: JSON-RPC 2.0 protocol for agent-to-agent communication
5. **State Store**: Centralized state management with HITL support
6. **Observability Layer**: OpenTelemetry, Prometheus metrics, distributed tracing

### High-Level Flow

```
User Request → Orchestrator → Workflow Builder → Agent Execution → Response
                     ↓
              State Management
                     ↓
          Observability & Monitoring
```

---

## Quick Start

### Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Azure/GCP/AWS credentials (for LLM providers)

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp config/env.dev.template .env
# Edit .env with your credentials

# Start services
docker-compose up -d

# Run the orchestrator
python app.py
```

### Basic Usage

```python
# Example: Simple agent orchestration
POST /v1/orchestrate
{
  "workflow_id": "travel_booking",
  "input": {
    "user_request": "Book a flight from NYC to LAX",
    "budget": 500
  }
}
```

---

## Configuration

### Schema Configuration

The framework uses `PHTN_ORCHESTRATION_SCHEMA_v7.json` for all configuration:

- **Workflows**: Define agent execution graphs
- **Agents**: Configure LLM providers, prompts, and authentication
- **Content Types**: Define input/output data structures
- **Policies**: Budget limits, retry policies, circuit breakers

### Authentication

Supports 17+ authentication types:
- OAuth 2.0 (client credentials, bearer tokens)
- Azure AD / Entra ID
- GCP Service Accounts
- AWS IAM
- Databricks PAT/OAuth
- Basic Auth, API Keys, mTLS

See `clients/AUTHENTICATION.md` for detailed configuration.

---

## Use Cases

### Enterprise Travel Booking

A production example demonstrating:
- 9 specialized AI agents (search, policy check, payment, etc.)
- Parallel execution (3 agents simultaneously)
- Human approval workflows (HITL)
- Payment processing with SAGA compensation
- Average booking time: 43.6 seconds
- Success rate: 98.7%

### DRM Content Protection

Multi-agent workflow for digital rights management:
- Content analysis
- License verification
- Watermarking
- Distribution tracking

---

## Observability

### Built-in Monitoring

- **OpenTelemetry**: Distributed tracing across all agents
- **Prometheus**: Custom metrics (request count, latency, costs)
- **Azure Monitor**: Log aggregation and alerting
- **Grafana Dashboard**: Real-time visualization

### Key Metrics

- Request latency (p50, p95, p99)
- Token usage and costs per request
- Agent success/failure rates
- Circuit breaker states
- HITL approval rates

### GDPR Compliance

- PII detection and sanitization
- Audit logging with data retention policies
- User consent tracking
- Right to be forgotten support

---

## CI/CD

### Jenkins Pipeline

```bash
# Build
./cicd/scripts/build.sh

# Test
./cicd/scripts/test.sh

# Deploy to Kubernetes
./cicd/scripts/helm-publish.sh
```

### Configuration

- Pipeline: `Jenkinsfile`
- Config: `cicd/config/cicd-config.yaml`
- Helm charts included for Kubernetes deployment

---

## Project Structure

```
├── app.py                    # Main FastAPI application
├── core/                     # Core orchestration engine
│   ├── orchestration_controller.py
│   ├── workflow_builder_v2.py
│   ├── state_store.py
│   └── observability.py
├── clients/                  # A2A client & authentication
│   ├── a2a_client.py
│   └── auth_handler.py
├── observability/            # Logging and monitoring
│   ├── phtn_logger.py
│   └── middleware.py
├── config/                   # Configuration templates
│   ├── prompt_templates.yaml
│   └── otel-collector-config.yaml
├── tests/                    # Unit and load tests
├── dashboard/                # React-based monitoring UI
└── docs/                     # Documentation
```

---

## API Endpoints

### Core Endpoints

- `POST /v1/orchestrate` - Execute workflow
- `POST /v1/orchestrate/streaming` - Streaming execution
- `GET /v1/workflows` - List available workflows
- `POST /v1/hitl/approve/{execution_id}` - Approve HITL checkpoint
- `POST /v1/hitl/reject/{execution_id}` - Reject HITL checkpoint
- `GET /v1/metrics` - Prometheus metrics
- `GET /health` - Health check

---

## Performance

### Benchmarks

- **Throughput**: 10,000+ concurrent requests
- **Latency**: p95 < 2 seconds (excluding LLM inference)
- **Cost**: $0.20-$0.50 per complex workflow
- **Availability**: 99.9% uptime (with circuit breakers)

### Optimization

- Connection pooling for A2A calls
- Parallel agent execution
- Circuit breakers prevent cascade failures
- Budget enforcement prevents runaway costs
- Caching for prompt templates and schemas

---

## Development

### Running Tests

```bash
# Unit tests
pytest tests/unit/

# Load tests
cd tests/load
./run_load_test.sh
```

### Local Development

```bash
# Start with hot reload
uvicorn app:app --reload --host 0.0.0.0 --port 8000

# View logs
tail -f logs/phtn_orchestrator.log

# Check metrics
curl http://localhost:8000/v1/metrics
```

### Dashboard Development

```bash
cd dashboard
npm install
npm run dev
```

---

## Troubleshooting

### Common Issues

**Authentication Failures**
- Verify credentials in `.env`
- Check token expiration
- Enable debug logging: `LOG_LEVEL=DEBUG`

**Agent Timeout**
- Increase timeout in schema: `max_execution_time`
- Check LLM provider latency
- Review circuit breaker settings

**High Costs**
- Set budget limits in schema: `budget_limits`
- Monitor token usage in metrics
- Use cheaper models for simple tasks

---

## License

Copyright © 2026 PHTN.AI. All rights reserved.

---

## Support

- **Documentation**: This README
- **Issues**: Contact your administrator
- **Monitoring**: Check Grafana dashboard at http://localhost:3000

---

**Built with LangGraph, OpenTelemetry, and FastAPI**
