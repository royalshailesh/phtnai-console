import {
  Eye,
  FileText,
  GitBranch,
  Play,
  CheckCircle2,
  Circle,
  Loader2,
  Download,
  Search,
  Bell,
  ChevronRight,
  Sparkles,
  Activity,
  Layers,
  Settings,
  LayoutGrid,
  Workflow,
  Cpu,
  ArrowRight,
  Lock,
  Mail,
  ShieldCheck,
} from "lucide-react";

const glass =
  "bg-white/60 backdrop-blur-xl border border-white/40 shadow-[0_8px_30px_rgb(0,0,0,0.04)] rounded-2xl";
const glassSoft =
  "bg-white/40 backdrop-blur-xl border border-white/40 rounded-2xl";

function Pill({
  children,
  tone = "blue",
}: {
  children: React.ReactNode;
  tone?: "blue" | "green" | "amber" | "red" | "slate" | "violet";
}) {
  const tones: Record<string, string> = {
    blue: "bg-[#007AFF]/10 text-[#007AFF] border-[#007AFF]/20",
    green: "bg-emerald-500/10 text-emerald-700 border-emerald-500/20",
    amber: "bg-amber-500/15 text-amber-700 border-amber-500/20",
    red: "bg-rose-500/10 text-rose-700 border-rose-500/20",
    slate: "bg-slate-500/10 text-slate-700 border-slate-500/20",
    violet: "bg-violet-500/10 text-violet-700 border-violet-500/20",
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-medium rounded-full border backdrop-blur ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

export function Apple() {
  return (
    <div
      className="min-h-screen font-sans text-slate-900 relative overflow-hidden bg-gradient-to-br from-slate-50 via-white to-blue-50"
      style={{ fontFamily: "system-ui, -apple-system, 'SF Pro Display', sans-serif" }}
    >
      {/* Background color blobs */}
      <div className="pointer-events-none absolute -top-40 -left-32 w-[600px] h-[600px] rounded-full bg-blue-400/20 blur-[120px]" />
      <div className="pointer-events-none absolute top-[800px] -right-40 w-[500px] h-[500px] rounded-full bg-violet-400/20 blur-[120px]" />
      <div className="pointer-events-none absolute top-[1800px] left-1/3 w-[500px] h-[500px] rounded-full bg-cyan-300/20 blur-[120px]" />

      <div className="relative">
        {/* 01 — TOP NAV */}
        <header className="sticky top-0 z-30 px-10 pt-5">
          <div
            className={`${glass} flex items-center justify-between px-6 py-3`}
          >
            <div className="flex items-center gap-10">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#007AFF] to-[#5856D6] flex items-center justify-center shadow-[0_4px_12px_rgba(0,122,255,0.35)]">
                  <Sparkles className="w-4 h-4 text-white" />
                </div>
                <div className="flex items-baseline gap-1.5">
                  <span className="text-[17px] font-semibold tracking-tight">
                    Photon
                  </span>
                  <span className="text-[11px] font-medium text-slate-500">
                    .AI Console
                  </span>
                </div>
              </div>
              <nav className="flex items-center gap-1 text-[13px]">
                {[
                  { label: "Workflow", icon: Workflow, active: true },
                  { label: "Runs", icon: Activity },
                  { label: "Agents", icon: Cpu },
                  { label: "Settings", icon: Settings },
                ].map((item) => (
                  <button
                    key={item.label}
                    className={`flex items-center gap-2 px-3.5 py-1.5 rounded-full transition-all ${
                      item.active
                        ? "bg-slate-900/5 text-slate-900 font-medium"
                        : "text-slate-600 hover:bg-slate-900/5"
                    }`}
                  >
                    <item.icon className="w-3.5 h-3.5" />
                    {item.label}
                  </button>
                ))}
              </nav>
            </div>
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-900/5 text-[12px] text-slate-500 w-64">
                <Search className="w-3.5 h-3.5" />
                <span>Search runs, agents…</span>
                <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded bg-white/80 border border-slate-200/60 font-mono">
                  ⌘K
                </span>
              </div>
              <button className="w-8 h-8 rounded-full bg-slate-900/5 flex items-center justify-center text-slate-600">
                <Bell className="w-4 h-4" />
              </button>
              <div className="flex items-center gap-2.5 pl-2">
                <div className="text-right leading-tight">
                  <div className="text-[12px] font-medium">Mira Chen</div>
                  <div className="text-[10px] text-slate-500">Platform · acme</div>
                </div>
                <div className="w-9 h-9 rounded-full bg-gradient-to-br from-pink-300 to-orange-300 flex items-center justify-center text-white text-[12px] font-semibold shadow-inner">
                  MC
                </div>
              </div>
            </div>
          </div>
        </header>

        {/* Hero header */}
        <section className="px-10 pt-10 pb-6 flex items-end justify-between">
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Pill tone="blue">
                <span className="w-1.5 h-1.5 rounded-full bg-[#007AFF] animate-pulse" />
                13 sub-agents online
              </Pill>
              <Pill tone="slate">PHTN-SCHEMA v20 · PHTN-AGENT v10</Pill>
            </div>
            <h1 className="text-[44px] leading-[1.05] font-semibold tracking-tight text-slate-900">
              Agent Orchestration at Scale.
            </h1>
            <p className="mt-3 text-[16px] text-slate-500 max-w-xl">
              One super-agent. Three products. Compose, launch and observe every
              workflow from a single surface.
            </p>
          </div>
          <div className={`${glass} px-5 py-3 flex items-center gap-6 text-[12px]`}>
            <div>
              <div className="text-slate-500">Region</div>
              <div className="font-medium">us-west-2</div>
            </div>
            <div className="w-px h-8 bg-slate-200/70" />
            <div>
              <div className="text-slate-500">Runtime</div>
              <div className="font-medium">healthy</div>
            </div>
            <div className="w-px h-8 bg-slate-200/70" />
            <div>
              <div className="text-slate-500">Quota</div>
              <div className="font-medium">82% available</div>
            </div>
          </div>
        </section>

        {/* 02 — PRODUCTS PICKER */}
        <section className="px-10 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#007AFF] font-medium mb-1">
                Step 01
              </div>
              <h2 className="text-[22px] font-semibold tracking-tight">
                Choose a product
              </h2>
            </div>
            <div className="flex items-center gap-1.5 text-[12px] text-slate-500">
              <div className="w-6 h-1.5 rounded-full bg-[#007AFF]" />
              <div className="w-6 h-1.5 rounded-full bg-slate-300" />
              <div className="w-6 h-1.5 rounded-full bg-slate-300" />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-6">
            {[
              {
                icon: Eye,
                title: "Accessibility",
                agents: "3 sub-agents",
                schema: "PHTN-SCHEMA v20",
                tag: "Site-wide WCAG 2.2 A / AA / AAA dashboards.",
                tone: "from-cyan-400 to-blue-500",
              },
              {
                icon: FileText,
                title: "Req → Design → Tests",
                agents: "6 sub-agents",
                schema: "PHTN-SCHEMA v20",
                tag: "From a one-paragraph brief to OpenAPI, tests, JMeter.",
                tone: "from-[#007AFF] to-violet-500",
                selected: true,
              },
              {
                icon: GitBranch,
                title: "PR Regression Impact",
                agents: "5 sub-agents",
                schema: "PHTN-SCHEMA v20",
                tag: "Score the blast radius of any pull request.",
                tone: "from-fuchsia-400 to-rose-500",
              },
            ].map((p) => (
              <div
                key={p.title}
                className={`${glass} relative p-6 transition-all ${
                  p.selected
                    ? "ring-2 ring-[#007AFF] shadow-[0_12px_40px_rgba(0,122,255,0.18)]"
                    : ""
                }`}
              >
                {p.selected && (
                  <div className="absolute top-4 right-4">
                    <Pill tone="blue">
                      <CheckCircle2 className="w-3 h-3" /> Selected
                    </Pill>
                  </div>
                )}
                <div
                  className={`w-12 h-12 rounded-2xl bg-gradient-to-br ${p.tone} flex items-center justify-center shadow-lg mb-4`}
                >
                  <p.icon className="w-6 h-6 text-white" />
                </div>
                <h3 className="text-[18px] font-semibold tracking-tight">
                  {p.title}
                </h3>
                <p className="text-[13px] text-slate-500 mt-1.5 leading-relaxed">
                  {p.tag}
                </p>
                <div className="flex items-center gap-2 mt-5">
                  <Pill tone="slate">{p.agents}</Pill>
                  <Pill tone="slate">{p.schema}</Pill>
                </div>
                <div className="mt-5 pt-4 border-t border-slate-200/60 flex items-center justify-between text-[12px]">
                  <span className="text-slate-500">
                    Latest run · 11 min ago
                  </span>
                  <button className="text-[#007AFF] font-medium flex items-center gap-1">
                    Open <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* 03 — RUN LAUNCHER */}
        <section className="px-10 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#007AFF] font-medium mb-1">
                Step 02
              </div>
              <h2 className="text-[22px] font-semibold tracking-tight">
                Configure run · Req → Design → Tests
              </h2>
            </div>
            <Pill tone="violet">
              <Layers className="w-3 h-3" /> 6-stage LLM pipeline
            </Pill>
          </div>

          <div className={`${glass} p-8 grid grid-cols-3 gap-8`}>
            <div className="col-span-2 space-y-6">
              <div className="flex gap-2 flex-wrap">
                <span className="text-[12px] text-slate-500 mr-1 self-center">
                  Try:
                </span>
                {[
                  { label: "Reward Redemption", active: true },
                  { label: "Two-Factor Enrollment" },
                  { label: "Statement PDF Export" },
                ].map((c) => (
                  <button
                    key={c.label}
                    className={`px-3 py-1.5 rounded-full text-[12px] border transition ${
                      c.active
                        ? "bg-[#007AFF]/10 border-[#007AFF]/30 text-[#007AFF] font-medium"
                        : "bg-white/60 border-slate-200/60 text-slate-600 hover:border-slate-300"
                    }`}
                  >
                    {c.label}
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-2 gap-5">
                <div>
                  <label className="text-[12px] font-medium text-slate-700">
                    Feature name
                  </label>
                  <div className="mt-1.5 px-4 py-3 rounded-xl bg-white/70 border border-slate-200/70 text-[14px]">
                    Reward Redemption
                  </div>
                </div>
                <div>
                  <label className="text-[12px] font-medium text-slate-700">
                    Repo URL{" "}
                    <span className="text-slate-400 font-normal">(optional)</span>
                  </label>
                  <div className="mt-1.5 px-4 py-3 rounded-xl bg-white/70 border border-slate-200/70 text-[14px] font-mono text-slate-700">
                    https://github.com/acme/payments
                  </div>
                </div>
              </div>

              <div>
                <label className="text-[12px] font-medium text-slate-700">
                  Feature brief
                </label>
                <div className="mt-1.5 p-4 rounded-xl bg-white/70 border border-slate-200/70 text-[13.5px] leading-relaxed text-slate-700">
                  Customer can redeem a reward via{" "}
                  <span className="font-mono text-[#007AFF]">
                    POST /rewards/{"{id}"}/redeem
                  </span>
                  . Idempotent on a client-supplied{" "}
                  <span className="font-mono">Idempotency-Key</span> header.
                  Returns <span className="font-mono">200</span> with the
                  redemption record,{" "}
                  <span className="font-mono">409</span> if already redeemed,{" "}
                  <span className="font-mono">410</span> if expired,{" "}
                  <span className="font-mono">404</span> if unknown. Emits an
                  audit event{" "}
                  <span className="font-mono">reward.redeemed</span> and updates
                  the customer profile within 2 seconds.
                </div>
              </div>

              <div className="flex items-center gap-4 pt-2">
                <button className="group inline-flex items-center gap-2 px-6 py-3 rounded-full bg-[#007AFF] text-white font-medium text-[14px] shadow-[0_8px_24px_rgba(0,122,255,0.35)] hover:shadow-[0_10px_28px_rgba(0,122,255,0.45)] transition">
                  Run Pipeline
                  <ArrowRight className="w-4 h-4 group-hover:translate-x-0.5 transition" />
                </button>
                <span className="text-[12px] text-slate-500">
                  Will trigger 6 sub-agents via the super-agent orchestrator.
                </span>
              </div>
            </div>

            <div className={`${glassSoft} p-5`}>
              <div className="text-[12px] font-medium text-slate-700 mb-3">
                Pipeline preview
              </div>
              <div className="space-y-2.5">
                {[
                  "code_scanner",
                  "requirements_generator",
                  "design_generator",
                  "testcase_generator",
                  "automation_generator",
                  "gap_analyzer",
                ].map((n, i) => (
                  <div
                    key={n}
                    className="flex items-center gap-3 text-[12.5px] font-mono text-slate-700"
                  >
                    <div className="w-5 h-5 rounded-full bg-white/80 border border-slate-200 flex items-center justify-center text-[10px] text-slate-500">
                      {i + 1}
                    </div>
                    {n}
                  </div>
                ))}
              </div>
              <div className="mt-5 pt-4 border-t border-slate-200/60 text-[11px] text-slate-500">
                Outputs: requirements.md · design.md · openapi.json ·
                test-cases.md · plan.jmx · gap_analysis.md
              </div>
            </div>
          </div>
        </section>

        {/* 04 — LIVE RUN CONSOLE */}
        <section className="px-10 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#007AFF] font-medium mb-1">
                Step 03
              </div>
              <h2 className="text-[22px] font-semibold tracking-tight">
                Live run console
              </h2>
              <div className="text-[12px] text-slate-500 mt-1 font-mono">
                run_01HXZ4F7K2QY3 · reward-redemption · started 12:03:58 UTC
              </div>
            </div>
            <Pill tone="blue">
              <Loader2 className="w-3 h-3 animate-spin" /> RUNNING
            </Pill>
          </div>

          <div className="grid grid-cols-5 gap-6">
            <div className={`${glass} p-6 col-span-3`}>
              <div className="flex items-center justify-between mb-5">
                <div className="text-[13px] font-medium">
                  Pipeline timeline · 6 nodes
                </div>
                <div className="text-[11px] text-slate-500">
                  2 done · 1 running · 3 pending
                </div>
              </div>

              <div className="relative">
                <div className="absolute left-[19px] top-2 bottom-2 w-px bg-slate-200" />
                {[
                  {
                    n: "code_scanner",
                    s: "done",
                    t: "12:03:58 → 12:04:08 · 10.2s",
                    d: "Scanned 142 files in acme/payments",
                  },
                  {
                    n: "requirements_generator",
                    s: "done",
                    t: "12:04:12 → 12:04:28 · 16.4s",
                    d: "Drafted 14 functional + 6 non-functional requirements",
                  },
                  {
                    n: "design_generator",
                    s: "running",
                    t: "12:04:31 → …",
                    d: "Composing OpenAPI 3.1 spec and sequence diagrams",
                  },
                  {
                    n: "testcase_generator",
                    s: "pending",
                    t: "queued",
                    d: "Will generate ≈ 38 test cases from requirements",
                  },
                  {
                    n: "automation_generator",
                    s: "pending",
                    t: "queued",
                    d: "Produces JMeter plan.jmx + Playwright suites",
                  },
                  {
                    n: "gap_analyzer",
                    s: "pending",
                    t: "queued",
                    d: "Cross-checks design vs requirements coverage",
                  },
                ].map((node) => (
                  <div
                    key={node.n}
                    className="relative pl-12 pb-5 last:pb-0"
                  >
                    <div className="absolute left-0 top-0 w-10 h-10 rounded-full bg-white border border-slate-200/70 flex items-center justify-center shadow-sm">
                      {node.s === "done" && (
                        <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                      )}
                      {node.s === "running" && (
                        <Loader2 className="w-5 h-5 text-[#007AFF] animate-spin" />
                      )}
                      {node.s === "pending" && (
                        <Circle className="w-5 h-5 text-slate-300" />
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[13.5px] text-slate-900">
                        {node.n}
                      </span>
                      {node.s === "done" && <Pill tone="green">succeeded</Pill>}
                      {node.s === "running" && <Pill tone="blue">running</Pill>}
                      {node.s === "pending" && (
                        <Pill tone="slate">pending</Pill>
                      )}
                    </div>
                    <div className="text-[11.5px] font-mono text-slate-500 mt-0.5">
                      {node.t}
                    </div>
                    <div className="text-[12.5px] text-slate-600 mt-1">
                      {node.d}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className={`${glass} p-0 col-span-2 flex flex-col`}>
              <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200/60">
                <div className="text-[13px] font-medium">Event stream</div>
                <div className="flex items-center gap-1.5 text-[11px] text-emerald-600">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  live
                </div>
              </div>
              <div className="p-5 font-mono text-[11.5px] space-y-1.5 leading-relaxed">
                {[
                  ["12:04:42", "token_stream", "design_generator · 1,284 tok", "slate"],
                  ["12:04:38", "tool_called", "openapi_validator", "violet"],
                  ["12:04:31", "node_started", "design_generator", "blue"],
                  ["12:04:28", "node_succeeded", "requirements_generator", "green"],
                  ["12:04:22", "token_stream", "requirements_generator · 2,108 tok", "slate"],
                  ["12:04:12", "node_started", "requirements_generator", "blue"],
                  ["12:04:08", "node_succeeded", "code_scanner", "green"],
                  ["12:04:03", "tool_called", "repo_indexer", "violet"],
                  ["12:03:58", "node_started", "code_scanner", "blue"],
                  ["12:03:58", "run_created", "by mira.chen@acme", "slate"],
                ].map((e, i) => (
                  <div key={i} className="flex gap-2">
                    <span className="text-slate-400">[{e[0]}]</span>
                    <Pill tone={e[3] as any}>{e[1]}</Pill>
                    <span className="text-slate-700 truncate">{e[2]}</span>
                  </div>
                ))}
              </div>
              <div className="px-5 py-3 border-t border-slate-200/60 text-[11px] text-slate-500 flex items-center justify-between">
                <span>Streamed via SSE · super-agent orchestrator</span>
                <button className="text-[#007AFF] font-medium">
                  Open full log
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* 05 — RESULTS VIEWER (a11y) */}
        <section className="px-10 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#007AFF] font-medium mb-1">
                Results · Accessibility
              </div>
              <h2 className="text-[22px] font-semibold tracking-tight">
                iana.org · audit complete
              </h2>
              <div className="text-[12px] text-slate-500 mt-1 font-mono">
                seed https://www.iana.org · max_pages 5 · max_depth 2
              </div>
            </div>
            <button className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-slate-900 text-white text-[12.5px] font-medium shadow-lg hover:bg-slate-800">
              <Download className="w-3.5 h-3.5" />
              Download bundle (.zip)
            </button>
          </div>

          <div className={`${glass} p-0 overflow-hidden`}>
            <div className="flex items-center gap-1 px-5 pt-4 border-b border-slate-200/60">
              {["Dashboard", "Pages", "Report"].map((t, i) => (
                <button
                  key={t}
                  className={`px-4 py-2.5 text-[13px] font-medium border-b-2 -mb-px transition ${
                    i === 0
                      ? "border-[#007AFF] text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-700"
                  }`}
                >
                  {t}
                </button>
              ))}
              <div className="ml-auto text-[11px] text-slate-500 pb-2">
                Run finished 14:22:11 UTC · 1m 48s
              </div>
            </div>

            <div className="p-7 grid grid-cols-12 gap-6">
              <div className={`${glassSoft} p-5 col-span-3`}>
                <div className="text-[11px] uppercase tracking-wider text-slate-500">
                  Pages audited
                </div>
                <div className="text-[36px] font-semibold tracking-tight mt-1">
                  5
                </div>
                <div className="text-[12px] text-slate-500 mt-1">
                  crawled in 38s
                </div>
              </div>
              <div className={`${glassSoft} p-5 col-span-3`}>
                <div className="text-[11px] uppercase tracking-wider text-slate-500">
                  Findings
                </div>
                <div className="text-[36px] font-semibold tracking-tight mt-1">
                  13
                </div>
                <div className="text-[12px] text-slate-500 mt-1">
                  across 4 of 5 pages
                </div>
              </div>
              <div className={`${glassSoft} p-5 col-span-3`}>
                <div className="text-[11px] uppercase tracking-wider text-slate-500">
                  Average score
                </div>
                <div className="text-[36px] font-semibold tracking-tight mt-1 text-emerald-600">
                  86<span className="text-slate-400 text-[20px]">/100</span>
                </div>
                <div className="text-[12px] text-slate-500 mt-1">
                  +4 vs last run
                </div>
              </div>
              <div className={`${glassSoft} p-5 col-span-3`}>
                <div className="text-[11px] uppercase tracking-wider text-slate-500">
                  WCAG version
                </div>
                <div className="text-[24px] font-semibold tracking-tight mt-2">
                  2.2 · A / AA / AAA
                </div>
                <div className="text-[12px] text-slate-500 mt-1">
                  by a11y_reporter
                </div>
              </div>

              <div className={`${glassSoft} p-6 col-span-7`}>
                <div className="text-[13px] font-medium mb-4">
                  WCAG 2.2 pass-rate
                </div>
                <div className="space-y-4">
                  {[
                    { l: "Level A", v: 80, color: "bg-emerald-500" },
                    { l: "Level AA", v: 100, color: "bg-[#007AFF]" },
                    { l: "Level AAA", v: 50, color: "bg-amber-500" },
                  ].map((b) => (
                    <div key={b.l}>
                      <div className="flex justify-between text-[12.5px] mb-1.5">
                        <span className="font-medium text-slate-700">{b.l}</span>
                        <span className="font-mono text-slate-500">
                          {b.v}%
                        </span>
                      </div>
                      <div className="h-2.5 rounded-full bg-slate-200/70 overflow-hidden">
                        <div
                          className={`h-full ${b.color} rounded-full`}
                          style={{ width: `${b.v}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mt-6 pt-4 border-t border-slate-200/60 grid grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <div className="text-slate-500">Best page</div>
                    <div className="font-mono text-slate-800 mt-0.5 truncate">
                      /domains
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Worst page</div>
                    <div className="font-mono text-slate-800 mt-0.5 truncate">
                      /about/excellence
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Common rule</div>
                    <div className="font-mono text-slate-800 mt-0.5 truncate">
                      color-contrast
                    </div>
                  </div>
                </div>
              </div>

              <div className="col-span-5 grid grid-cols-2 gap-4">
                {[
                  { l: "Critical", v: 0, tone: "bg-emerald-500/10 text-emerald-700 border-emerald-500/30" },
                  { l: "Serious", v: 3, tone: "bg-rose-500/10 text-rose-700 border-rose-500/30" },
                  { l: "Moderate", v: 7, tone: "bg-amber-500/10 text-amber-700 border-amber-500/30" },
                  { l: "Minor", v: 3, tone: "bg-slate-500/10 text-slate-700 border-slate-500/30" },
                ].map((s) => (
                  <div
                    key={s.l}
                    className={`p-5 rounded-2xl border ${s.tone} backdrop-blur`}
                  >
                    <div className="text-[11px] uppercase tracking-wider opacity-70">
                      {s.l}
                    </div>
                    <div className="text-[34px] font-semibold tracking-tight mt-1">
                      {s.v}
                    </div>
                    <div className="text-[11px] opacity-70 mt-1">
                      WCAG impact
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 06 — RUNS HISTORY */}
        <section className="px-10 py-8">
          <div className="flex items-center justify-between mb-5">
            <h2 className="text-[22px] font-semibold tracking-tight">
              Runs history
            </h2>
            <div className="flex items-center gap-2 text-[12px]">
              <button className="px-3 py-1.5 rounded-full bg-white/70 border border-slate-200/60 text-slate-600">
                All products
              </button>
              <button className="px-3 py-1.5 rounded-full bg-white/70 border border-slate-200/60 text-slate-600">
                Last 7 days
              </button>
            </div>
          </div>

          <div className="grid grid-cols-4 gap-4 mb-5">
            {[
              { l: "Total runs", v: "47", sub: "all products" },
              { l: "Running", v: "1", sub: "reqdsgn · live" },
              { l: "Succeeded", v: "42", sub: "89% success" },
              { l: "Failed", v: "4", sub: "8.5% · review" },
            ].map((s, i) => (
              <div key={s.l} className={`${glass} p-5`}>
                <div className="flex items-center justify-between">
                  <div className="text-[11px] uppercase tracking-wider text-slate-500">
                    {s.l}
                  </div>
                  {i === 1 && (
                    <span className="w-1.5 h-1.5 rounded-full bg-[#007AFF] animate-pulse" />
                  )}
                </div>
                <div className="text-[32px] font-semibold tracking-tight mt-1">
                  {s.v}
                </div>
                <div className="text-[12px] text-slate-500">{s.sub}</div>
              </div>
            ))}
          </div>

          <div className={`${glass} overflow-hidden`}>
            <table className="w-full text-[13px]">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200/60">
                  <th className="px-6 py-3.5 font-medium">Run ID</th>
                  <th className="px-6 py-3.5 font-medium">Product</th>
                  <th className="px-6 py-3.5 font-medium">Status</th>
                  <th className="px-6 py-3.5 font-medium">Started</th>
                  <th className="px-6 py-3.5 font-medium">Duration</th>
                  <th className="px-6 py-3.5 font-medium">Initiator</th>
                  <th className="px-6 py-3.5"></th>
                </tr>
              </thead>
              <tbody className="text-slate-700">
                {[
                  ["run_01HXZ4F7K2QY3", "reqdsgn", "running", "12:03:58", "—", "mira.chen"],
                  ["run_01HXZ3M0BQ9F1", "accessibility", "succeeded", "11:48:02", "1m 48s", "auto · cron"],
                  ["run_01HXZ2YP7B0KQ", "prregression", "succeeded", "11:21:44", "2m 11s", "ravi.k"],
                  ["run_01HXZ1H4N3WR7", "reqdsgn", "succeeded", "10:55:09", "3m 02s", "mira.chen"],
                  ["run_01HXZ0A8VBN4M", "prregression", "failed", "10:12:33", "0m 41s", "github · webhook"],
                  ["run_01HXYZD2KQ8YH", "accessibility", "succeeded", "09:30:18", "1m 22s", "auto · cron"],
                  ["run_01HXYY1F6T0PX", "reqdsgn", "succeeded", "08:14:55", "2m 47s", "anil.s"],
                  ["run_01HXYX9C4M1RT", "prregression", "succeeded", "07:02:11", "1m 58s", "github · webhook"],
                ].map((r) => (
                  <tr
                    key={r[0]}
                    className="border-b border-slate-100/80 last:border-0 hover:bg-white/40 transition"
                  >
                    <td className="px-6 py-3.5 font-mono text-[12px] text-slate-900">
                      {r[0]}
                    </td>
                    <td className="px-6 py-3.5">
                      {r[1] === "reqdsgn" && (
                        <span className="inline-flex items-center gap-1.5">
                          <FileText className="w-3.5 h-3.5 text-violet-500" />
                          reqdsgn
                        </span>
                      )}
                      {r[1] === "accessibility" && (
                        <span className="inline-flex items-center gap-1.5">
                          <Eye className="w-3.5 h-3.5 text-cyan-500" />
                          accessibility
                        </span>
                      )}
                      {r[1] === "prregression" && (
                        <span className="inline-flex items-center gap-1.5">
                          <GitBranch className="w-3.5 h-3.5 text-rose-500" />
                          prregression
                        </span>
                      )}
                    </td>
                    <td className="px-6 py-3.5">
                      {r[2] === "running" && (
                        <Pill tone="blue">
                          <Loader2 className="w-3 h-3 animate-spin" /> running
                        </Pill>
                      )}
                      {r[2] === "succeeded" && (
                        <Pill tone="green">
                          <CheckCircle2 className="w-3 h-3" /> succeeded
                        </Pill>
                      )}
                      {r[2] === "failed" && (
                        <Pill tone="red">failed</Pill>
                      )}
                    </td>
                    <td className="px-6 py-3.5 font-mono text-[12px] text-slate-500">
                      Today {r[3]}
                    </td>
                    <td className="px-6 py-3.5 font-mono text-[12px] text-slate-500">
                      {r[4]}
                    </td>
                    <td className="px-6 py-3.5 text-[12px] text-slate-600">
                      {r[5]}
                    </td>
                    <td className="px-6 py-3.5 text-right">
                      <button className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-slate-900/5 hover:bg-slate-900/10 text-[12px] font-medium text-slate-700">
                        Open <ChevronRight className="w-3 h-3" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* 07 — LOGIN */}
        <section className="px-10 py-12">
          <h2 className="text-[22px] font-semibold tracking-tight mb-5">
            Sign-in surface
          </h2>
          <div className={`${glass} grid grid-cols-2 overflow-hidden`}>
            <div className="p-10 flex flex-col justify-center">
              <div className="flex items-center gap-2 mb-8">
                <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#007AFF] to-[#5856D6] flex items-center justify-center shadow-lg">
                  <Sparkles className="w-4 h-4 text-white" />
                </div>
                <div className="text-[16px] font-semibold tracking-tight">
                  Photon<span className="text-slate-400">.AI</span>
                </div>
              </div>
              <h3 className="text-[28px] font-semibold tracking-tight">
                Sign in to console
              </h3>
              <p className="text-[13px] text-slate-500 mt-2">
                Continue to your workspace. SSO and passkeys supported.
              </p>

              <div className="mt-7 space-y-4">
                <div>
                  <label className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                    Email
                  </label>
                  <div className="mt-1.5 flex items-center gap-2 px-4 py-3 rounded-xl bg-white/70 border border-slate-200/70 text-[13.5px]">
                    <Mail className="w-4 h-4 text-slate-400" />
                    mira.chen@acme.com
                  </div>
                </div>
                <div>
                  <label className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                    Password
                  </label>
                  <div className="mt-1.5 flex items-center gap-2 px-4 py-3 rounded-xl bg-white/70 border border-slate-200/70 text-[13.5px]">
                    <Lock className="w-4 h-4 text-slate-400" />
                    ••••••••••••
                  </div>
                </div>
                <button className="w-full mt-2 py-3 rounded-full bg-[#007AFF] text-white text-[14px] font-medium shadow-[0_8px_24px_rgba(0,122,255,0.35)]">
                  Continue
                </button>
                <div className="flex items-center gap-3 text-[11px] text-slate-400">
                  <div className="h-px bg-slate-200 flex-1" />
                  or
                  <div className="h-px bg-slate-200 flex-1" />
                </div>
                <button className="w-full py-3 rounded-full bg-white/70 border border-slate-200/70 text-[13px] font-medium text-slate-700 flex items-center justify-center gap-2">
                  <ShieldCheck className="w-4 h-4" />
                  Continue with Okta SSO
                </button>
              </div>
            </div>

            <div className="relative p-10 bg-gradient-to-br from-blue-500/10 via-violet-500/10 to-cyan-400/10 border-l border-white/40 flex flex-col justify-between overflow-hidden">
              <div className="absolute -top-20 -right-20 w-72 h-72 bg-[#007AFF]/20 rounded-full blur-3xl" />
              <div className="absolute bottom-0 left-10 w-64 h-64 bg-violet-500/20 rounded-full blur-3xl" />

              <div className="relative">
                <Pill tone="blue">PHTN-SCHEMA v20 · PHTN-AGENT v10</Pill>
                <h3 className="text-[34px] font-semibold tracking-tight mt-5 leading-[1.1]">
                  One super-agent.
                  <br />
                  Three products.
                </h3>
                <p className="text-[14px] text-slate-600 mt-3 max-w-sm">
                  Accessibility audits, requirements-to-tests pipelines and PR
                  regression scoring — orchestrated on a single runtime.
                </p>
              </div>

              <div className="relative grid grid-cols-3 gap-3 mt-8">
                {[
                  { l: "Products", v: "3" },
                  { l: "Sub-agents", v: "13" },
                  { l: "Schema", v: "v20" },
                ].map((m) => (
                  <div
                    key={m.l}
                    className={`${glass} p-4 text-center`}
                  >
                    <div className="text-[28px] font-semibold tracking-tight text-[#007AFF]">
                      {m.v}
                    </div>
                    <div className="text-[11px] uppercase tracking-wider text-slate-500 mt-0.5">
                      {m.l}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <footer className="px-10 pb-10 pt-4 flex items-center justify-between text-[11px] text-slate-500">
          <div className="flex items-center gap-2">
            <LayoutGrid className="w-3.5 h-3.5" />
            PHTN.AI Console · Apple variant
          </div>
          <div>© 2025 Photon Systems · us-west-2</div>
        </footer>
      </div>
    </div>
  );
}
