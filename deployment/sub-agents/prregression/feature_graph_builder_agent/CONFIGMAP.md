# CONFIGMAP.md — `oreilly-prregression-feature-graph-builder`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/prregression/sub-agents/feature_graph_builder_agent/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-prregression-feature-graph-builder-config \
    PHTNAI_OPENAI_MODEL=gpt-4o-mini \
    MAX_CONCURRENT_REQUESTS=50 \
    HTTPX_MAX_CONNECTIONS=100 \
    HTTPX_MAX_KEEPALIVE_CONNECTIONS=20 \
    HTTPX_KEEPALIVE_EXPIRY=30 \
    IO_THREAD_POOL_SIZE=10 \
    SHUTDOWN_TIMEOUT_SECONDS=15 \
    PHTN_MOCK_LLM_ENABLED=false \
    PHTNAI_PUBLIC_HOST=<cluster-ingress-hostname>
```

| Variable | Default | Description |
|---|---|---|
| `PHTNAI_OPENAI_MODEL` | `gpt-4o-mini` | Default LLM model |
| `MAX_CONCURRENT_REQUESTS` | `50` | Max in-flight HTTP requests |
| `HTTPX_MAX_CONNECTIONS` | `100` | httpx connection pool size |
| `HTTPX_MAX_KEEPALIVE_CONNECTIONS` | `20` | httpx keep-alive pool size |
| `HTTPX_KEEPALIVE_EXPIRY` | `30` | httpx keep-alive expiry seconds |
| `IO_THREAD_POOL_SIZE` | `10` | Thread pool size for sync I/O |
| `SHUTDOWN_TIMEOUT_SECONDS` | `15` | Graceful shutdown timeout |
| `PHTN_MOCK_LLM_ENABLED` | `false` | Set true to use mock LLM responses (testing only) |
| `PHTNAI_PUBLIC_HOST` | `<cluster-ingress-hostname>` | Public hostname for agent card URLs |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-prregression-feature-graph-builder-secret \
    --from-literal=OPENAI_API_KEY=REPLACE_ME \
    --from-literal=GITHUB_TOKEN=REPLACE_ME
```

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key for LLM calls |
| `GITHUB_TOKEN` | GitHub personal access token for repo API calls |

---

## Health check

```
GET http://oreilly-prregression-feature-graph-builder:8080/health
```

## Agent card

```
GET http://oreilly-prregression-feature-graph-builder:8080/.well-known/agent-card.json
```
