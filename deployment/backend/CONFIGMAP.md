# CONFIGMAP.md — `oreilly-backend`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `artifacts/api-server/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-backend-config \
    SUPER_AGENT_URL_ACCESSIBILITY=http://oreilly-accessibility-super-agent:8080 \
    SUPER_AGENT_URL_REQDSGN=http://oreilly-reqdsgn-super-agent:8080 \
    SUPER_AGENT_URL_PRREGRESSION=http://oreilly-prregression-super-agent:8080 \
    COOKIE_SECURE=1 \
    INTERNAL_ALLOW_UNAUTH=0
```

| Variable | Default | Description |
|---|---|---|
| `SUPER_AGENT_URL_ACCESSIBILITY` | `http://oreilly-accessibility-super-agent:8080` | k8s Service URL for accessibility orchestrator |
| `SUPER_AGENT_URL_REQDSGN` | `http://oreilly-reqdsgn-super-agent:8080` | k8s Service URL for req→design orchestrator |
| `SUPER_AGENT_URL_PRREGRESSION` | `http://oreilly-prregression-super-agent:8080` | k8s Service URL for PR regression orchestrator |
| `COOKIE_SECURE` | `1` | Set to 1 in production to require HTTPS cookies |
| `INTERNAL_ALLOW_UNAUTH` | `0` | Set to 1 only in dev to skip INTERNAL_TOKEN checks |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-backend-secret \
    --from-literal=DATABASE_URL=REPLACE_ME \
    --from-literal=SESSION_SECRET=REPLACE_ME \
    --from-literal=OPENAI_API_KEY=REPLACE_ME \
    --from-literal=INTERNAL_TOKEN=REPLACE_ME
```

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (e.g. `postgres://user:pass@host:5432/db`) |
| `SESSION_SECRET` | Secret for signing session cookies (min 32 random chars) |
| `OPENAI_API_KEY` | OpenAI API key (used for token validation helpers) |
| `INTERNAL_TOKEN` | Shared secret checked on `/api/internal/*` routes |

---

## Health check

```
GET http://oreilly-backend:8080/api/healthz
```
