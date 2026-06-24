# CONFIGMAP.md — `oreilly-reqdsgn-super-agent`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/reqdsgn/super-agent/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-reqdsgn-super-agent-config \
    PHTNAI_PRODUCT=reqdsgn \
    BFF_URL=http://oreilly-backend:8080 \
    AGENT_URL_AUTOMATION_GENERATOR_AGENT=http://oreilly-reqdsgn-automation-generator:8080 \
    AGENT_URL_CODE_SCANNER_AGENT=http://oreilly-reqdsgn-code-scanner:8080 \
    AGENT_URL_DESIGN_GENERATOR_AGENT=http://oreilly-reqdsgn-design-generator:8080 \
    AGENT_URL_GAP_ANALYZER_AGENT=http://oreilly-reqdsgn-gap-analyzer:8080 \
    AGENT_URL_REQUIREMENTS_GENERATOR_AGENT=http://oreilly-reqdsgn-requirements-generator:8080 \
    AGENT_URL_TESTCASE_GENERATOR_AGENT=http://oreilly-reqdsgn-testcase-generator:8080
```

| Variable | Default | Description |
|---|---|---|
| `PHTNAI_PRODUCT` | `reqdsgn` | Which product this super-agent orchestrates |
| `BFF_URL` | `http://oreilly-backend:8080` | Backend BFF URL for event streaming |
| `AGENT_URL_AUTOMATION_GENERATOR_AGENT` | `http://oreilly-reqdsgn-automation-generator:8080` | k8s Service URL for automation_generator_agent |
| `AGENT_URL_CODE_SCANNER_AGENT` | `http://oreilly-reqdsgn-code-scanner:8080` | k8s Service URL for code_scanner_agent |
| `AGENT_URL_DESIGN_GENERATOR_AGENT` | `http://oreilly-reqdsgn-design-generator:8080` | k8s Service URL for design_generator_agent |
| `AGENT_URL_GAP_ANALYZER_AGENT` | `http://oreilly-reqdsgn-gap-analyzer:8080` | k8s Service URL for gap_analyzer_agent |
| `AGENT_URL_REQUIREMENTS_GENERATOR_AGENT` | `http://oreilly-reqdsgn-requirements-generator:8080` | k8s Service URL for requirements_generator_agent |
| `AGENT_URL_TESTCASE_GENERATOR_AGENT` | `http://oreilly-reqdsgn-testcase-generator:8080` | k8s Service URL for testcase_generator_agent |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-reqdsgn-super-agent-secret \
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
GET http://oreilly-reqdsgn-super-agent:8080/health
```
