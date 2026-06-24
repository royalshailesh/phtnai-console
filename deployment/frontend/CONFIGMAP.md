# CONFIGMAP.md — `oreilly-frontend`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `artifacts/web/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

The frontend is a static SPA served by nginx. All runtime config is baked in
at build time. The nginx reverse-proxy config routes `/api/*` to the backend
via the `backend` hostname (set in `nginx.conf`).

No ConfigMap entries are required for the frontend pod itself.

---

## Section 2 — Secret

No secrets required for the frontend pod.

---

## Health check

```
GET http://oreilly-frontend:8080/
```

## Notes

- nginx proxies `/api/` → `http://oreilly-backend:8080`
- All other paths serve the React SPA (`/index.html` fallback)
