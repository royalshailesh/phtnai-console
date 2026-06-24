import {
  Eye,
  FileText,
  GitBranch,
  Search,
  Command,
  ChevronRight,
  Check,
  Play,
  Circle,
  Loader2,
  Download,
  ArrowRight,
  Inbox,
  Layers,
  Activity,
  Settings,
  Box,
  Zap,
  Workflow,
  ListChecks,
  Plus,
  MoreHorizontal,
  Bell,
} from "lucide-react";

const accent = "#5E6AD2";

function Pill({
  children,
  tone = "default",
}: {
  children: React.ReactNode;
  tone?: "default" | "success" | "running" | "failed" | "pending" | "accent";
}) {
  const tones: Record<string, string> = {
    default: "border-slate-200 bg-white text-slate-600",
    success: "border-emerald-200 bg-emerald-50 text-emerald-700",
    running: "border-indigo-200 bg-indigo-50 text-indigo-700",
    failed: "border-rose-200 bg-rose-50 text-rose-700",
    pending: "border-slate-200 bg-slate-50 text-slate-500",
    accent: "border-indigo-200 bg-indigo-50 text-indigo-700",
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium tracking-tight ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-[20px] items-center justify-center rounded border border-slate-200 bg-white px-1.5 font-mono text-[10px] text-slate-500 shadow-[inset_0_-1px_0_rgba(0,0,0,0.04)]">
      {children}
    </kbd>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div className="mb-3 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">
      {children}
    </div>
  );
}

export function Linear() {
  return (
    <div
      className="min-h-screen bg-white font-sans text-slate-900"
      style={{
        fontFamily:
          "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
        letterSpacing: "-0.01em",
      }}
    >
      {/* 01 — TOP NAV / APP SHELL HEADER */}
      <header className="sticky top-0 z-20 flex h-12 items-center justify-between border-b border-slate-200 bg-white/95 px-6 backdrop-blur">
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2">
            <div
              className="flex h-6 w-6 items-center justify-center rounded-md text-white"
              style={{ backgroundColor: accent }}
            >
              <Zap className="h-3.5 w-3.5" fill="white" />
            </div>
            <span className="text-[13px] font-semibold tracking-tight">
              Photon
            </span>
            <span className="text-[11px] text-slate-400">/</span>
            <span className="text-[12px] text-slate-500">acme-platform</span>
            <ChevronRight className="h-3 w-3 text-slate-300" />
            <span className="text-[12px] font-medium text-slate-700">
              Workflow
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button className="flex items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-[12px] text-slate-500 hover:bg-slate-100">
            <Search className="h-3.5 w-3.5" />
            <span>Search runs, agents…</span>
            <span className="flex items-center gap-0.5 pl-2">
              <Kbd>⌘</Kbd>
              <Kbd>K</Kbd>
            </span>
          </button>
          <button className="flex h-7 w-7 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100">
            <Bell className="h-3.5 w-3.5" />
          </button>
          <div className="ml-1 flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-indigo-400 to-violet-500 text-[11px] font-semibold text-white">
            AR
          </div>
        </div>
      </header>

      <div className="flex">
        {/* SIDEBAR */}
        <aside className="sticky top-12 h-[calc(100vh-3rem)] w-[220px] shrink-0 border-r border-slate-200 bg-slate-50/60 px-3 py-4">
          <div className="mb-4 px-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">
                Workspace
              </span>
              <button className="text-slate-400 hover:text-slate-600">
                <Plus className="h-3 w-3" />
              </button>
            </div>
          </div>
          <nav className="space-y-0.5">
            {[
              { icon: Workflow, label: "Workflow", active: true, kbd: "W" },
              { icon: Activity, label: "Runs", kbd: "R" },
              { icon: Box, label: "Agents", kbd: "A" },
              { icon: Inbox, label: "Inbox", count: 3 },
              { icon: Layers, label: "Projects" },
              { icon: ListChecks, label: "Test Bank" },
              { icon: Settings, label: "Settings", kbd: "," },
            ].map((item) => (
              <button
                key={item.label}
                className={`flex w-full items-center justify-between rounded-md px-2 py-1.5 text-[12.5px] ${
                  item.active
                    ? "bg-white font-medium text-slate-900 shadow-[0_1px_0_rgba(0,0,0,0.02),0_0_0_1px_rgba(15,23,42,0.06)]"
                    : "text-slate-600 hover:bg-white/70 hover:text-slate-900"
                }`}
              >
                <span className="flex items-center gap-2">
                  <item.icon
                    className="h-3.5 w-3.5"
                    style={item.active ? { color: accent } : undefined}
                  />
                  {item.label}
                </span>
                {item.count ? (
                  <span className="rounded bg-slate-200 px-1.5 text-[10px] font-medium text-slate-600">
                    {item.count}
                  </span>
                ) : item.kbd ? (
                  <Kbd>{item.kbd}</Kbd>
                ) : null}
              </button>
            ))}
          </nav>

          <div className="mt-6 px-2">
            <SectionLabel>Products</SectionLabel>
            <div className="space-y-0.5">
              {[
                { icon: Eye, label: "Accessibility", dot: "bg-emerald-400" },
                { icon: FileText, label: "Req → Design", dot: "bg-indigo-500" },
                { icon: GitBranch, label: "PR Regression", dot: "bg-amber-400" },
              ].map((p) => (
                <button
                  key={p.label}
                  className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-[12.5px] text-slate-600 hover:bg-white/70"
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${p.dot}`} />
                  <p.icon className="h-3.5 w-3.5 text-slate-400" />
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-6 rounded-md border border-slate-200 bg-white p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-700">
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: "#10b981" }}
              />
              13 sub-agents online
            </div>
            <div className="mt-1 font-mono text-[10px] text-slate-400">
              PHTN-SCHEMA v20 · AGENT v10
            </div>
          </div>
        </aside>

        {/* MAIN */}
        <main className="flex-1">
          {/* PAGE HEADER */}
          <div className="border-b border-slate-200 bg-white px-10 py-5">
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2 text-[11px] text-slate-400">
                  <span>Workflow</span>
                  <ChevronRight className="h-3 w-3" />
                  <span>New run</span>
                </div>
                <h1 className="mt-1 text-[20px] font-semibold tracking-tight text-slate-900">
                  Agent Orchestration at Scale
                </h1>
                <p className="mt-0.5 text-[12.5px] text-slate-500">
                  One super-agent. Three products. PHTN-SCHEMA v20 · PHTN-AGENT
                  v10
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button className="rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-[12px] text-slate-600 hover:bg-slate-50">
                  Docs
                </button>
                <button
                  className="flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-[12px] font-medium text-white shadow-sm"
                  style={{ backgroundColor: accent }}
                >
                  <Plus className="h-3.5 w-3.5" /> New run
                  <Kbd>
                    <span className="text-white/80">C</span>
                  </Kbd>
                </button>
              </div>
            </div>

            {/* STEP RAIL */}
            <div className="mt-5 flex items-center gap-1 text-[11px]">
              {[
                { n: 1, label: "Product", state: "done" },
                { n: 2, label: "Inputs", state: "current" },
                { n: 3, label: "Run", state: "next" },
                { n: 4, label: "Results", state: "next" },
              ].map((s, i) => (
                <div key={s.n} className="flex items-center gap-1">
                  <div
                    className={`flex items-center gap-1.5 rounded-md border px-2 py-1 ${
                      s.state === "current"
                        ? "border-indigo-200 bg-indigo-50 text-indigo-700"
                        : s.state === "done"
                        ? "border-slate-200 bg-white text-slate-700"
                        : "border-slate-200 bg-slate-50 text-slate-400"
                    }`}
                  >
                    {s.state === "done" ? (
                      <Check className="h-3 w-3 text-emerald-600" />
                    ) : (
                      <span className="font-mono text-[10px]">0{s.n}</span>
                    )}
                    <span className="font-medium">{s.label}</span>
                  </div>
                  {i < 3 && <div className="h-px w-4 bg-slate-200" />}
                </div>
              ))}
            </div>
          </div>

          {/* 02 — PRODUCTS PICKER */}
          <section className="px-10 py-8">
            <SectionLabel>
              Step 1 · Select a product
              <span className="ml-auto font-mono text-[10px] text-slate-400">
                3 products
              </span>
            </SectionLabel>
            <div className="grid grid-cols-3 gap-4">
              {[
                {
                  icon: Eye,
                  name: "Accessibility",
                  tag: "Site-wide WCAG 2.2 audit",
                  agents: 3,
                  schema: "v20",
                  inputs: "seed URL · max_pages · max_depth",
                },
                {
                  icon: FileText,
                  name: "Req → Design → Tests",
                  tag: "6-stage LLM pipeline from a brief",
                  agents: 6,
                  schema: "v20",
                  inputs: "feature_name · feature_brief · repo_url",
                  selected: true,
                },
                {
                  icon: GitBranch,
                  name: "PR Regression Impact",
                  tag: "Score regression risk for any PR",
                  agents: 5,
                  schema: "v20",
                  inputs: "pull-request URL",
                },
              ].map((p) => (
                <div
                  key={p.name}
                  className={`group relative rounded-lg border bg-white p-5 transition ${
                    p.selected
                      ? "border-indigo-300 ring-1 ring-indigo-200"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  {p.selected && (
                    <div className="absolute right-3 top-3">
                      <Pill tone="accent">
                        <Check className="h-2.5 w-2.5" /> Selected
                      </Pill>
                    </div>
                  )}
                  <div
                    className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 bg-slate-50"
                    style={p.selected ? { backgroundColor: accent, borderColor: accent } : undefined}
                  >
                    <p.icon
                      className="h-4 w-4"
                      style={{ color: p.selected ? "white" : "#475569" }}
                    />
                  </div>
                  <h3 className="mt-3 text-[14px] font-semibold tracking-tight text-slate-900">
                    {p.name}
                  </h3>
                  <p className="mt-1 text-[12px] text-slate-500">{p.tag}</p>
                  <div className="mt-4 flex items-center gap-2 text-[11px]">
                    <Pill>{p.agents} sub-agents</Pill>
                    <Pill>
                      <span className="font-mono">SCHEMA {p.schema}</span>
                    </Pill>
                  </div>
                  <div className="mt-3 border-t border-slate-100 pt-3">
                    <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                      Inputs
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-600">
                      {p.inputs}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* 03 — RUN LAUNCHER (reqdsgn) */}
          <section className="border-t border-slate-200 bg-slate-50/60 px-10 py-8">
            <SectionLabel>
              Step 2 · Configure run
              <span className="ml-3 text-slate-400 normal-case tracking-normal">
                Product: <span className="text-slate-600 font-medium">Req → Design → Tests</span>
              </span>
            </SectionLabel>

            <div className="grid grid-cols-3 gap-6">
              <div className="col-span-2 rounded-lg border border-slate-200 bg-white p-6">
                <div className="mb-4 flex items-center gap-2">
                  <span className="text-[11px] font-medium text-slate-500">
                    Presets
                  </span>
                  {[
                    "Reward Redemption",
                    "Two-Factor Enrollment",
                    "Statement PDF Export",
                  ].map((c, i) => (
                    <button
                      key={c}
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] ${
                        i === 0
                          ? "border-indigo-200 bg-indigo-50 text-indigo-700"
                          : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {c}
                    </button>
                  ))}
                </div>

                <div className="space-y-4">
                  <div>
                    <label className="text-[11px] font-medium text-slate-500">
                      Feature name
                    </label>
                    <input
                      defaultValue="reward-redemption"
                      className="mt-1 block w-full rounded-md border border-slate-200 bg-white px-3 py-2 font-mono text-[12.5px] text-slate-800 outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                  <div>
                    <label className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      Repo URL <span className="text-slate-400">(optional)</span>
                    </label>
                    <input
                      defaultValue="https://github.com/acme/payments"
                      className="mt-1 block w-full rounded-md border border-slate-200 bg-white px-3 py-2 font-mono text-[12.5px] text-slate-800 outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-500">
                      Feature brief
                    </label>
                    <textarea
                      rows={6}
                      className="mt-1 block w-full resize-none rounded-md border border-slate-200 bg-white px-3 py-2 text-[12.5px] leading-relaxed text-slate-800 outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100"
                      defaultValue={`Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds.`}
                    />
                    <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400">
                      <span>Markdown supported</span>
                      <span className="font-mono">412 / 8,000 chars</span>
                    </div>
                  </div>
                </div>

                <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4">
                  <div className="text-[11.5px] text-slate-500">
                    Will trigger <span className="font-medium text-slate-700">6 sub-agents</span> via the super-agent orchestrator.
                  </div>
                  <div className="flex items-center gap-2">
                    <button className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-[12px] text-slate-600 hover:bg-slate-50">
                      Save as draft
                    </button>
                    <button
                      className="flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-[12.5px] font-medium text-white shadow-sm"
                      style={{ backgroundColor: accent }}
                    >
                      Run Pipeline <ArrowRight className="h-3.5 w-3.5" />
                      <span className="ml-1 flex items-center gap-0.5">
                        <Kbd>
                          <span className="text-white/80">⌘</span>
                        </Kbd>
                        <Kbd>
                          <span className="text-white/80">↵</span>
                        </Kbd>
                      </span>
                    </button>
                  </div>
                </div>
              </div>

              {/* Right side: pipeline preview */}
              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <div className="flex items-center justify-between">
                  <h4 className="text-[13px] font-semibold tracking-tight">
                    Pipeline
                  </h4>
                  <Pill>6 stages</Pill>
                </div>
                <div className="mt-4 space-y-2">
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
                      className="flex items-center gap-2.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5"
                    >
                      <span className="font-mono text-[10px] text-slate-400">
                        0{i + 1}
                      </span>
                      <span className="font-mono text-[11.5px] text-slate-700">
                        {n}
                      </span>
                    </div>
                  ))}
                </div>
                <div className="mt-4 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                  Outputs: <span className="font-mono text-slate-600">requirements.md</span>, <span className="font-mono text-slate-600">design.md</span>, <span className="font-mono text-slate-600">openapi.json</span>, <span className="font-mono text-slate-600">test-cases.md</span>, <span className="font-mono text-slate-600">plan.jmx</span>, <span className="font-mono text-slate-600">gap_analysis.md</span>
                </div>
              </div>
            </div>
          </section>

          {/* 04 — LIVE RUN CONSOLE */}
          <section className="border-t border-slate-200 bg-white px-10 py-8">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2 text-[11px] text-slate-400">
                  <span className="font-mono">run_01HXZ4F7K2QY3</span>
                  <span>·</span>
                  <span>reqdsgn</span>
                </div>
                <h2 className="mt-0.5 text-[16px] font-semibold tracking-tight">
                  Live Run · reward-redemption
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <Pill tone="running">
                  <Loader2
                    className="h-3 w-3 animate-spin"
                    style={{ color: accent }}
                  />
                  RUNNING
                </Pill>
                <span className="font-mono text-[11px] text-slate-500">
                  elapsed 00:01:47
                </span>
                <button className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[12px] text-slate-600 hover:bg-slate-50">
                  Cancel
                </button>
              </div>
            </div>

            <div className="grid grid-cols-5 gap-4">
              {/* Timeline */}
              <div className="col-span-3 rounded-lg border border-slate-200">
                <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2">
                  <span className="text-[12px] font-medium text-slate-700">
                    Agent Pipeline
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">
                    2 / 6 complete
                  </span>
                </div>
                <div className="divide-y divide-slate-100">
                  {[
                    {
                      n: "code_scanner",
                      state: "done",
                      time: "12:03:58 → 12:04:09",
                      dur: "11s",
                    },
                    {
                      n: "requirements_generator",
                      state: "done",
                      time: "12:04:12 → 12:04:28",
                      dur: "16s",
                    },
                    {
                      n: "design_generator",
                      state: "running",
                      time: "12:04:31 → …",
                      dur: "running",
                    },
                    {
                      n: "testcase_generator",
                      state: "pending",
                      time: "—",
                      dur: "—",
                    },
                    {
                      n: "automation_generator",
                      state: "pending",
                      time: "—",
                      dur: "—",
                    },
                    {
                      n: "gap_analyzer",
                      state: "pending",
                      time: "—",
                      dur: "—",
                    },
                  ].map((node, i) => (
                    <div
                      key={node.n}
                      className="group flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50"
                    >
                      <span className="w-5 font-mono text-[10px] text-slate-400">
                        0{i + 1}
                      </span>
                      <div className="flex h-5 w-5 items-center justify-center">
                        {node.state === "done" && (
                          <div className="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500">
                            <Check className="h-2.5 w-2.5 text-white" />
                          </div>
                        )}
                        {node.state === "running" && (
                          <div
                            className="flex h-4 w-4 items-center justify-center rounded-full"
                            style={{ backgroundColor: accent }}
                          >
                            <Play className="h-2 w-2 fill-white text-white" />
                          </div>
                        )}
                        {node.state === "pending" && (
                          <Circle className="h-3.5 w-3.5 text-slate-300" />
                        )}
                      </div>
                      <span className="flex-1 font-mono text-[12px] text-slate-800">
                        {node.n}
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        {node.time}
                      </span>
                      <span
                        className={`w-14 text-right font-mono text-[11px] ${
                          node.state === "running"
                            ? "text-indigo-600"
                            : "text-slate-500"
                        }`}
                      >
                        {node.dur}
                      </span>
                      <MoreHorizontal className="h-3.5 w-3.5 text-slate-300 opacity-0 group-hover:opacity-100" />
                    </div>
                  ))}
                </div>
              </div>

              {/* Event stream */}
              <div className="col-span-2 rounded-lg border border-slate-200 bg-slate-900 text-slate-200">
                <div className="flex items-center justify-between border-b border-slate-800 px-3 py-2">
                  <span className="text-[11px] font-medium text-slate-300">
                    Event stream
                  </span>
                  <span className="flex items-center gap-1.5 text-[10px] text-emerald-400">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
                    live
                  </span>
                </div>
                <div className="max-h-[280px] overflow-hidden p-3 font-mono text-[11px] leading-relaxed">
                  {[
                    ["12:04:31", "node_started", "design_generator", "info"],
                    ["12:04:30", "llm_call", "gpt-4o · 1,284 tok", "info"],
                    ["12:04:28", "node_succeeded", "requirements_generator", "ok"],
                    ["12:04:25", "artifact_written", "requirements.md (4.1 KB)", "ok"],
                    ["12:04:22", "tool_call", "schema_validator", "info"],
                    ["12:04:18", "llm_call", "gpt-4o · 2,047 tok", "info"],
                    ["12:04:12", "node_started", "requirements_generator", "info"],
                    ["12:04:09", "node_succeeded", "code_scanner", "ok"],
                    ["12:04:04", "tool_call", "repo_indexer", "info"],
                    ["12:03:58", "node_started", "code_scanner", "info"],
                    ["12:03:57", "run_started", "super-agent orchestrator", "info"],
                  ].map(([t, ev, det, level], i) => (
                    <div key={i} className="flex gap-2">
                      <span className="text-slate-500">[{t}]</span>
                      <span
                        className={
                          level === "ok"
                            ? "text-emerald-400"
                            : "text-indigo-300"
                        }
                      >
                        {ev}
                      </span>
                      <span className="truncate text-slate-300">{det}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>

          {/* 05 — RESULTS VIEWER (accessibility) */}
          <section className="border-t border-slate-200 bg-slate-50/60 px-10 py-8">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2 text-[11px] text-slate-400">
                  <span className="font-mono">run_01HXZ3B8M0LP2</span>
                  <span>·</span>
                  <span>accessibility</span>
                </div>
                <h2 className="mt-0.5 text-[16px] font-semibold tracking-tight">
                  Results · <span className="font-mono text-slate-600">https://www.iana.org</span>
                </h2>
              </div>
              <button className="flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-[12px] font-medium text-slate-700 hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" />
                Download bundle (.zip)
              </button>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white">
              <div className="flex items-center gap-4 border-b border-slate-200 px-5">
                {["Dashboard", "Pages", "Report"].map((t, i) => (
                  <button
                    key={t}
                    className={`relative px-1 py-3 text-[12.5px] ${
                      i === 0
                        ? "font-semibold text-slate-900"
                        : "text-slate-500 hover:text-slate-800"
                    }`}
                  >
                    {t}
                    {i === 0 && (
                      <span
                        className="absolute -bottom-px left-0 right-0 h-[2px]"
                        style={{ backgroundColor: accent }}
                      />
                    )}
                  </button>
                ))}
                <span className="ml-auto font-mono text-[10px] text-slate-400">
                  finished 12:01:42 · 47s
                </span>
              </div>

              <div className="grid grid-cols-12 gap-5 p-5">
                {/* Stats */}
                <div className="col-span-4 grid grid-cols-3 gap-3">
                  {[
                    { l: "Pages audited", v: "5" },
                    { l: "Findings", v: "13" },
                    { l: "Avg score", v: "86", suffix: "/100" },
                  ].map((s) => (
                    <div
                      key={s.l}
                      className="rounded-md border border-slate-200 bg-white p-3"
                    >
                      <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                        {s.l}
                      </div>
                      <div className="mt-1 flex items-baseline gap-0.5">
                        <span className="text-[22px] font-semibold tracking-tight text-slate-900">
                          {s.v}
                        </span>
                        {s.suffix && (
                          <span className="text-[11px] text-slate-400">
                            {s.suffix}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                {/* WCAG bars */}
                <div className="col-span-4 rounded-md border border-slate-200 p-4">
                  <div className="mb-2 flex items-center justify-between text-[11px]">
                    <span className="font-medium text-slate-700">
                      WCAG 2.2 pass-rate
                    </span>
                    <span className="font-mono text-slate-400">5 pages</span>
                  </div>
                  <div className="space-y-2.5">
                    {[
                      { l: "Level A", v: 80, color: "#10b981" },
                      { l: "Level AA", v: 100, color: "#10b981" },
                      { l: "Level AAA", v: 50, color: "#f59e0b" },
                    ].map((b) => (
                      <div key={b.l}>
                        <div className="mb-1 flex justify-between text-[11px]">
                          <span className="text-slate-600">{b.l}</span>
                          <span className="font-mono text-slate-700">
                            {b.v}%
                          </span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${b.v}%`,
                              backgroundColor: b.color,
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Severity */}
                <div className="col-span-4 grid grid-cols-2 gap-2">
                  {[
                    { l: "Critical", v: 0, c: "border-slate-200 text-slate-500" },
                    { l: "Serious", v: 3, c: "border-rose-200 text-rose-700 bg-rose-50" },
                    { l: "Moderate", v: 7, c: "border-amber-200 text-amber-700 bg-amber-50" },
                    { l: "Minor", v: 3, c: "border-slate-200 text-slate-700" },
                  ].map((s) => (
                    <div
                      key={s.l}
                      className={`rounded-md border p-3 ${s.c}`}
                    >
                      <div className="text-[10px] font-medium uppercase tracking-wider opacity-70">
                        {s.l}
                      </div>
                      <div className="mt-1 text-[20px] font-semibold tracking-tight">
                        {s.v}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Pages table strip */}
              <div className="border-t border-slate-200 px-5 py-3">
                <div className="text-[11px] font-medium text-slate-500">
                  Top findings
                </div>
                <div className="mt-2 divide-y divide-slate-100 font-mono text-[11.5px]">
                  {[
                    ["serious", "color-contrast", "/about", "4 elements"],
                    ["moderate", "link-name", "/domains", "7 elements"],
                    ["minor", "landmark-unique", "/help", "2 elements"],
                  ].map((r, i) => (
                    <div
                      key={i}
                      className="flex items-center gap-3 py-2 hover:bg-slate-50"
                    >
                      <Pill
                        tone={
                          r[0] === "serious"
                            ? "failed"
                            : r[0] === "moderate"
                            ? "default"
                            : "pending"
                        }
                      >
                        {r[0]}
                      </Pill>
                      <span className="text-slate-800">{r[1]}</span>
                      <span className="text-slate-400">{r[2]}</span>
                      <span className="ml-auto text-slate-500">{r[3]}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>

          {/* 06 — RUNS HISTORY */}
          <section className="border-t border-slate-200 bg-white px-10 py-8">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-[16px] font-semibold tracking-tight">
                Runs
              </h2>
              <div className="flex items-center gap-2 text-[12px]">
                <button className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-slate-600 hover:bg-slate-50">
                  Filter
                </button>
                <button className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-slate-600 hover:bg-slate-50">
                  Last 7 days
                </button>
              </div>
            </div>

            <div className="mb-4 grid grid-cols-4 gap-3">
              {[
                { l: "Total", v: "47", tone: "text-slate-900" },
                { l: "Running", v: "1", tone: "text-indigo-600" },
                { l: "Succeeded", v: "42", tone: "text-emerald-600" },
                { l: "Failed", v: "4", tone: "text-rose-600" },
              ].map((s) => (
                <div
                  key={s.l}
                  className="rounded-md border border-slate-200 bg-white p-3"
                >
                  <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                    {s.l}
                  </div>
                  <div className={`mt-0.5 text-[22px] font-semibold tracking-tight ${s.tone}`}>
                    {s.v}
                  </div>
                </div>
              ))}
            </div>

            <div className="overflow-hidden rounded-lg border border-slate-200">
              <table className="w-full text-[12.5px]">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-left text-[11px] font-medium uppercase tracking-wider text-slate-500">
                    <th className="px-4 py-2.5">Run ID</th>
                    <th className="px-4 py-2.5">Product</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Started</th>
                    <th className="px-4 py-2.5">Duration</th>
                    <th className="px-4 py-2.5 text-right"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {[
                    ["run_01HXZ4F7K2QY3", "reqdsgn", "running", "Today 12:03", "00:01:47"],
                    ["run_01HXZ3B8M0LP2", "accessibility", "succeeded", "Today 11:58", "00:00:47"],
                    ["run_01HXZ2A1J9MN8", "prregression", "succeeded", "Today 11:42", "00:02:11"],
                    ["run_01HXZ1Z9X7TR4", "reqdsgn", "failed", "Today 10:21", "00:00:34"],
                    ["run_01HXZ0Q4V2KW1", "accessibility", "succeeded", "Yesterday 18:09", "00:01:02"],
                    ["run_01HXYZ8N5T3JC9", "prregression", "succeeded", "Yesterday 16:44", "00:01:55"],
                    ["run_01HXYY2L6F4DB7", "reqdsgn", "succeeded", "Yesterday 14:20", "00:02:48"],
                    ["run_01HXYX0K8H2WA5", "accessibility", "succeeded", "Mon 09:11", "00:00:51"],
                  ].map((r, i) => (
                    <tr
                      key={i}
                      className="group hover:bg-slate-50"
                    >
                      <td className="px-4 py-2 font-mono text-[11.5px] text-slate-700">
                        {r[0]}
                      </td>
                      <td className="px-4 py-2 text-slate-700">
                        <span className="inline-flex items-center gap-1.5">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              r[1] === "accessibility"
                                ? "bg-emerald-400"
                                : r[1] === "reqdsgn"
                                ? "bg-indigo-500"
                                : "bg-amber-400"
                            }`}
                          />
                          {r[1]}
                        </span>
                      </td>
                      <td className="px-4 py-2">
                        {r[2] === "running" && (
                          <Pill tone="running">
                            <Loader2
                              className="h-3 w-3 animate-spin"
                              style={{ color: accent }}
                            />
                            running
                          </Pill>
                        )}
                        {r[2] === "succeeded" && (
                          <Pill tone="success">
                            <Check className="h-2.5 w-2.5" />
                            succeeded
                          </Pill>
                        )}
                        {r[2] === "failed" && (
                          <Pill tone="failed">failed</Pill>
                        )}
                      </td>
                      <td className="px-4 py-2 font-mono text-[11.5px] text-slate-500">
                        {r[3]}
                      </td>
                      <td className="px-4 py-2 font-mono text-[11.5px] text-slate-500">
                        {r[4]}
                      </td>
                      <td className="px-4 py-2 text-right">
                        <button className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-600 opacity-0 hover:bg-slate-50 group-hover:opacity-100">
                          Open →
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* 07 — LOGIN PREVIEW */}
          <section className="border-t border-slate-200 bg-slate-50/60 px-10 py-8">
            <SectionLabel>Sign-in preview</SectionLabel>
            <div className="grid grid-cols-2 overflow-hidden rounded-lg border border-slate-200 bg-white">
              {/* Form */}
              <div className="border-r border-slate-200 p-10">
                <div className="flex items-center gap-2">
                  <div
                    className="flex h-7 w-7 items-center justify-center rounded-md text-white"
                    style={{ backgroundColor: accent }}
                  >
                    <Zap className="h-4 w-4" fill="white" />
                  </div>
                  <span className="text-[15px] font-semibold tracking-tight">
                    Photon
                  </span>
                </div>
                <h3 className="mt-8 text-[20px] font-semibold tracking-tight">
                  Sign in to PHTN.AI Console
                </h3>
                <p className="mt-1 text-[12.5px] text-slate-500">
                  Use your work email to continue.
                </p>

                <div className="mt-6 space-y-3">
                  <div>
                    <label className="text-[11px] font-medium text-slate-500">
                      Email
                    </label>
                    <input
                      defaultValue="aria@acme.com"
                      className="mt-1 block w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-[13px] outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                  <div>
                    <label className="flex justify-between text-[11px] font-medium text-slate-500">
                      Password
                      <a className="font-normal text-indigo-600">Forgot?</a>
                    </label>
                    <input
                      type="password"
                      defaultValue="••••••••••"
                      className="mt-1 block w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-[13px] outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                  <button
                    className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-md py-2 text-[13px] font-medium text-white shadow-sm"
                    style={{ backgroundColor: accent }}
                  >
                    Continue <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                  <div className="flex items-center gap-3 py-1 text-[11px] text-slate-400">
                    <div className="h-px flex-1 bg-slate-200" />
                    OR
                    <div className="h-px flex-1 bg-slate-200" />
                  </div>
                  <button className="w-full rounded-md border border-slate-200 bg-white py-2 text-[12.5px] text-slate-700 hover:bg-slate-50">
                    Continue with SSO
                  </button>
                </div>
              </div>

              {/* Hero */}
              <div
                className="relative flex flex-col justify-between p-10"
                style={{
                  background:
                    "linear-gradient(135deg, #f8fafc 0%, #eef2ff 60%, #e0e7ff 100%)",
                }}
              >
                <div>
                  <Pill tone="accent">
                    <span className="font-mono text-[10px]">v20</span> · GA
                  </Pill>
                  <h3 className="mt-4 text-[22px] font-semibold leading-tight tracking-tight text-slate-900">
                    Agent Orchestration <br /> at Scale.
                  </h3>
                  <p className="mt-2 max-w-sm text-[12.5px] text-slate-600">
                    One super-agent. Three products. Built for engineering teams
                    that ship.
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  {[
                    { l: "Products", v: "3" },
                    { l: "Sub-agents", v: "13" },
                    { l: "Schema", v: "v20" },
                  ].map((m) => (
                    <div
                      key={m.l}
                      className="rounded-md border border-white/80 bg-white/70 p-3 backdrop-blur"
                    >
                      <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                        {m.l}
                      </div>
                      <div className="mt-0.5 text-[18px] font-semibold tracking-tight text-slate-900">
                        {m.v}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="mt-4 flex items-center gap-2 font-mono text-[10px] text-slate-500">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  PHTN-SCHEMA v20 · PHTN-AGENT v10 · 13 sub-agents online
                </div>
              </div>
            </div>
          </section>

          <footer className="border-t border-slate-200 px-10 py-6 text-[11px] text-slate-400">
            <div className="flex items-center justify-between">
              <span>© Photon Labs · PHTN.AI Console</span>
              <div className="flex items-center gap-3">
                <span className="flex items-center gap-1">
                  <Command className="h-3 w-3" /> Press <Kbd>?</Kbd> for shortcuts
                </span>
              </div>
            </div>
          </footer>
        </main>
      </div>
    </div>
  );
}
