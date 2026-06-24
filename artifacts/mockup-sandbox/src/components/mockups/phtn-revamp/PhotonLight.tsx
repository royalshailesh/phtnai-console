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
  Circle,
  Globe,
  Github,
  Sparkles,
  Tag,
  Workflow,
  ChevronUp,
  Download,
  ArrowRight,
  LogOut,
  LayoutGrid,
  ListOrdered,
  FileCode2,
  GitPullRequest,
  AlertTriangle,
  Search,
  type LucideIcon,
} from "lucide-react";

const GOLD = "#ECBB68";
const GOLD_HOVER = "#E5AC4F";

// =====================================================================
// SHELL — sidebar + content frame (light)
// =====================================================================

function Shell({ children, page }: { children: React.ReactNode; page: string }) {
  return (
    <div className="min-h-screen bg-white text-slate-900 font-sans flex">
      <aside className="w-64 bg-white border-r border-slate-200 flex flex-col">
        <div className="flex items-center gap-3 px-6 h-16 border-b border-slate-200 flex-shrink-0">
          <div
            className="h-7 w-7 grid place-items-center rounded-sm font-bold text-black text-sm"
            style={{ backgroundColor: GOLD }}
          >
            P
          </div>
          <span className="text-sm font-semibold tracking-tight text-slate-900">Photon</span>
          <span className="text-[10px] uppercase tracking-[0.22em] text-slate-500 border-l border-slate-200 pl-3">
            Console
          </span>
        </div>

        <nav className="flex-1 py-6">
          <NavGroup kicker="Workspace">
            <NavItem icon={LayoutGrid} label="Workflow" active={page === "workflow"} />
            <NavItem icon={ListOrdered} label="Runs" active={page === "runs"} />
          </NavGroup>
          <NavGroup kicker="Products">
            <NavItem icon={Eye} label="Accessibility" active={page === "a11y"} />
            <NavItem icon={FileCode2} label="Req → Design → Test" active={page === "workflow"} subtle />
            <NavItem icon={GitPullRequest} label="PR Regression" />
          </NavGroup>
        </nav>

        <div className="border-t border-slate-200 p-4 flex items-center gap-3">
          <div
            className="h-8 w-8 grid place-items-center text-xs font-semibold border flex-shrink-0"
            style={{ background: `${GOLD}26`, borderColor: `${GOLD}66`, color: GOLD_HOVER }}
          >
            A
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs text-slate-900 font-mono truncate">admin@phtn.ai</div>
            <div className="text-[10px] text-slate-400 uppercase tracking-[0.18em]">Operator</div>
          </div>
          <button className="p-1.5 text-slate-400 hover:text-slate-900 hover:bg-slate-50">
            <LogOut className="h-4 w-4" />
          </button>
        </div>

        <div
          className="h-[2px]"
          style={{
            background: `linear-gradient(to right, ${GOLD}66, ${GOLD}1a, transparent)`,
          }}
        />
      </aside>

      <main className="flex-1 bg-slate-50/40 min-h-screen">
        <div className="px-8 py-10">{children}</div>
      </main>
    </div>
  );
}

function NavGroup({ kicker, children }: { kicker: string; children: React.ReactNode }) {
  return (
    <div className="mb-5">
      <div
        className="px-6 mb-2 text-[10px] uppercase tracking-[0.22em] font-semibold"
        style={{ color: GOLD_HOVER }}
      >
        {kicker}
      </div>
      <div className="flex flex-col">{children}</div>
    </div>
  );
}

function NavItem({
  icon: Icon,
  label,
  active,
  subtle,
}: {
  icon: LucideIcon;
  label: string;
  active?: boolean;
  subtle?: boolean;
}) {
  return (
    <a
      className={
        "flex items-center gap-3 pl-6 pr-4 h-10 text-sm cursor-pointer border-l-2 transition-colors " +
        (active
          ? "bg-slate-50 text-slate-900"
          : "border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-50")
      }
      style={active ? { borderColor: GOLD } : undefined}
    >
      <Icon className="h-4 w-4" style={active ? { color: GOLD_HOVER } : undefined} />
      <span className="truncate">{label}</span>
      {subtle && !active && <span className="ml-auto text-[10px] text-slate-400">picked</span>}
    </a>
  );
}

// =====================================================================
// Helpers
// =====================================================================

function Kicker({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="text-[11px] uppercase tracking-[0.22em] font-semibold"
      style={{ color: GOLD_HOVER }}
    >
      {children}
    </div>
  );
}

function StatusPill({ status }: { status: "running" | "succeeded" | "failed" | "queued" }) {
  const map = {
    running: {
      cls: "border-amber-200 bg-amber-50",
      txt: "text-amber-700",
      label: "RUNNING",
      Icon: Loader2,
      spin: true,
    },
    succeeded: {
      cls: "border-emerald-200 bg-emerald-50",
      txt: "text-emerald-700",
      label: "SUCCEEDED",
      Icon: CheckCircle2,
    },
    failed: {
      cls: "border-red-200 bg-red-50",
      txt: "text-red-700",
      label: "FAILED",
      Icon: XCircle,
    },
    queued: {
      cls: "border-slate-200 bg-slate-50",
      txt: "text-slate-600",
      label: "QUEUED",
      Icon: Circle,
    },
  } as const;
  const m = map[status];
  const I = m.Icon;
  return (
    <span
      className={
        "inline-flex items-center gap-1.5 px-2 py-1 rounded-full border text-[10px] font-semibold uppercase tracking-[0.18em] " +
        m.cls +
        " " +
        m.txt
      }
    >
      <I className={"h-3 w-3 " + ((m as any).spin ? "animate-spin" : "")} />
      {m.label}
    </span>
  );
}

function SectionCard({
  step,
  label,
  children,
}: {
  step?: string;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-md border border-slate-200 bg-white shadow-sm">
      <div className="px-5 py-3 border-b border-slate-200 flex items-center gap-3">
        {step && (
          <span
            className="text-[10px] uppercase tracking-[0.22em] font-mono font-semibold px-2 py-1 border"
            style={{ borderColor: `${GOLD}66`, color: GOLD_HOVER, backgroundColor: `${GOLD}14` }}
          >
            {step}
          </span>
        )}
        <span className="text-[10px] uppercase tracking-[0.22em] text-slate-500 font-semibold">
          {label}
        </span>
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

// =====================================================================
// 01 — WORKFLOW PAGE (header + products + reqdsgn launcher)
// =====================================================================

function WorkflowPage() {
  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Kicker>Req → Design → Test</Kicker>
          <h1 className="text-4xl font-bold tracking-tight mt-2 text-slate-900">
            Requirements → Design → Tests
          </h1>
          <p className="text-sm text-slate-600 mt-2 max-w-2xl leading-relaxed">
            Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests,
            and a JMeter plan.
          </p>
          <div className="mt-3 flex items-center gap-2 flex-wrap">
            <span
              className="border text-[10px] uppercase tracking-[0.22em] px-2 py-1 font-semibold"
              style={{ borderColor: `${GOLD}66`, color: GOLD_HOVER }}
            >
              6 Agents
            </span>
            <span className="text-[10px] uppercase tracking-[0.22em] text-slate-500 font-mono">
              Schema v20
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button className="inline-flex items-center gap-1.5 h-9 px-3 rounded-sm border border-slate-200 bg-white text-slate-700 text-xs hover:bg-slate-50 shadow-sm">
            <History className="h-4 w-4" /> Run History
          </button>
          <button
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded-sm uppercase tracking-wider text-xs font-semibold text-black shadow-sm"
            style={{ backgroundColor: GOLD }}
          >
            <Plus className="h-4 w-4" /> New Run
          </button>
        </div>
      </div>

      {/* Step 1 — Products */}
      <SectionCard step="Step 1" label="Select Product">
        <div className="grid grid-cols-3 gap-3">
          <ProductCard
            Icon={Eye}
            title="Accessibility"
            tagline="Audit a live URL against WCAG 2.2 AA via ARIA snapshot + analyzer + reporter."
            meta="3 sub-agents · v20"
          />
          <ProductCard
            Icon={FileText}
            title="Requirements → Design → Tests"
            tagline="Turn a feature brief into requirements, design + OpenAPI, Gherkin tests, JMeter plan."
            meta="6 sub-agents · v20"
            selected
          />
          <ProductCard
            Icon={GitBranch}
            title="PR Regression Impact"
            tagline="Build code + feature graphs to score regression risk for each pull request."
            meta="5 sub-agents · v20"
          />
        </div>
      </SectionCard>

      {/* Step 2 — Configure */}
      <SectionCard step="Step 2" label="Configure Input">
        {/* Preset row */}
        <div className="flex items-center gap-2 mb-5 flex-wrap">
          <span className="text-[10px] uppercase tracking-[0.22em] text-slate-500 font-semibold mr-1">
            Presets
          </span>
          {[
            { label: "Reward Redemption", active: true },
            { label: "Two-Factor Enrollment" },
            { label: "Statement PDF Export" },
          ].map((p) => (
            <button
              key={p.label}
              className={
                "px-2.5 py-1 rounded-full border text-[11px] font-medium " +
                (p.active
                  ? "text-black"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50")
              }
              style={
                p.active
                  ? { borderColor: GOLD, backgroundColor: `${GOLD}26` }
                  : undefined
              }
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Field label="Feature name" hint="Used as the filename root (e.g. requirements-redeem-reward.md)." Icon={Tag}>
            <input
              defaultValue="redeem-reward"
              className="block w-full bg-white border border-slate-200 rounded-sm h-11 px-3 text-sm text-slate-900 focus:outline-none focus:border-amber-300 focus:ring-2 focus:ring-amber-100"
            />
          </Field>
          <Field label="Repo URL" optional hint="If a prior design.md / openapi.json exists, it's loaded as prior-art." Icon={Github}>
            <input
              placeholder="https://github.com/org/repo"
              className="block w-full bg-white border border-slate-200 rounded-sm h-11 px-3 font-mono text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-amber-300 focus:ring-2 focus:ring-amber-100"
            />
          </Field>
        </div>

        <div className="mt-4">
          <Field
            label="Feature brief"
            hint="What does the user do? What are the failure modes & non-functional reqs?"
            Icon={Sparkles}
            counter="412 chars"
          >
            <textarea
              rows={6}
              defaultValue="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
              className="block w-full bg-white border border-slate-200 rounded-sm px-3 py-2 text-sm text-slate-900 leading-relaxed resize-y focus:outline-none focus:border-amber-300 focus:ring-2 focus:ring-amber-100"
            />
          </Field>
        </div>

        <div className="mt-6 flex items-center justify-between gap-3 pt-4 border-t border-slate-200">
          <div className="text-xs text-slate-600 leading-relaxed">
            Will trigger <span className="font-semibold text-slate-900">6 sub-agents</span> via the
            super-agent orchestrator.
          </div>
          <button
            className="inline-flex items-center gap-2 h-11 px-6 rounded-sm uppercase tracking-wider text-sm font-semibold text-black shadow-sm"
            style={{ backgroundColor: GOLD }}
          >
            <Play className="h-4 w-4 fill-current" /> Run Pipeline →
          </button>
        </div>
      </SectionCard>
    </div>
  );
}

function ProductCard({
  Icon,
  title,
  tagline,
  meta,
  selected,
}: {
  Icon: LucideIcon;
  title: string;
  tagline: string;
  meta: string;
  selected?: boolean;
}) {
  return (
    <button
      className={
        "relative text-left rounded-md border p-4 transition-all shadow-sm hover:shadow-md " +
        (selected ? "" : "border-slate-200 bg-white hover:bg-slate-50")
      }
      style={
        selected
          ? { borderColor: GOLD, backgroundColor: `${GOLD}10` }
          : undefined
      }
    >
      {selected && (
        <>
          <span
            className="absolute top-0 left-0 right-0 h-[2px] rounded-t-md"
            style={{ backgroundColor: GOLD }}
          />
          <span
            className="absolute top-2 right-2 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-black text-[10px] font-bold uppercase tracking-[0.18em]"
            style={{ backgroundColor: GOLD }}
          >
            <Check className="h-3 w-3" /> Selected
          </span>
        </>
      )}
      <div className="flex items-center gap-2.5">
        <div
          className="h-10 w-10 grid place-items-center bg-white border border-slate-200 rounded-sm"
          style={{ color: GOLD_HOVER }}
        >
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <div className="font-semibold text-slate-900 text-sm">{title}</div>
          <div className="text-[10px] uppercase tracking-[0.22em] text-slate-500 font-mono mt-0.5">
            {meta}
          </div>
        </div>
      </div>
      <p className="text-xs text-slate-600 mt-3 leading-relaxed">{tagline}</p>
    </button>
  );
}

function Field({
  label,
  hint,
  Icon,
  optional,
  counter,
  children,
}: {
  label: string;
  hint?: string;
  Icon?: LucideIcon;
  optional?: boolean;
  counter?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <label className="flex items-center gap-1.5 text-[10px] uppercase tracking-[0.22em] text-slate-600 font-semibold">
          {Icon && <Icon className="h-3 w-3" style={{ color: GOLD_HOVER }} />}
          {label}
          {optional && <span className="text-slate-400 normal-case tracking-normal">(optional)</span>}
        </label>
        {counter && <span className="text-[10px] text-slate-400 font-mono">{counter}</span>}
      </div>
      {children}
      {hint && <p className="text-[11px] text-slate-500 leading-relaxed">{hint}</p>}
    </div>
  );
}

// =====================================================================
// 02 — LIVE RUN CONSOLE (collapsed config bar + orchestration + events)
// =====================================================================

function LiveRunPage() {
  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Kicker>Req → Design → Test</Kicker>
          <h1 className="text-4xl font-bold tracking-tight mt-2 text-slate-900">
            Requirements → Design → Tests
          </h1>
          <p className="text-sm text-slate-600 mt-2 max-w-2xl leading-relaxed">
            Live orchestration · 6 sub-agents triggered by the super-agent.
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <StatusPill status="running" />
          <button className="inline-flex items-center gap-1.5 h-9 px-3 rounded-sm border border-slate-200 bg-white text-slate-700 text-xs hover:bg-slate-50 shadow-sm">
            <History className="h-4 w-4" /> Run History
          </button>
          <button
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded-sm uppercase tracking-wider text-xs font-semibold text-black shadow-sm"
            style={{ backgroundColor: GOLD }}
          >
            <Plus className="h-4 w-4" /> New Run
          </button>
        </div>
      </div>

      {/* Collapsed-config bar */}
      <div className="rounded-md bg-white border border-slate-200 p-3.5 flex items-center gap-3 shadow-sm">
        <div
          className="h-9 w-9 grid place-items-center bg-white border border-slate-200 rounded-sm shrink-0"
          style={{ color: GOLD_HOVER }}
        >
          <FileText className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-sm font-semibold text-slate-900 flex items-center gap-2 flex-wrap">
            Requirements → Design → Tests
            <span className="text-[10px] font-mono text-slate-500">run_01HXZ4F7K2QY3</span>
          </div>
          <div className="text-[11px] text-slate-500 font-mono mt-0.5 truncate">
            feature_name=redeem-reward · brief=412 chars · started 14:22:08
          </div>
        </div>
        <button className="text-xs text-slate-600 hover:text-slate-900 inline-flex items-center gap-1">
          Edit <ChevronUp className="h-3 w-3" />
        </button>
      </div>

      {/* Orchestration diagram */}
      <SectionCard label="Orchestration">
        <div className="flex flex-col items-center">
          <div className="self-start mb-4">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-slate-200 text-slate-700 text-[10px] font-semibold uppercase tracking-[0.22em] font-mono shadow-sm">
              2/6 Complete
            </span>
          </div>

          <div
            className="relative inline-flex flex-col items-center px-6 py-3.5 rounded-md border min-w-[220px] shadow-sm"
            style={{ borderColor: GOLD, backgroundColor: `${GOLD}10` }}
          >
            <div className="flex items-center gap-2">
              <div
                className="h-7 w-7 grid place-items-center border rounded-sm"
                style={{ background: `${GOLD}26`, borderColor: `${GOLD}66`, color: GOLD_HOVER }}
              >
                <Workflow className="h-4 w-4" />
              </div>
              <div className="font-semibold text-slate-900 text-sm">Super Agent</div>
            </div>
            <div
              className="text-[10px] uppercase tracking-[0.22em] font-semibold mt-1.5 flex items-center gap-1"
              style={{ color: GOLD_HOVER }}
            >
              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Running
            </div>
          </div>

          <div className="w-px h-6 bg-slate-200" />

          <div className="w-full relative">
            <div className="h-px bg-slate-200 mx-auto" style={{ width: "calc(83% + 0px)" }} />
            <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(6, minmax(0,1fr))" }}>
              {AGENTS.map((a) => (
                <AgentNode key={a.key} {...a} />
              ))}
            </div>
          </div>

          <div className="mt-4 text-[11px] text-slate-500">
            Pipeline:{" "}
            <span className="font-medium text-slate-700">Requirements → Design → Tests</span> · 6
            sub-agents orchestrated by Super Agent
          </div>
        </div>
      </SectionCard>

      {/* Event stream */}
      <SectionCard label="Event Stream">
        <div className="rounded-sm border border-slate-200 overflow-hidden">
          <div className="px-3 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
            <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-slate-500">
              Events · live
            </div>
            <div className="text-[10px] font-mono text-slate-500">14 emitted</div>
          </div>
          <div className="divide-y divide-slate-100 font-mono text-[11px]">
            {EVENTS.map((e, i) => (
              <div key={i} className="px-3 py-2 flex items-center gap-3">
                <span className="text-slate-400 tabular-nums w-20">{e.ts}</span>
                <span
                  className={
                    "px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider " +
                    e.cls
                  }
                >
                  {e.kind}
                </span>
                <span className="text-slate-700">{e.node}</span>
                <span className="text-slate-500 truncate">{e.msg}</span>
              </div>
            ))}
          </div>
        </div>
      </SectionCard>
    </div>
  );
}

const AGENTS = [
  { key: "code_scanner_agent", label: "Code Scanner", status: "succeeded" },
  { key: "requirements_generator_agent", label: "Requirements", status: "succeeded" },
  { key: "design_generator_agent", label: "Design + API", status: "running" },
  { key: "testcase_generator_agent", label: "Test Cases", status: "pending" },
  { key: "automation_generator_agent", label: "Automation", status: "pending" },
  { key: "gap_analyzer_agent", label: "Gap Analyzer", status: "pending" },
] as const;

function AgentNode({ key: _, label, status }: { key: string; label: string; status: string }) {
  const map: Record<string, { border: string; bg: string; text: string; Icon: LucideIcon; spin?: boolean; lbl: string }> = {
    pending: {
      border: "border-slate-200",
      bg: "bg-white",
      text: "text-slate-400",
      Icon: Circle,
      lbl: "Pending",
    },
    running: {
      border: "",
      bg: "",
      text: "",
      Icon: Loader2,
      spin: true,
      lbl: "Running",
    },
    succeeded: {
      border: "border-emerald-200",
      bg: "bg-emerald-50",
      text: "text-emerald-700",
      Icon: CheckCircle2,
      lbl: "Success",
    },
  };
  const s = map[status];
  const I = s.Icon;
  const isRunning = status === "running";
  return (
    <div className="flex flex-col items-center pt-6 relative">
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-px h-6 bg-slate-200" />
      <div
        className={
          "w-full rounded-md border px-3 py-3 flex flex-col items-center text-center shadow-sm " +
          s.border +
          " " +
          s.bg
        }
        style={isRunning ? { borderColor: GOLD, backgroundColor: `${GOLD}10` } : undefined}
      >
        <div
          className="h-8 w-8 grid place-items-center mb-1.5 bg-white border border-slate-200 rounded-sm"
          style={{ color: GOLD_HOVER }}
        >
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="text-[11px] font-semibold text-slate-900 leading-tight">{label}</div>
        <div className="text-[9px] font-mono text-slate-400 mt-0.5 truncate max-w-full">
          {label.toLowerCase().replace(/\s+/g, "_")}
        </div>
        <div
          className={
            "text-[9px] uppercase tracking-[0.22em] font-semibold mt-1.5 flex items-center gap-1 " +
            (isRunning ? "" : s.text)
          }
          style={isRunning ? { color: GOLD_HOVER } : undefined}
        >
          <I className={"h-3 w-3 " + (s.spin ? "animate-spin" : "")} /> {s.lbl}
        </div>
      </div>
    </div>
  );
}

const EVENTS = [
  { ts: "14:22:08", kind: "started", cls: "bg-slate-100 text-slate-700", node: "super_agent", msg: "run accepted · 6 nodes queued" },
  { ts: "14:22:09", kind: "node_started", cls: "bg-amber-50 text-amber-700", node: "code_scanner_agent", msg: "scan repo prior-art" },
  { ts: "14:22:18", kind: "node_succeeded", cls: "bg-emerald-50 text-emerald-700", node: "code_scanner_agent", msg: "0 prior artifacts found · 9.1s" },
  { ts: "14:22:19", kind: "node_started", cls: "bg-amber-50 text-amber-700", node: "requirements_generator_agent", msg: "drafting REQ-001…REQ-007" },
  { ts: "14:23:02", kind: "node_succeeded", cls: "bg-emerald-50 text-emerald-700", node: "requirements_generator_agent", msg: "requirements.md · 7 REQs · 4 US · 43s" },
  { ts: "14:23:03", kind: "node_started", cls: "bg-amber-50 text-amber-700", node: "design_generator_agent", msg: "design.md + openapi.json (in progress)" },
  { ts: "14:23:55", kind: "log", cls: "bg-slate-100 text-slate-700", node: "design_generator_agent", msg: "openapi.json · 4 paths emitted · streaming…" },
];

// =====================================================================
// 03 — ACCESSIBILITY RESULTS DASHBOARD
// =====================================================================

function A11yResultsPage() {
  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Kicker>Accessibility</Kicker>
          <h1 className="text-4xl font-bold tracking-tight mt-2 text-slate-900">
            iana.org · WCAG 2.2 Audit
          </h1>
          <p className="text-sm text-slate-600 mt-2 max-w-2xl leading-relaxed">
            Multi-page crawl · 5 pages audited · 13 findings · run_01HXZ4F7K2QY3.
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <StatusPill status="succeeded" />
          <button className="inline-flex items-center gap-1.5 h-9 px-3 rounded-sm border border-slate-200 bg-white text-slate-700 text-xs hover:bg-slate-50 shadow-sm">
            <Download className="h-4 w-4" /> Export
          </button>
        </div>
      </div>

      {/* Tab bar */}
      <div className="rounded-sm border border-slate-200 bg-white p-1 inline-flex gap-1 shadow-sm">
        {[
          { id: "dash", label: "Dashboard", Icon: Eye, active: true },
          { id: "pages", label: "Pages (5)", Icon: FileText },
          { id: "report", label: "Report", Icon: FileText },
        ].map((t) => {
          const I = t.Icon;
          return (
            <button
              key={t.id}
              className={
                "px-3 py-1.5 rounded-sm text-xs font-medium inline-flex items-center gap-1.5 " +
                (t.active
                  ? "bg-slate-50 text-slate-900 border"
                  : "text-slate-600 hover:bg-slate-50")
              }
              style={t.active ? { borderColor: `${GOLD}66` } : undefined}
            >
              <I className="h-3.5 w-3.5" /> {t.label}
            </button>
          );
        })}
      </div>

      {/* Top stat row */}
      <div className="grid grid-cols-3 gap-4">
        <div className="rounded-md border border-slate-200 p-5 bg-white shadow-sm">
          <Kicker>Site</Kicker>
          <div className="font-mono text-xs text-slate-700 break-all mt-3 mb-3">
            https://www.iana.org
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <Stat n={12} k="Discovered" />
            <Stat n={5} k="Visited" />
            <Stat n={5} k="Audited" />
          </div>
        </div>
        <div className="rounded-md border border-slate-200 p-5 bg-white shadow-sm flex flex-col items-center justify-center">
          <Kicker>Avg Score</Kicker>
          <div className="text-5xl font-bold tabular-nums mt-3" style={{ color: GOLD_HOVER }}>
            86
          </div>
          <div className="text-xs text-slate-500 mt-2">across 5 pages</div>
        </div>
        <div className="rounded-md border border-slate-200 p-5 bg-white shadow-sm">
          <Kicker>Findings</Kicker>
          <div className="text-3xl font-bold text-slate-900 tabular-nums mb-3 mt-3">13</div>
          <div className="grid grid-cols-2 gap-1.5 text-xs font-mono">
            {[
              ["Critical", 1],
              ["High", 3],
              ["Medium", 6],
              ["Low", 3],
            ].map(([k, v]) => (
              <div key={k as string} className="flex justify-between">
                <span className="text-slate-600">{k as string}</span>
                <span className="text-slate-900 tabular-nums">{v as number}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* WCAG bars */}
      <div className="rounded-md border border-slate-200 p-5 bg-white space-y-4 shadow-sm">
        <Kicker>WCAG 2.2 Conformance</Kicker>
        <WcagBar level="A" pct={97} />
        <WcagBar level="AA" pct={86} />
        <WcagBar level="AAA" pct={62} />
        <div className="text-[11px] text-slate-500 pt-2 border-t border-slate-200 leading-relaxed">
          Pass-rate = (checks passed across all pages) / (checks evaluated). Level AAA includes
          contrast / target-size checks that require visual verification.
        </div>
      </div>

      {/* Pages list */}
      <div className="rounded-md border border-slate-200 bg-white overflow-hidden shadow-sm">
        <table className="w-full text-xs">
          <thead className="bg-slate-50">
            <tr className="text-left text-[10px] uppercase tracking-[0.22em] text-slate-500 border-b border-slate-200">
              <th className="px-3 py-3 font-semibold">Score</th>
              <th className="px-3 py-3 font-semibold">Page</th>
              <th className="px-3 py-3 text-right font-semibold">Findings</th>
              <th className="px-3 py-3 text-right font-semibold">Latency</th>
              <th className="px-3 py-3 text-right font-semibold"></th>
            </tr>
          </thead>
          <tbody>
            {[
              { url: "https://www.iana.org/", title: "Internet Assigned Numbers Authority", score: 92, f: 1, ms: 412, c: "text-emerald-600" },
              { url: "https://www.iana.org/domains", title: "Domain Name Services", score: 88, f: 2, ms: 374, c: "text-emerald-600" },
              { url: "https://www.iana.org/numbers", title: "Number Resources", score: 84, f: 3, ms: 401, c: "text-amber-600" },
              { url: "https://www.iana.org/protocols", title: "Protocol Registries", score: 81, f: 4, ms: 388, c: "text-amber-600" },
              { url: "https://www.iana.org/about", title: "About Us", score: 85, f: 3, ms: 356, c: "text-amber-600" },
            ].map((p, i) => (
              <tr key={i} className="border-b border-slate-100 last:border-0 hover:bg-slate-50 cursor-pointer">
                <td className={"px-3 py-2.5 font-mono font-semibold tabular-nums " + p.c}>{p.score}</td>
                <td className="px-3 py-2.5 font-mono text-slate-700">
                  <div className="truncate max-w-md">{p.url}</div>
                  <div className="text-[10px] text-slate-400 truncate max-w-md">{p.title}</div>
                </td>
                <td className="px-3 py-2.5 text-right font-mono text-slate-700 tabular-nums">{p.f}</td>
                <td className="px-3 py-2.5 text-right font-mono text-slate-400 tabular-nums">{p.ms}ms</td>
                <td className="px-3 py-2.5 text-right text-[11px]" style={{ color: GOLD_HOVER }}>
                  Open →
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Stat({ n, k }: { n: number; k: string }) {
  return (
    <div>
      <div className="text-xl font-bold text-slate-900 tabular-nums">{n}</div>
      <div className="text-[10px] uppercase tracking-[0.18em] text-slate-500">{k}</div>
    </div>
  );
}

function WcagBar({ level, pct }: { level: string; pct: number }) {
  const color = pct >= 90 ? "bg-emerald-500" : pct >= 70 ? "" : "bg-red-500";
  const text = pct >= 90 ? "text-emerald-600" : pct >= 70 ? "" : "text-red-600";
  return (
    <div>
      <div className="flex items-baseline justify-between mb-1">
        <div className="text-[11px] uppercase tracking-[0.18em] font-semibold text-slate-600">
          Level {level}
        </div>
        <div
          className={"text-lg font-bold tabular-nums " + text}
          style={pct >= 70 && pct < 90 ? { color: GOLD_HOVER } : undefined}
        >
          {pct}%
        </div>
      </div>
      <div className="h-2 rounded-sm bg-slate-100 overflow-hidden">
        <div
          className={"h-full transition-all " + color}
          style={{
            width: pct + "%",
            ...(pct >= 70 && pct < 90 ? { backgroundColor: GOLD } : {}),
          }}
        />
      </div>
    </div>
  );
}

// =====================================================================
// 04 — RUNS HISTORY
// =====================================================================

function RunsPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Kicker>Run History</Kicker>
          <h1 className="text-4xl font-bold tracking-tight mt-2 text-slate-900">
            All Orchestrated Runs
          </h1>
          <p className="text-sm text-slate-600 mt-2 leading-relaxed">
            Every orchestrated agent run, across all products. Polled every 3s.
          </p>
        </div>
        <button
          className="inline-flex items-center gap-1.5 h-10 px-4 rounded-sm uppercase tracking-wider text-xs font-semibold text-black shadow-sm"
          style={{ backgroundColor: GOLD }}
        >
          Launch New Run <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-4 gap-3">
        <StatCard label="Total runs" value={42} accent="neutral" />
        <StatCard label="Running" value={1} accent="gold" pulse />
        <StatCard label="Succeeded" value={37} accent="emerald" />
        <StatCard label="Failed" value={4} accent="red" />
      </div>

      <div className="bg-white border border-slate-200 rounded-md overflow-hidden shadow-sm">
        <table className="w-full text-sm">
          <thead className="text-[10px] uppercase tracking-[0.22em] text-slate-500 border-b border-slate-200 bg-slate-50">
            <tr>
              <th className="text-left px-4 py-3 font-semibold">Run</th>
              <th className="text-left px-4 py-3 font-semibold">Product</th>
              <th className="text-left px-4 py-3 font-semibold">Status</th>
              <th className="text-left px-4 py-3 font-semibold">Started</th>
              <th className="text-left px-4 py-3 font-semibold">Duration</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {[
              { id: "run_01HXZ4F7K2QY3", product: "Req → Design → Test", Icon: FileText, status: "running", start: "now", abs: "Today 14:22:08", dur: "—" },
              { id: "run_01HXZ3M2NPAB1", product: "Accessibility", Icon: Eye, status: "succeeded", start: "14m ago", abs: "Today 14:08:01", dur: "47.3s" },
              { id: "run_01HXZ2K5LM9X4", product: "PR Regression", Icon: GitBranch, status: "succeeded", start: "1h ago", abs: "Today 13:11:47", dur: "1.4m" },
              { id: "run_01HXZ1J4PQ7Y2", product: "Req → Design → Test", Icon: FileText, status: "failed", start: "3h ago", abs: "Today 11:03:22", dur: "12.6s" },
              { id: "run_01HXYZ8X2VR0G", product: "Accessibility", Icon: Eye, status: "succeeded", start: "6h ago", abs: "Today 08:42:11", dur: "38.9s" },
            ].map((r) => {
              const I = r.Icon;
              return (
                <tr
                  key={r.id}
                  className="border-b border-slate-100 last:border-0 hover:bg-slate-50 transition-colors"
                >
                  <td className="px-4 py-3">
                    <a
                      className="font-mono text-xs text-slate-700 hover:underline"
                      style={{ color: undefined }}
                    >
                      {r.id}
                    </a>
                  </td>
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center gap-1.5 px-2 py-1 text-xs font-medium border border-slate-200 bg-white text-slate-700 rounded-sm">
                      <I className="h-3.5 w-3.5" style={{ color: GOLD_HOVER }} /> {r.product}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <StatusPill status={r.status as any} />
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <div>{r.start}</div>
                    <div className="text-[10px] text-slate-400 font-mono">{r.abs}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-700 tabular-nums font-mono text-xs">{r.dur}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      className="inline-flex items-center gap-1 text-xs font-semibold hover:underline"
                      style={{ color: GOLD_HOVER }}
                    >
                      Open <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  accent,
  pulse,
}: {
  label: string;
  value: number;
  accent: "neutral" | "gold" | "emerald" | "red";
  pulse?: boolean;
}) {
  const textCls = {
    neutral: "text-slate-900",
    gold: "",
    emerald: "text-emerald-600",
    red: "text-red-600",
  }[accent];
  const dotCls = {
    neutral: "bg-slate-300",
    gold: "",
    emerald: "bg-emerald-500",
    red: "bg-red-500",
  }[accent];
  return (
    <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <div className="text-[10px] uppercase tracking-[0.22em] font-semibold text-slate-500">
          {label}
        </div>
        <span
          className={"h-2 w-2 rounded-full " + dotCls + " " + (pulse ? "animate-pulse" : "")}
          style={accent === "gold" ? { backgroundColor: GOLD } : undefined}
        />
      </div>
      <div
        className={"text-3xl font-bold tabular-nums mt-2 " + textCls}
        style={accent === "gold" ? { color: GOLD_HOVER } : undefined}
      >
        {value}
      </div>
    </div>
  );
}

// =====================================================================
// 05 — LOGIN (split, light left + cinematic dark right)
// =====================================================================

function LoginScreen() {
  return (
    <div className="grid grid-cols-[1fr_1.1fr] bg-white text-slate-900 font-sans border border-slate-200 rounded-md overflow-hidden shadow-sm" style={{ minHeight: 720 }}>
      {/* LEFT */}
      <div className="relative flex flex-col bg-white border-r border-slate-200">
        <div className="flex items-center gap-3 px-10 py-6 border-b border-slate-200">
          <div
            className="h-7 w-7 grid place-items-center rounded-sm font-bold text-black text-sm"
            style={{ backgroundColor: GOLD }}
          >
            P
          </div>
          <span className="text-sm font-semibold tracking-tight">Photon</span>
          <span className="text-[10px] uppercase tracking-[0.22em] text-slate-500 border-l border-slate-200 pl-3">
            Console
          </span>
        </div>

        <div className="flex-1 flex flex-col justify-center px-16">
          <div className="mx-auto w-full max-w-sm space-y-8 py-12">
            <div>
              <Kicker>Operator Sign-in</Kicker>
              <h2 className="text-4xl font-bold tracking-tight leading-tight mt-3 text-slate-900">
                Welcome back.
              </h2>
              <p className="text-sm text-slate-600 mt-3 leading-relaxed">
                Sign in to orchestrate accessibility audits, design generation, and regression
                scoring.
              </p>
            </div>

            <form className="space-y-5">
              <div className="space-y-2">
                <label className="text-[10px] uppercase tracking-[0.22em] text-slate-600 font-semibold">
                  Email
                </label>
                <input
                  defaultValue="admin@phtn.ai"
                  className="block w-full rounded-sm h-11 bg-white border border-slate-200 text-slate-900 px-3 focus:outline-none focus:border-amber-300 focus:ring-2 focus:ring-amber-100"
                />
              </div>
              <div className="space-y-2">
                <label className="text-[10px] uppercase tracking-[0.22em] text-slate-600 font-semibold">
                  Password
                </label>
                <input
                  type="password"
                  defaultValue="••••••••••••"
                  className="block w-full rounded-sm h-11 bg-white border border-slate-200 text-slate-900 px-3 focus:outline-none focus:border-amber-300 focus:ring-2 focus:ring-amber-100"
                />
              </div>
              <button
                className="w-full h-11 rounded-sm font-semibold uppercase tracking-wider text-sm text-black shadow-sm"
                style={{ backgroundColor: GOLD }}
              >
                Sign In →
              </button>
            </form>

            <div className="border border-slate-200 bg-white rounded-sm shadow-sm">
              <button className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-slate-50">
                <span className="flex items-center gap-2.5">
                  <span className="relative flex h-1.5 w-1.5">
                    <span
                      className="absolute inline-flex h-full w-full animate-ping opacity-75"
                      style={{ backgroundColor: GOLD }}
                    />
                    <span
                      className="relative inline-flex h-1.5 w-1.5"
                      style={{ backgroundColor: GOLD }}
                    />
                  </span>
                  <span className="text-[10px] font-semibold uppercase tracking-[0.22em] text-slate-900">
                    Try the demo
                  </span>
                  <span className="text-[10px] text-slate-500 tracking-wider">no signup</span>
                </span>
                <span className="text-slate-400 text-sm">▾</span>
              </button>
            </div>

            <div className="text-xs text-center text-slate-500">
              Need to bootstrap?{" "}
              <button
                className="underline underline-offset-4 font-medium"
                style={{ color: GOLD_HOVER }}
              >
                Create first admin
              </button>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between px-10 py-5 border-t border-slate-200 text-[10px] uppercase tracking-[0.22em] text-slate-400">
          <span>© 2026 Photon AI</span>
          <span>v1.0.0 · Schema v20</span>
        </div>
      </div>

      {/* RIGHT — cinematic dark hero */}
      <div className="relative flex flex-col justify-between p-12 overflow-hidden bg-[#0a0a0a] text-white">
        <div
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(120% 80% at 20% 0%, rgba(236,187,104,0.18), transparent 60%), linear-gradient(135deg, #0a0a0a 0%, #111 100%)",
          }}
        />
        <div
          className="absolute -top-32 -right-32 w-[520px] h-[520px] opacity-40 blur-3xl"
          style={{ background: "radial-gradient(circle, #ECBB68 0%, transparent 65%)" }}
        />

        <div className="relative flex items-center justify-end">
          <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.22em] text-white/55">
            <span className="relative flex h-1.5 w-1.5">
              <span
                className="absolute inline-flex h-full w-full animate-ping opacity-75"
                style={{ backgroundColor: GOLD }}
              />
              <span
                className="relative inline-flex h-1.5 w-1.5"
                style={{ backgroundColor: GOLD }}
              />
            </span>
            13 sub-agents online
          </div>
        </div>

        <div className="relative space-y-7 max-w-xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 border border-white/15 bg-black/40 backdrop-blur-sm">
            <span className="w-1 h-1" style={{ backgroundColor: GOLD }} />
            <span className="text-[10px] uppercase tracking-[0.22em] text-white/70 font-mono">
              PHTN-SCHEMA v20 · PHTN-AGENT v10
            </span>
          </div>
          <h1 className="text-6xl font-bold leading-[0.98] tracking-tight">
            Agent Orchestration
            <br />
            <span style={{ color: GOLD }}>at Scale.</span>
          </h1>
          <p className="text-white/70 text-lg leading-relaxed max-w-md">
            One super-agent. Three products. Accessibility audits, requirements&nbsp;→&nbsp;design&nbsp;→&nbsp;tests,
            and pull-request regression scoring — all on the Photon agent framework.
          </p>
          <div className="grid grid-cols-3 gap-px bg-white/10 border border-white/10 max-w-md">
            {[
              { k: "Products", v: "3" },
              { k: "Sub-agents", v: "13" },
              { k: "Schema", v: "v20" },
            ].map((m) => (
              <div key={m.k} className="bg-black/70 backdrop-blur px-4 py-3">
                <div className="text-2xl font-bold tabular-nums" style={{ color: GOLD }}>
                  {m.v}
                </div>
                <div className="text-[10px] uppercase tracking-[0.22em] text-white/50 mt-0.5">
                  {m.k}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative text-[10px] uppercase tracking-[0.22em] text-white/40 font-mono">
          super-agent · localhost:7100
        </div>
      </div>
    </div>
  );
}

// =====================================================================
// EXPORT — stacked sections inside light shell
// =====================================================================

function SectionDivider({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-3 px-8 py-6 bg-white border-y border-slate-200">
      <span
        className="text-[10px] uppercase tracking-[0.22em] font-mono font-semibold px-2 py-1 border"
        style={{ borderColor: `${GOLD}66`, color: GOLD_HOVER, backgroundColor: `${GOLD}14` }}
      >
        Screen
      </span>
      <span className="text-sm font-semibold tracking-tight text-slate-900">{label}</span>
    </div>
  );
}

export function PhotonLight() {
  return (
    <div style={{ width: 1280 }} className="bg-white">
      {/* Screen 1 — Workflow / picker / launcher */}
      <Shell page="workflow">
        <WorkflowPage />
      </Shell>

      <SectionDivider label="Live Run Console" />

      {/* Screen 2 — Live run */}
      <Shell page="workflow">
        <LiveRunPage />
      </Shell>

      <SectionDivider label="Accessibility Results Dashboard" />

      {/* Screen 3 — Accessibility results */}
      <Shell page="a11y">
        <A11yResultsPage />
      </Shell>

      <SectionDivider label="Run History" />

      {/* Screen 4 — Runs */}
      <Shell page="runs">
        <RunsPage />
      </Shell>

      <SectionDivider label="Sign In" />

      {/* Screen 5 — Login (no shell, full split) */}
      <div className="p-8 bg-slate-50/40">
        <LoginScreen />
      </div>
    </div>
  );
}
