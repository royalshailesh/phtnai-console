import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams, useSearch } from "wouter";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Product, type RunEvent } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Eye,
  FileText,
  GitBranch,
  Check,
  Play,
  History,
  Plus,
  Loader2,
  CheckCircle2,
  XCircle,
  Globe,
  Github,
  Sparkles,
  Tag,
  Lightbulb,
  ChevronUp,
  Pencil,
  Download,
  type LucideIcon,
} from "lucide-react";
import { OrchestrationDiagram, type OrchestratedAgent, type AgentStatus } from "@/components/OrchestrationDiagram";
import { StepDetails } from "@/components/StepDetails";
import { ResultsViewer } from "@/components/ResultsViewer";
import { orderAgents } from "@/lib/agent-meta";

interface ProductMeta {
  title: string;
  kicker: string;
  tagline: string;
  Icon: LucideIcon;
  agentCount: number;
}
const PRODUCT_META: Record<string, ProductMeta> = {
  accessibility: {
    title: "Accessibility",
    kicker: "Accessibility",
    tagline: "Audit a live URL against WCAG 2.2 AA via ARIA snapshot + analyzer + reporter.",
    Icon: Eye,
    agentCount: 3,
  },
  reqdsgn: {
    title: "Requirements → Design → Tests",
    kicker: "Req → Design → Test",
    tagline: "Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests, and a JMeter plan.",
    Icon: FileText,
    agentCount: 4,
  },
  prregression: {
    title: "PR Regression Impact",
    kicker: "PR Regression",
    tagline: "Build code + feature graphs to score regression risk for each pull request.",
    Icon: GitBranch,
    agentCount: 5,
  },
};

const SAMPLE_BRIEFS: { label: string; name: string; brief: string }[] = [
  {
    label: "Reward Redemption",
    name: "redeem-reward",
    brief:
      "Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds.",
  },
  {
    label: "Two-Factor Enrollment",
    name: "enroll-2fa",
    brief:
      "Allow a signed-in user to enroll a TOTP authenticator. Generate a secret, render a provisioning URI, accept a 6-digit verification code, and only persist the secret if the code validates. Provide 10 single-use backup codes. All endpoints must be rate-limited and audit-logged.",
  },
  {
    label: "Statement PDF Export",
    name: "export-statement",
    brief:
      "Generate a monthly account statement PDF on demand. Background job assembles transactions, balances, and tax summary; uploads to S3 with a 7-day signed URL; emails the link to the verified address. Idempotent per (account, month). Support retries and structured failure reporting.",
  },
];

export default function WorkflowPage() {
  const params = useParams<{ product?: string; runId?: string }>();
  const search = useSearch();
  const [, setLoc] = useLocation();
  const qc = useQueryClient();

  const queryProduct = useMemo(() => new URLSearchParams(search).get("product"), [search]);
  const [selectedProduct, setSelectedProduct] = useState<string | null>(params.product || queryProduct);
  const [activeRunId, setActiveRunId] = useState<string | null>(params.runId ?? null);
  const [configCollapsed, setConfigCollapsed] = useState<boolean>(!!params.runId);

  const [featureName, setFeatureName] = useState(SAMPLE_BRIEFS[0].name);
  const [featureBrief, setFeatureBrief] = useState(SAMPLE_BRIEFS[0].brief);
  const [repoUrl, setRepoUrl] = useState("");
  const [reqdsgnMode, setReqdsgnMode] = useState<"feature" | "codebase">("feature");
  const [codebaseRepoUrl, setCodebaseRepoUrl] = useState("");
  const [repoBranch, setRepoBranch] = useState("");
  const [a11yUrl, setA11yUrl] = useState("https://example.com");
  const [a11yMaxPages, setA11yMaxPages] = useState(10);
  const [a11yMaxDepth, setA11yMaxDepth] = useState(2);
  const [prRepoUrl, setPrRepoUrl] = useState("");
  const [prNumber, setPrNumber] = useState("");
  const prUrl = useMemo(() => {
    const r = prRepoUrl.trim().replace(/\/+$/, "");
    const n = prNumber.trim();
    if (!r || !n) return "";
    return `${r}/pull/${n}`;
  }, [prRepoUrl, prNumber]);

  const [error, setError] = useState<string | null>(null);
  const [reviewReady, setReviewReady] = useState(false);

  useEffect(() => {
    const next = params.product || queryProduct;
    setSelectedProduct(next ?? null);
    setActiveRunId(params.runId ?? null);
    if (params.runId) setConfigCollapsed(true);
    else setConfigCollapsed(false);
  }, [params.product, params.runId, queryProduct]);

  const productsQ = useQuery({ queryKey: ["products"], queryFn: api.listProducts });
  const productQ = useQuery({
    queryKey: ["product", selectedProduct],
    queryFn: () => api.getProduct(selectedProduct!),
    enabled: !!selectedProduct,
  });

  const buildInput = (): Record<string, unknown> => {
    if (selectedProduct === "reqdsgn") {
      if (reqdsgnMode === "codebase") {
        const url = codebaseRepoUrl.trim().replace(/\/+$/, "");
        const derivedName = url.split("/").pop() || "codebase";
        const out: Record<string, unknown> = {
          mode: "codebase",
          repo_url: url,
          feature_name: featureName.trim() || derivedName,
        };
        if (repoBranch.trim()) out.branch = repoBranch.trim();
        if (featureBrief.trim()) out.feature_brief = featureBrief.trim();
        return out;
      }
      const out: Record<string, unknown> = { mode: "feature", feature_name: featureName, feature_brief: featureBrief };
      if (repoUrl.trim()) out.repo_url = repoUrl.trim();
      return out;
    }
    if (selectedProduct === "accessibility") {
      const out: Record<string, unknown> = { url: a11yUrl, max_pages: a11yMaxPages, max_depth: a11yMaxDepth };
      if (repoUrl.trim()) out.repo_url = repoUrl.trim();
      return out;
    }
    if (selectedProduct === "prregression") {
      const n = parseInt(prNumber.trim(), 10);
      return { repo_url: prRepoUrl.trim().replace(/\/+$/, ""), pr_number: isNaN(n) ? prNumber.trim() : n, pr_url: prUrl };
    }
    return {};
  };

  const inputValid = (): string | null => {
    if (!selectedProduct) return "Select a product first.";
    if (selectedProduct === "reqdsgn") {
      if (reqdsgnMode === "codebase") {
        const url = codebaseRepoUrl.trim().replace(/\/+$/, "");
        if (!url) return "Repo URL is required.";
        if (!/^https?:\/\/github\.com\/[^/]+\/[^/]+$/i.test(url))
          return "Repo URL must be a public GitHub repo like https://github.com/owner/repo";
        return null;
      }
      if (!featureName.trim()) return "Feature name is required.";
      if (featureBrief.trim().length < 20) return "Feature brief should be at least 20 characters.";
      if (repoUrl && !/^https?:\/\//.test(repoUrl.trim())) return "Repo URL must start with http(s)://";
    }
    if (selectedProduct === "accessibility") {
      if (!/^https?:\/\//.test(a11yUrl.trim())) return "Target URL must start with http(s)://";
      if (repoUrl && !/^https?:\/\//.test(repoUrl.trim())) return "Repo URL must start with http(s)://";
    }
    if (selectedProduct === "prregression") {
      if (!/^https?:\/\//.test(prRepoUrl.trim())) return "Repo URL must start with http(s)://";
      if (!/^\d+$/.test(prNumber.trim())) return "PR number must be an integer.";
    }
    return null;
  };

  const startMut = useMutation({
    mutationFn: async () => {
      const v = inputValid();
      if (v) throw new Error(v);
      return api.startRun(selectedProduct!, buildInput());
    },
    onSuccess: (r) => {
      setError(null);
      setActiveRunId(r.id);
      setConfigCollapsed(true);
      qc.invalidateQueries({ queryKey: ["runs"] });
      setLoc(`/run/${selectedProduct}/${r.id}`);
    },
    onError: (e) => setError((e as Error).message),
  });

  const runQ = useQuery({
    queryKey: ["run", activeRunId],
    queryFn: () => api.getRun(activeRunId!),
    enabled: !!activeRunId,
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s === "running" || s === "queued" ? 1500 : false;
    },
  });
  const runStatus = runQ.data?.status;
  const isTerminal = runStatus === "succeeded" || runStatus === "failed" || runStatus === "cancelled";

  // Track when the run first went terminal so we can bound the post-terminal
  // grace window (prevents infinite 500ms polling if the backend never emits
  // a canonical run-level `succeeded|failed|cancelled` event — e.g.
  // `dispatch_failed` paths in the BFF).
  const terminalSinceRef = useRef<number | null>(null);
  useEffect(() => {
    if (!activeRunId) {
      terminalSinceRef.current = null;
      return;
    }
    if (isTerminal && terminalSinceRef.current === null) {
      terminalSinceRef.current = Date.now();
    } else if (!isTerminal) {
      terminalSinceRef.current = null;
    }
  }, [activeRunId, isTerminal]);

  const eventsQ = useQuery({
    queryKey: ["events", activeRunId],
    queryFn: () => api.getEvents(activeRunId!),
    enabled: !!activeRunId,
    // Keep polling for a short grace window even after the run reports terminal,
    // so the final node_succeeded/node_failed events that landed between polls
    // are guaranteed to be picked up. Bounded by a 3s hard cap so terminal runs
    // that never emit a canonical terminal event (e.g. dispatch_failed) don't
    // poll forever.
    refetchInterval: (q) => {
      const lastEvent = q.state.data?.[q.state.data.length - 1]?.event_type;
      const seenFinal =
        lastEvent === "succeeded" || lastEvent === "failed" || lastEvent === "cancelled";
      if (seenFinal) return false;
      if (isTerminal) {
        const since = terminalSinceRef.current;
        if (since !== null && Date.now() - since > 3000) return false;
        return 500;
      }
      return 1000;
    },
  });

  // Belt-and-braces: when the run flips to terminal, immediately force one
  // final fetch of the events list so the UI converges without waiting for
  // the next poll tick.
  useEffect(() => {
    if (!activeRunId || !isTerminal) return;
    qc.invalidateQueries({ queryKey: ["events", activeRunId] });
    qc.invalidateQueries({ queryKey: ["runs"] });
  }, [activeRunId, isTerminal, qc]);

  const events = eventsQ.data ?? [];
  const product: Product | undefined = productQ.data;
  const isRunning = runStatus === "running" || runStatus === "queued";

  const orchestrated: OrchestratedAgent[] = useMemo(() => {
    if (!product) return [];
    const ordered = orderAgents(product.product, product.sub_agents);
    const statusByKey: Record<string, AgentStatus> = {};
    for (const e of events) {
      if (!e.node) continue;
      if (e.event_type === "node_started") statusByKey[e.node] = "running";
      else if (e.event_type === "node_succeeded") statusByKey[e.node] = "succeeded";
      else if (e.event_type === "node_failed") statusByKey[e.node] = "failed";
      else if (e.event_type === "node_skipped") statusByKey[e.node] = "skipped";
    }
    return ordered.map((sa) => ({
      id: sa.id,
      node_key: sa.node_key,
      displayName: sa.name,
      status: statusByKey[sa.node_key] ?? "pending",
    }));
  }, [product, events]);

  const pendingAgents: OrchestratedAgent[] = useMemo(() => {
    if (!product) return [];
    return orderAgents(product.product, product.sub_agents).map((sa) => ({
      id: sa.id,
      node_key: sa.node_key,
      displayName: sa.name,
      status: "pending" as AgentStatus,
    }));
  }, [product]);

  const superStatus: AgentStatus = useMemo(() => {
    const s = runQ.data?.status;
    if (s === "succeeded") return "succeeded";
    if (s === "failed") return "failed";
    if (s === "running" || s === "queued") return "running";
    return "pending";
  }, [runQ.data?.status]);

  const newRun = () => {
    setActiveRunId(null);
    setConfigCollapsed(false);
    setError(null);
    if (selectedProduct) setLoc(`/run/${selectedProduct}`);
    else setLoc("/");
  };

  const downloads = useMemo(() => collectDownloads(events), [events]);

  const meta = selectedProduct ? PRODUCT_META[selectedProduct] : undefined;

  return (
    <div className="space-y-8 text-[#FFFFFF]">
      {/* Header bar */}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="text-[10.5px] uppercase tracking-[0.18em] text-[#FFFFFF] font-semibold">
            {meta ? meta.kicker : "Agent Workflow Pipeline"}
          </div>
          <h1 className="text-xl font-semibold tracking-tight mt-1 text-[#FFFFFF]">
            {meta ? meta.title : "PHTN.AI Agentic Workflow"}
          </h1>
          <p className="text-[15px] text-[#FFFFFF] mt-1.5 max-w-2xl leading-relaxed">
            {meta
              ? meta.tagline
              : "Select a product to configure and launch an orchestrated agent run."}
          </p>
          {product && (
            <div className="mt-3 flex items-center gap-2 flex-wrap">
              <span className="border border-[#333333] text-[#FFFFFF] text-[12px] uppercase tracking-[0.22em] px-2 py-1 font-semibold">
                {product.sub_agents.length} Agents
              </span>
              <span className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] font-mono">
                Schema v{product.schema_version}
              </span>
            </div>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {runStatus && <StatusPill status={runStatus} />}
        </div>
      </div>

      {!configCollapsed ? (
        <>
          {selectedProduct && (
            <SectionCard label="Configure Input">
              {selectedProduct === "reqdsgn" && (
                <div className="space-y-5">
                  <div className="inline-flex rounded-sm border border-[#222222] bg-[#141414] p-1">
                    {([
                      { key: "feature", label: "From a feature brief" },
                      { key: "codebase", label: "Test an existing codebase" },
                    ] as const).map((m) => (
                      <button
                        key={m.key}
                        type="button"
                        onClick={() => setReqdsgnMode(m.key)}
                        className={
                          "px-3 h-9 rounded-sm text-xs font-medium transition-colors " +
                          (reqdsgnMode === m.key
                            ? "bg-[#E0B47C] text-[#0A0A0A]"
                            : "text-[#999999] hover:text-[#FFFFFF]")
                        }
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>

                  {reqdsgnMode === "feature" ? (
                    <>
                      <SamplePresetRow
                        onPick={(s) => {
                          setFeatureName(s.name);
                          setFeatureBrief(s.brief);
                        }}
                      />
                      <div className="grid md:grid-cols-2 gap-4">
                        <FieldShell
                          id="featureName"
                          label="Feature name"
                          icon={Tag}
                          hint="Used as the filename root (e.g. requirements-redeem-reward.md)."
                        >
                          <Input
                            id="featureName"
                            value={featureName}
                            onChange={(e) => setFeatureName(e.target.value)}
                            placeholder="redeem-reward"
                            className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                          />
                        </FieldShell>
                        <FieldShell
                          id="repoUrl"
                          label="Repo URL"
                          optional
                          icon={Github}
                          hint="If a prior design.md / openapi.json exists in the repo, it's loaded as prior-art."
                        >
                          <Input
                            id="repoUrl"
                            placeholder="https://github.com/org/repo"
                            value={repoUrl}
                            onChange={(e) => setRepoUrl(e.target.value)}
                            className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                          />
                        </FieldShell>
                      </div>
                      <FieldShell
                        id="featureBrief"
                        label="Feature brief"
                        icon={Sparkles}
                        hint="What does the user do? What are the failure modes & non-functional reqs?"
                        counter={`${featureBrief.length} chars`}
                      >
                        <Textarea
                          id="featureBrief"
                          rows={6}
                          value={featureBrief}
                          onChange={(e) => setFeatureBrief(e.target.value)}
                          placeholder="Describe the feature…"
                          className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm px-3 py-2 resize-y focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                        />
                      </FieldShell>
                    </>
                  ) : (
                    <>
                      <p className="text-xs text-[#999999] leading-relaxed">
                        Point at a public GitHub UI repo. The pipeline deep-scans the source,
                        derives Given/When/Then test cases per file, and emits a runnable
                        Playwright suite (<code className="text-[#E0B47C]">*.spec.ts</code> +{" "}
                        <code className="text-[#E0B47C]">playwright.config.ts</code>).
                      </p>
                      <div className="grid md:grid-cols-2 gap-4">
                        <FieldShell
                          id="codebaseRepoUrl"
                          label="GitHub repo URL"
                          icon={Github}
                          hint="Public repository only, e.g. https://github.com/owner/repo"
                        >
                          <Input
                            id="codebaseRepoUrl"
                            placeholder="https://github.com/owner/repo"
                            value={codebaseRepoUrl}
                            onChange={(e) => setCodebaseRepoUrl(e.target.value)}
                            className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                          />
                        </FieldShell>
                        <FieldShell
                          id="repoBranch"
                          label="Branch"
                          optional
                          icon={Tag}
                          hint="Defaults to the repo's default branch."
                        >
                          <Input
                            id="repoBranch"
                            placeholder="main"
                            value={repoBranch}
                            onChange={(e) => setRepoBranch(e.target.value)}
                            className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                          />
                        </FieldShell>
                      </div>
                      <FieldShell
                        id="featureName"
                        label="Project name"
                        optional
                        icon={Tag}
                        hint="Filename root for the bundle. Derived from the repo if left blank."
                      >
                        <Input
                          id="featureName"
                          value={featureName}
                          onChange={(e) => setFeatureName(e.target.value)}
                          placeholder="(derived from repo)"
                          className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                        />
                      </FieldShell>
                      <FieldShell
                        id="featureBrief"
                        label="Focus / notes"
                        optional
                        icon={Sparkles}
                        hint="Optional: steer the test cases toward specific flows or areas."
                      >
                        <Textarea
                          id="featureBrief"
                          rows={3}
                          value={featureBrief}
                          onChange={(e) => setFeatureBrief(e.target.value)}
                          placeholder="e.g. focus on the checkout and login flows…"
                          className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm px-3 py-2 resize-y focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                        />
                      </FieldShell>
                    </>
                  )}
                </div>
              )}
              {selectedProduct === "accessibility" && (
                <div className="space-y-4">
                  <FieldShell
                    id="a11yUrl"
                    label="Seed URL"
                    icon={Globe}
                    hint="The crawler discovers same-origin pages from this seed; each page is audited against WCAG 2.2 A/AA/AAA."
                  >
                    <Input
                      id="a11yUrl"
                      value={a11yUrl}
                      onChange={(e) => setA11yUrl(e.target.value)}
                      placeholder="https://example.com"
                      className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                    />
                  </FieldShell>
                  <div className="grid grid-cols-2 gap-4">
                    <FieldShell id="a11yMaxPages" label="Max pages" icon={FileText} hint="1–50">
                      <Input
                        id="a11yMaxPages" type="number" min={1} max={50}
                        value={a11yMaxPages}
                        onChange={(e) => setA11yMaxPages(Math.max(1, Math.min(50, Number(e.target.value) || 1)))}
                        className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                      />
                    </FieldShell>
                    <FieldShell id="a11yMaxDepth" label="Max depth" icon={GitBranch} hint="0 = seed only, 1–4 follow links">
                      <Input
                        id="a11yMaxDepth" type="number" min={0} max={4}
                        value={a11yMaxDepth}
                        onChange={(e) => setA11yMaxDepth(Math.max(0, Math.min(4, Number(e.target.value) || 0)))}
                        className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                      />
                    </FieldShell>
                  </div>
                  <FieldShell
                    id="repoUrl"
                    label="Repository URL (optional)"
                    icon={Github}
                    hint="Tie this audit to a GitHub repo so each finding's line number deep-links into your source code."
                  >
                    <Input
                      id="repoUrl"
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      placeholder="https://github.com/org/repo"
                      className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#ECBB68] focus-visible:border-[#ECBB68]"
                    />
                  </FieldShell>
                </div>
              )}
              {selectedProduct === "prregression" && (
                <div className="grid md:grid-cols-[1fr_180px] gap-3">
                  <FieldShell
                    id="prRepoUrl"
                    label="Repository URL"
                    icon={Github}
                    hint="Public GitHub repo (e.g. https://github.com/pallets/flask)."
                  >
                    <Input
                      id="prRepoUrl"
                      value={prRepoUrl}
                      onChange={(e) => setPrRepoUrl(e.target.value)}
                      placeholder="https://github.com/org/repo"
                      className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                    />
                  </FieldShell>
                  <FieldShell
                    id="prNumber"
                    label="PR number"
                    icon={GitBranch}
                    hint="Pull request #"
                  >
                    <Input
                      id="prNumber"
                      type="text"
                      inputMode="numeric"
                      value={prNumber}
                      onChange={(e) => setPrNumber(e.target.value.replace(/[^0-9]/g, ""))}
                      placeholder="123"
                      className="bg-[#1A1A1A] border border-[#222222] text-[#FFFFFF] placeholder:text-[#555555] rounded-sm h-11 px-3 font-mono text-xs focus-visible:ring-1 focus-visible:ring-[#E0B47C]/50 focus-visible:border-[#E0B47C]"
                    />
                  </FieldShell>
                </div>
              )}

              {error && (
                <div className="mt-4 text-sm text-red-300 bg-red-500/10 border border-red-500/30 rounded-sm px-3 py-2 flex items-start gap-2">
                  <XCircle className="h-4 w-4 mt-0.5 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="mt-6 flex items-center justify-between gap-3 pt-4 border-t border-[#222222]">
                <div className="text-xs text-[#FFFFFF]">
                  Will trigger{" "}
                  <span className="font-semibold text-[#FFFFFF]">
                    {product?.sub_agents.length ?? "?"} sub-agent{product?.sub_agents.length === 1 ? "" : "s"}
                  </span>{" "}
                  via the super-agent orchestrator.
                </div>
                <Button
                  size="lg"
                  onClick={() => {
                    const v = inputValid();
                    if (v) { setError(v); return; }
                    setError(null);
                    setReviewReady(true);
                  }}
                  className="gap-2 bg-[#141414] hover:bg-[#1A1A1A] text-[#FFFFFF] border border-[#E0B47C] rounded-sm uppercase tracking-wider text-sm font-semibold h-11 px-6"
                >
                  Continue to Review →
                </Button>
              </div>
            </SectionCard>
          )}

          {selectedProduct && product && reviewReady && (
            <SectionCard step="Step 3" label="Review & Run">
              <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.2fr] gap-5">
                <div className="space-y-3">
                  <div>
                    <div className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold mb-1">Product</div>
                    <div className="text-sm font-semibold text-[#FFFFFF]">
                      {PRODUCT_META[selectedProduct]?.title ?? product.name}
                    </div>
                    <div className="text-xs text-[#FFFFFF] mt-0.5">
                      {PRODUCT_META[selectedProduct]?.tagline ?? product.description}
                    </div>
                  </div>
                  <div>
                    <div className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold mb-1">Pipeline</div>
                    <div className="text-sm text-[#FFFFFF]">
                      <span className="font-mono font-semibold text-[#FFFFFF]">
                        {product.sub_agents.length}
                      </span>{" "}
                      sub-agent{product.sub_agents.length === 1 ? "" : "s"} will run in order
                    </div>
                    <ul className="mt-2 text-[13px] text-[#FFFFFF] font-mono space-y-0.5">
                      {orderAgents(product.product, product.sub_agents).slice(0, 8).map((a, i) => (
                        <li key={a.id}>
                          <span className="text-[#FFFFFF]">{String(i + 1).padStart(2, "0")}.</span> {a.name}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
                <div>
                  <div className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold mb-1">Input payload</div>
                  <pre className="text-[13px] bg-[#1A1A1A] border border-[#222222] rounded-sm p-3 max-h-72 overflow-auto text-[#FFFFFF] font-mono whitespace-pre-wrap break-all">
{JSON.stringify(buildInput(), null, 2)}
                  </pre>
                </div>
              </div>

              {error && (
                <div className="mt-4 text-sm text-red-300 bg-red-500/10 border border-red-500/30 rounded-sm px-3 py-2 flex items-start gap-2">
                  <XCircle className="h-4 w-4 mt-0.5 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="mt-6 flex items-center justify-between gap-3 pt-4 border-t border-[#222222]">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setReviewReady(false)}
                  className="gap-1.5 rounded-sm bg-[#141414] border-[#222222] text-[#FFFFFF] hover:bg-[#1A1A1A] hover:text-[#FFFFFF] h-10 px-4"
                >
                  ← Back to inputs
                </Button>
                <Button
                  size="lg"
                  onClick={() => startMut.mutate()}
                  disabled={startMut.isPending || isRunning}
                  className="gap-2 bg-[#E0B47C] hover:bg-[#EBC99A] text-[#000] rounded-sm uppercase tracking-wider text-sm font-semibold h-11 px-6"
                >
                  {startMut.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Play className="h-4 w-4 fill-current" />
                  )}
                  {activeRunId ? "Re-run Pipeline →" : "Run Pipeline →"}
                </Button>
              </div>
            </SectionCard>
          )}
        </>
      ) : (
        selectedProduct && product && (
          <div className="rounded-md bg-[#1A1A1A] border border-[#222222] p-3.5 flex items-center gap-3">
            <div className="h-9 w-9 grid place-items-center bg-[#141414] border border-[#222222] text-[#FFFFFF] shrink-0">
              {(() => { const I = PRODUCT_META[selectedProduct]?.Icon ?? FileText; return <I className="h-4 w-4" />; })()}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-sm font-semibold text-[#FFFFFF] flex items-center gap-2 flex-wrap">
                {PRODUCT_META[selectedProduct]?.title ?? product.name}
                {activeRunId && (
                  <code className="text-[12px] text-[#FFFFFF] font-mono bg-[#141414] border border-[#222222] px-1.5 py-0.5 rounded-sm">
                    {activeRunId}
                  </code>
                )}
              </div>
              <div className="text-xs text-[#FFFFFF] truncate font-mono">
                {selectedProduct === "reqdsgn" &&
                  (reqdsgnMode === "codebase"
                    ? `codebase · ${codebaseRepoUrl || "(no repo)"}${repoBranch ? ` · ${repoBranch}` : ""}`
                    : `${featureName} · ${featureBrief.length} chars${repoUrl ? ` · ${repoUrl}` : ""}`)}
                {selectedProduct === "accessibility" && `${a11yUrl} · ≤${a11yMaxPages} pages · depth ${a11yMaxDepth}`}
                {selectedProduct === "prregression" && (prUrl || `${prRepoUrl || "—"}${prNumber ? ` · PR #${prNumber}` : ""}`)}
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5 shrink-0 rounded-sm bg-[#141414] border-[#222222] text-[#FFFFFF] hover:bg-[#1A1A1A] hover:text-[#FFFFFF]"
              onClick={() => setConfigCollapsed(false)}
            >
              <Pencil className="h-3.5 w-3.5" /> Edit
            </Button>
          </div>
        )
      )}

      {selectedProduct && product && activeRunId && (
        <SectionCard step="Step 4" label="Super-Agent Orchestration">
          <OrchestrationDiagram
            agents={orchestrated.length ? orchestrated : pendingAgents}
            superStatus={superStatus}
            productLabel={PRODUCT_META[selectedProduct]?.title ?? selectedProduct}
          />
        </SectionCard>
      )}

      {activeRunId && selectedProduct && downloads.length > 0 && (
        <SectionCard
          step="Outputs"
          label={
            runStatus === "succeeded"
              ? `Generated artifacts (${downloads.length})`
              : `Generated so far (${downloads.length}) — pipeline ${runStatus}`
          }
        >
          <div className="mb-4 flex justify-end gap-2 flex-wrap">
            {selectedProduct === "accessibility" && (
              <>
                <Button
                  variant="outline"
                  size="sm"
                  className="gap-1.5 rounded-sm bg-[#141414] border-[#333333] text-[#FFFFFF] hover:bg-white/[0.06]"
                  onClick={() => {
                    const a = document.createElement("a");
                    a.href = `/api/runs/${activeRunId}/report.html?download=1`;
                    a.download = `${activeRunId}-accessibility.html`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                  }}
                >
                  <Download className="h-3.5 w-3.5" /> Export HTML
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="gap-1.5 rounded-sm bg-[#141414] border-[#333333] text-[#FFFFFF] hover:bg-white/[0.06]"
                  onClick={() => {
                    const a = document.createElement("a");
                    a.href = `/api/runs/${activeRunId}/report.pdf`;
                    a.download = `${activeRunId}-accessibility.pdf`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                  }}
                >
                  <Download className="h-3.5 w-3.5" /> Export PDF
                </Button>
              </>
            )}
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5 rounded-sm bg-[#141414] border-[#333333] text-[#FFFFFF] hover:bg-white/[0.06]"
              onClick={() => {
                window.location.href = `/api/runs/${activeRunId}/download.zip`;
              }}
            >
              <Download className="h-3.5 w-3.5" /> Download bundle (.zip)
            </Button>
          </div>
          <ResultsViewer
            product={selectedProduct}
            events={events}
            repoUrl={(runQ.data?.input?.repo_url as string | undefined) ?? undefined}
          />
        </SectionCard>
      )}

      {selectedProduct && product && activeRunId && (
        <SectionCard step="Step 5" label="Step Details — what each agent thought">
          <StepDetails agents={orchestrated.length ? orchestrated : pendingAgents} events={events} />
        </SectionCard>
      )}
    </div>
  );
}

function SectionCard({ step, label, children }: { step?: string; label: string; children: React.ReactNode }) {
  return (
    <section className="rounded-md bg-[#1A1A1A] border border-[#222222] p-6">
      <div className="mb-5 flex items-baseline gap-2">
        {step && (
          <>
            <span className="text-[13px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]">{step}</span>
            <span className="text-[13px] text-[#FFFFFF]">—</span>
          </>
        )}
        <span className="text-[13px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]">{label}</span>
      </div>
      {children}
    </section>
  );
}

function FieldShell({
  id,
  label,
  icon: Icon,
  hint,
  counter,
  optional,
  children,
}: {
  id: string;
  label: string;
  icon: LucideIcon;
  hint?: string;
  counter?: string;
  optional?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <Label
          htmlFor={id}
          className="flex items-center gap-1.5 text-[12px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]"
        >
          <Icon className="h-3 w-3 text-[#FFFFFF]" />
          {label}
          {optional && <span className="text-[#FFFFFF] font-normal normal-case tracking-normal">· optional</span>}
        </Label>
        {counter && <span className="text-[12px] text-[#FFFFFF] tabular-nums font-mono">{counter}</span>}
      </div>
      {children}
      {hint && <div className="text-[13px] text-[#FFFFFF] leading-relaxed">{hint}</div>}
    </div>
  );
}

function SamplePresetRow({ onPick }: { onPick: (s: typeof SAMPLE_BRIEFS[number]) => void }) {
  return (
    <div className="flex items-center gap-2 flex-wrap">
      <div className="flex items-center gap-1.5 text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">
        <Lightbulb className="h-3 w-3" /> Try a sample
      </div>
      {SAMPLE_BRIEFS.map((s) => (
        <button
          key={s.name}
          type="button"
          onClick={() => onPick(s)}
          className="text-xs px-2.5 py-1 rounded-full border border-[#333333] text-[#FFFFFF] hover:bg-white/[0.06] transition-colors"
        >
          {s.label}
        </button>
      ))}
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  const map: Record<string, { cls: string; Icon: typeof CheckCircle2; label: string }> = {
    queued:    { cls: "bg-[#1A1A1A] text-[#FFFFFF] border-[#222222]",                     Icon: Loader2,      label: "Queued" },
    running:   { cls: "bg-[rgba(224,180,124,0.12)] text-[#E0B47C] border-[rgba(224,180,124,0.3)]",               Icon: Loader2,      label: "Running" },
    succeeded: { cls: "bg-[#43B17F]/12 text-[#79D7A8] border-[#43B17F]/30",         Icon: CheckCircle2, label: "Complete" },
    failed:    { cls: "bg-red-500/10 text-red-300 border-red-500/30",                     Icon: XCircle,      label: "Failed" },
    cancelled: { cls: "bg-[#1A1A1A] text-[#FFFFFF] border-[#222222]",                     Icon: ChevronUp,    label: "Cancelled" },
  };
  const m = map[status] ?? map.queued;
  const Icon = m.Icon;
  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-[12px] font-semibold uppercase tracking-[0.22em] ${m.cls}`}>
      <Icon className={`h-3.5 w-3.5 ${status === "running" || status === "queued" ? "animate-spin" : ""}`} />
      {m.label}
    </span>
  );
}

interface Download { filename: string; content: string; mime: string }

function collectDownloads(events: RunEvent[]): Download[] {
  const out: Download[] = [];
  const seen = new Set<string>();
  const push = (filename: string, content: unknown, mime: string) => {
    if (typeof content !== "string" || !content) return;
    if (seen.has(filename)) return;
    seen.add(filename);
    out.push({ filename, content, mime });
  };
  for (const e of events) {
    const p = (e.payload || {}) as Record<string, unknown>;
    if (typeof p.requirements_md === "string") push("requirements.md", p.requirements_md, "text/markdown");
    if (typeof p.design_md === "string") push("design.md", p.design_md, "text/markdown");
    if (p.openapi_json && typeof p.openapi_json === "object")
      push("openapi.json", JSON.stringify(p.openapi_json, null, 2), "application/json");
    if (typeof p.testcases_md === "string") push("test-cases.md", p.testcases_md, "text/markdown");
    if (typeof p.jmx === "string") push("plan.jmx", p.jmx, "application/xml");
    if (p.test_data && typeof p.test_data === "object") {
      for (const [name, body] of Object.entries(p.test_data as Record<string, unknown>)) {
        if (typeof body === "string") push(name, body, "text/csv");
      }
    }
    if (typeof p.mock_api === "string") push("mock-api.xml", p.mock_api, "application/xml");
    if (typeof p.report_md === "string") push("report.md", p.report_md, "text/markdown");
    if (typeof p.code_scan_md === "string") push("code_scan.md", p.code_scan_md, "text/markdown");
    if (typeof p.gap_analysis_md === "string") push("gap_analysis.md", p.gap_analysis_md, "text/markdown");
    // reqdsgn codebase mode
    if (Array.isArray(p.per_file_testcases)) {
      for (const item of p.per_file_testcases as Array<Record<string, unknown>>) {
        if (item && typeof item.filename === "string" && typeof item.content === "string")
          push(`test-cases/${item.filename}`, item.content, "text/markdown");
      }
    }
    if (Array.isArray(p.playwright_specs)) {
      for (const item of p.playwright_specs as Array<Record<string, unknown>>) {
        if (item && typeof item.filename === "string" && typeof item.content === "string")
          push((item.filename as string).replace(/^\/+/, ""), item.content, "text/plain");
      }
    }
    if (typeof p.playwright_config === "string") push("playwright.config.ts", p.playwright_config, "text/plain");
  }
  return out;
}
