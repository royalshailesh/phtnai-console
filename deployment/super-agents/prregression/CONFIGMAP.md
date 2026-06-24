# CONFIGMAP.md — `oreilly-prregression-super-agent`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/prregression/super-agent/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-prregression-super-agent-config \
    PHTNAI_PRODUCT=prregression \
    BFF_URL=http://oreilly-backend:8080 \
    AGENT_URL_CODE_GRAPH_BUILDER_AGENT=http://oreilly-prregression-code-graph-builder:8080 \
    AGENT_URL_FEATURE_GRAPH_BUILDER_AGENT=http://oreilly-prregression-feature-graph-builder:8080 \
    AGENT_URL_PR_DIFF_ANALYZER_AGENT=http://oreilly-prregression-pr-diff-analyzer:8080 \
    AGENT_URL_REGRESSION_SELECTOR_AGENT=http://oreilly-prregression-regression-selector:8080 \
    AGENT_URL_TEST_BANK_BUILDER_AGENT=http://oreilly-prregression-test-bank-builder:8080
```

| Variable | Default | Description |
|---|---|---|
| `PHTNAI_PRODUCT` | `prregression` | Which product this super-agent orchestrates |
| `BFF_URL` | `http://oreilly-backend:8080` | Backend BFF URL for event streaming |
| `AGENT_URL_CODE_GRAPH_BUILDER_AGENT` | `http://oreilly-prregression-code-graph-builder:8080` | k8s Service URL for code_graph_builder_agent |
| `AGENT_URL_FEATURE_GRAPH_BUILDER_AGENT` | `http://oreilly-prregression-feature-graph-builder:8080` | k8s Service URL for feature_graph_builder_agent |
| `AGENT_URL_PR_DIFF_ANALYZER_AGENT` | `http://oreilly-prregression-pr-diff-analyzer:8080` | k8s Service URL for pr_diff_analyzer_agent |
| `AGENT_URL_REGRESSION_SELECTOR_AGENT` | `http://oreilly-prregression-regression-selector:8080` | k8s Service URL for regression_selector_agent |
| `AGENT_URL_TEST_BANK_BUILDER_AGENT` | `http://oreilly-prregression-test-bank-builder:8080` | k8s Service URL for test_bank_builder_agent |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-prregression-super-agent-secret \
    --from-literal=OPENAI_API_KEY=REPLACE_ME \
    --from-literal=INTERNAL_TOKEN=REPLACE_ME
```

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key passed through to LLM sub-agents |
| `INTERNAL_TOKEN` | Shared secret for BFF internal event endpoint (optional but recommended) |

---

## Health check

```
GET http://oreilly-prregression-super-agent:8080/health
```
