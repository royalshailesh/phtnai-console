const BASE = `${import.meta.env.BASE_URL.replace(/\/$/, "")}/api`;

async function req<T = unknown>(path: string, opts: RequestInit = {}): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    credentials: "include",
    headers: { "content-type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!r.ok) {
    let detail: string | undefined;
    try {
      detail = (await r.json()).detail;
    } catch {}
    throw new Error(detail || `${r.status} ${r.statusText}`);
  }
  if (r.status === 204) return undefined as T;
  return r.json();
}

export type User = { id: number; email: string; role: "admin" | "operator" | "viewer" };
export type SubAgent = { id: string; node_key: string; name: string; description: string; endpoint: string };
export type Product = {
  product: "accessibility" | "reqdsgn" | "prregression";
  name: string;
  description: string;
  schema_version: string;
  sub_agents: SubAgent[];
};
export type Run = {
  id: string;
  product: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  started_at: string;
  finished_at?: string | null;
  input?: Record<string, unknown>;
  result?: Record<string, unknown> | null;
};
export type RunEvent = {
  id: number;
  ts: string;
  node: string;
  event_type: string;
  payload: Record<string, unknown>;
};

export const api = {
  me: () => req<User>("/auth/me"),
  login: (email: string, password: string) =>
    req<User>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  register: (email: string, password: string) =>
    req<User>("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: () => req<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  listProducts: () => req<Product[]>("/products"),
  getProduct: (p: string) => req<Product>(`/products/${p}`),
  listRuns: (product?: string) =>
    req<Run[]>(`/runs${product ? `?product=${product}` : ""}`),
  getRun: (id: string) => req<Run>(`/runs/${id}`),
  getEvents: (id: string) => req<RunEvent[]>(`/runs/${id}/events`),
  startRun: (product: string, input: Record<string, unknown>) =>
    req<{ id: string; product: string; status: string }>("/runs", {
      method: "POST",
      body: JSON.stringify({ product, input }),
    }),
};
