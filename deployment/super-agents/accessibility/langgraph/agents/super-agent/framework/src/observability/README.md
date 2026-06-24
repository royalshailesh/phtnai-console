# PHTN Observability for Super Agent

## Quick Start

```bash
# 1. Install dependencies
pip install elasticsearch psutil

# 2. Test the integration
cd /Users/senthilkumar_sh/Downloads/office/PHTN/8-Development/Product/source/phtnai-framework/phtnai-superagent-framework/langgraph/agents/super-agent/framework
python3 test_phtn_logging.py

# 3. Verify in Kibana
open http://localhost:5601
# Index: phtn-agent-logs-*
# Filter: agent_name: "super-agent"
```

## Usage

```python
from observability.phtn_logger import get_phtn_logger
import uuid
import time

# Initialize logger
logger = get_phtn_logger(
    es_url="http://localhost:9200",
    customer_id="gsk",
    agent_name="super-agent"
)

# Log agent request
request_id = str(uuid.uuid4())
start_time = time.time()

# ... your agent logic ...

latency_ms = (time.time() - start_time) * 1000

logger.log_agent_request(
    request_id=request_id,
    method="POST",
    endpoint="/agent/task/analyze",
    status=200,
    latency_ms=latency_ms,
    agent_type="super-agent",
    model="gpt-4",  # if LLM was used
    prompt_tokens=100,
    completion_tokens=50,
    total_tokens=150,
    cost=0.009,
    x_phtnai_id="group1|gsk|ai-platform|ml-ops|super-agent|user1|agent1|production|app1|corr1"
)
```

## What Gets Logged

- ✅ **System Metrics**: CPU, memory, disk, network (→ Prometheus)
- ✅ **Cost/Tokens**: LLM usage and cost (→ InfluxDB)
- ✅ **Traces**: Distributed tracing with trace_id (→ Jaeger)
- ✅ **Logs**: Full request logs (→ Elasticsearch)

## Files

- `phtn_logger.py`: Main logger implementation
- `__init__.py`: Module exports
- `../test_phtn_logging.py`: Test script
- `../INTEGRATION_GUIDE.md`: Full integration guide

## Documentation

See `INTEGRATION_GUIDE.md` for detailed examples and API reference.

