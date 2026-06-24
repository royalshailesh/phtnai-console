# CONFIGMAP.md — `oreilly-accessibility-super-agent`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/accessibility/super-agent/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-accessibility-super-agent-config \
    PHTNAI_PRODUCT=accessibility \
    BFF_URL=http://oreilly-backend:8080 \
    AGENT_URL_A11Y_REPORTER_AGENT=http://oreilly-accessibility-a11y-reporter:8080 \
    AGENT_URL_SITE_AUDITOR_AGENT=http://oreilly-accessibility-site-auditor:8080 \
    AGENT_URL_SITE_CRAWLER_AGENT=http://oreilly-accessibility-site-crawler:8080
```

| Variable | Default | Description |
|---|---|---|
| `PHTNAI_PRODUCT` | `accessibility` | Which product this super-agent orchestrates |
| `BFF_URL` | `http://oreilly-backend:8080` | Backend BFF URL for event streaming |
| `AGENT_URL_A11Y_REPORTER_AGENT` | `http://oreilly-accessibility-a11y-reporter:8080` | k8s Service URL for a11y_reporter_agent |
| `AGENT_URL_SITE_AUDITOR_AGENT` | `http://oreilly-accessibility-site-auditor:8080` | k8s Service URL for site_auditor_agent |
| `AGENT_URL_SITE_CRAWLER_AGENT` | `http://oreilly-accessibility-site-crawler:8080` | k8s Service URL for site_crawler_agent |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-accessibility-super-agent-secret \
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
GET http://oreilly-accessibility-super-agent:8080/health
```
