import {
  Workflow,
  History,
  Bot,
  Settings,
  Search,
  Eye,
  FileText,
  GitBranch,
  Check,
  ChevronRight,
  ArrowRight,
  Sparkles,
  CheckCircle2,
  Loader2,
  Circle,
  Download,
  Play,
  Activity,
  Home,
  BookOpen,
  Users,
  Plus,
  Zap,
  Globe,
  Shield,
  AlertTriangle,
  AlertCircle,
  Info,
  Layers,
  HelpCircle,
} from "lucide-react";

export function Notion() {
  const accent = "#5D7A5F";
  const accentDark = "#4A6249";

  return (
    <div
      className="min-h-screen w-[1280px] font-sans text-[15px] leading-relaxed"
      style={{
        background: "#FAFAF7",
        color: "#2F2E2B",
        fontFamily:
          "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* 01 — TOP NAV / APP SHELL HEADER */}
      <header
        className="sticky top-0 z-20 flex items-center justify-between px-10 h-[60px] border-b"
        style={{ background: "rgba(250,250,247,0.85)", borderColor: "#ECEAE3", backdropFilter: "blur(8px)" }}
      >
        <div className="flex items-center gap-8">
          <div className="flex items-center gap-2.5">
            <div
              className="w-7 h-7 rounded-lg flex items-center justify-center text-white shadow-sm"
              style={{
                background: `linear-gradient(135deg, ${accent}, ${accentDark})`,
                boxShadow: "inset 0 1px 0 rgba(255,255,255,0.25), 0 1px 2px rgba(0,0,0,0.06)",
              }}
            >
              <Sparkles className="w-3.5 h-3.5" strokeWidth={2.5} />
            </div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-[17px] font-semibold tracking-tight text-[#2F2E2B]">Photon</span>
              <span className="text-[11px] uppercase tracking-[0.14em] text-[#8B8A82] font-medium">Console</span>
            </div>
          </div>
          <nav className="flex items-center gap-1 text-[14px]">
            {[
              { label: "Workflow", active: true },
              { label: "Runs" },
              { label: "Agents" },
              { label: "Settings" },
            ].map((item) => (
              <button
                key={item.label}
                className={`px-3 py-1.5 rounded-md transition ${
                  item.active
                    ? "bg-[#F1EFE8] text-[#2F2E2B] font-medium"
                    : "text-[#6B6A63] hover:bg-[#F1EFE8] hover:text-[#2F2E2B]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-[#9C9B92]" />
            <input
              readOnly
              value="Search runs, agents, schemas…"
              className="h-8 w-[280px] rounded-md border bg-white pl-8 pr-12 text-[13px] text-[#6B6A63] focus:outline-none"
              style={{ borderColor: "#E6E4DC" }}
            />
            <span
              className="absolute right-2 top-1/2 -translate-y-1/2 px-1.5 py-0.5 rounded text-[10px] font-medium text-[#8B8A82]"
              style={{ background: "#F1EFE8", border: "1px solid #E6E4DC" }}
            >
              ⌘K
            </span>
          </div>
          <button
            className="h-8 px-3 rounded-md text-[13px] font-medium text-white inline-flex items-center gap-1.5 shadow-sm"
            style={{
              background: `linear-gradient(180deg, ${accent}, ${accentDark})`,
              boxShadow: "inset 0 1px 0 rgba(255,255,255,0.2), 0 1px 2px rgba(74,98,73,0.25)",
            }}
          >
            <Plus className="w-3.5 h-3.5" />
            New Run
          </button>
          <div className="flex items-center gap-2 pl-3 border-l" style={{ borderColor: "#ECEAE3" }}>
            <div
              className="w-7 h-7 rounded-full text-[12px] font-semibold text-white flex items-center justify-center"
              style={{ background: "linear-gradient(135deg, #C97B5E, #A65B40)" }}
            >
              MR
            </div>
            <div className="leading-tight">
              <div className="text-[12px] font-medium text-[#2F2E2B]">Maya R.</div>
              <div className="text-[10.5px] text-[#9C9B92]">Acme Inc · Admin</div>
            </div>
          </div>
        </div>
      </header>

      <div className="flex">
        {/* Sidebar */}
        <aside
          className="w-[224px] shrink-0 border-r px-4 py-6"
          style={{ borderColor: "#ECEAE3", background: "#F7F5EF", minHeight: "calc(100vh - 60px)" }}
        >
          <div className="text-[11px] uppercase tracking-[0.14em] font-semibold text-[#9C9B92] px-2 mb-2">
            Workspace
          </div>
          <nav className="space-y-0.5 mb-7">
            {[
              { icon: Home, label: "Overview" },
              { icon: Workflow, label: "Workflow", active: true },
              { icon: History, label: "Runs", count: "47" },
              { icon: Bot, label: "Agents", count: "13" },
              { icon: Layers, label: "Schemas" },
            ].map((it) => {
              const Icon = it.icon;
              return (
                <button
                  key={it.label}
                  className={`w-full flex items-center gap-2.5 px-2 py-1.5 rounded-md text-[14px] ${
                    it.active
                      ? "bg-white text-[#2F2E2B] font-medium shadow-sm border"
                      : "text-[#5F5E57] hover:bg-[#EFEDE5]"
                  }`}
                  style={it.active ? { borderColor: "#E6E4DC" } : {}}
                >
                  <Icon className="w-4 h-4" strokeWidth={1.75} />
                  <span className="flex-1 text-left">{it.label}</span>
                  {it.count && (
                    <span className="text-[11px] text-[#9C9B92] font-medium">{it.count}</span>
                  )}
                </button>
              );
            })}
          </nav>

          <div className="text-[11px] uppercase tracking-[0.14em] font-semibold text-[#9C9B92] px-2 mb-2">
            Products
          </div>
          <nav className="space-y-0.5 mb-7">
            {[
              { icon: Eye, label: "Accessibility", dot: accent },
              { icon: FileText, label: "Req → Design → Test", dot: "#C97B5E" },
              { icon: GitBranch, label: "PR Regression", dot: "#7A8AB8" },
            ].map((it) => {
              const Icon = it.icon;
              return (
                <button
                  key={it.label}
                  className="w-full flex items-center gap-2.5 px-2 py-1.5 rounded-md text-[13.5px] text-[#5F5E57] hover:bg-[#EFEDE5]"
                >
                  <Icon className="w-4 h-4" strokeWidth={1.75} />
                  <span className="flex-1 text-left truncate">{it.label}</span>
                  <span className="w-1.5 h-1.5 rounded-full" style={{ background: it.dot }} />
                </button>
              );
            })}
          </nav>

          <div className="text-[11px] uppercase tracking-[0.14em] font-semibold text-[#9C9B92] px-2 mb-2">
            Resources
          </div>
          <nav className="space-y-0.5">
            {[
              { icon: BookOpen, label: "Docs" },
              { icon: Users, label: "Team" },
              { icon: HelpCircle, label: "Help & feedback" },
            ].map((it) => {
              const Icon = it.icon;
              return (
                <button
                  key={it.label}
                  className="w-full flex items-center gap-2.5 px-2 py-1.5 rounded-md text-[13.5px] text-[#5F5E57] hover:bg-[#EFEDE5]"
                >
                  <Icon className="w-4 h-4" strokeWidth={1.75} />
                  <span className="text-left">{it.label}</span>
                </button>
              );
            })}
          </nav>

          <div
            className="mt-8 p-3 rounded-xl border"
            style={{ background: "white", borderColor: "#E6E4DC" }}
          >
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#5F5E57] mb-1.5">
              <div className="w-1.5 h-1.5 rounded-full" style={{ background: accent }} />
              13 sub-agents online
            </div>
            <div className="text-[11px] text-[#8B8A82] leading-snug">
              PHTN-SCHEMA v20 · PHTN-AGENT v10
            </div>
          </div>
        </aside>

        <main className="flex-1 px-10 py-10">
          {/* Page intro */}
          <div className="mb-10">
            <div className="flex items-center gap-2 text-[12.5px] text-[#8B8A82] mb-2">
              <span>Workspace</span>
              <ChevronRight className="w-3 h-3" />
              <span>Workflow</span>
              <ChevronRight className="w-3 h-3" />
              <span className="text-[#2F2E2B] font-medium">New run</span>
            </div>
            <h1 className="text-[28px] font-semibold tracking-tight text-[#2F2E2B] leading-tight">
              Start a new run
            </h1>
            <p className="text-[15px] text-[#6B6A63] mt-1.5 max-w-xl">
              One super-agent. Three products. Pick what you want to ship and we'll orchestrate the rest.
            </p>
          </div>

          {/* 02 — PRODUCTS PICKER */}
          <section className="mb-14">
            <div className="flex items-center gap-2 mb-5">
              <div
                className="w-5 h-5 rounded-md text-[11px] font-semibold text-white flex items-center justify-center"
                style={{ background: accent }}
              >
                1
              </div>
              <h2 className="text-[16px] font-semibold text-[#2F2E2B]">Choose a product</h2>
              <span className="text-[13px] text-[#8B8A82]">— Agent Orchestration at Scale</span>
            </div>

            <div className="grid grid-cols-3 gap-4">
              {[
                {
                  icon: Eye,
                  title: "Accessibility",
                  tag: "WCAG 2.2 auditing",
                  desc: "Crawl a site, audit each page, and ship a friendly remediation report.",
                  agents: "3 sub-agents",
                  schema: "PHTN-SCHEMA v20",
                  selected: false,
                },
                {
                  icon: FileText,
                  title: "Req → Design → Test",
                  tag: "Spec, contract, plan",
                  desc: "Turn a feature brief into requirements, design, OpenAPI, tests, and a JMeter plan.",
                  agents: "6 sub-agents",
                  schema: "PHTN-AGENT v10",
                  selected: true,
                },
                {
                  icon: GitBranch,
                  title: "PR Regression Impact",
                  tag: "Risk scoring",
                  desc: "Score a pull request for regression risk across the code & feature graph.",
                  agents: "5 sub-agents",
                  schema: "PHTN-SCHEMA v20",
                  selected: false,
                },
              ].map((p) => {
                const Icon = p.icon;
                return (
                  <div
                    key={p.title}
                    className="relative rounded-xl border p-5 transition"
                    style={{
                      background: "white",
                      borderColor: p.selected ? accent : "#E6E4DC",
                      boxShadow: p.selected
                        ? `0 0 0 3px ${accent}1A, 0 1px 2px rgba(0,0,0,0.04)`
                        : "0 1px 2px rgba(0,0,0,0.04)",
                    }}
                  >
                    {p.selected && (
                      <div
                        className="absolute top-3 right-3 w-5 h-5 rounded-full flex items-center justify-center text-white"
                        style={{ background: accent }}
                      >
                        <Check className="w-3 h-3" strokeWidth={3} />
                      </div>
                    )}
                    <div
                      className="w-10 h-10 rounded-lg flex items-center justify-center mb-4"
                      style={{
                        background: p.selected ? `${accent}15` : "#F4F2EB",
                        color: p.selected ? accentDark : "#5F5E57",
                      }}
                    >
                      <Icon className="w-5 h-5" strokeWidth={1.75} />
                    </div>
                    <div className="text-[15.5px] font-semibold text-[#2F2E2B] mb-0.5">{p.title}</div>
                    <div className="text-[12px] text-[#8B8A82] font-medium mb-2.5">{p.tag}</div>
                    <p className="text-[13.5px] text-[#5F5E57] leading-relaxed mb-4">{p.desc}</p>
                    <div className="flex items-center justify-between pt-3 border-t" style={{ borderColor: "#F1EFE8" }}>
                      <span className="text-[12px] text-[#6B6A63] font-medium">{p.agents}</span>
                      <span className="text-[11px] text-[#9C9B92] font-mono">{p.schema}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* 03 — RUN LAUNCHER */}
          <section className="mb-14">
            <div className="flex items-center gap-2 mb-5">
              <div
                className="w-5 h-5 rounded-md text-[11px] font-semibold text-white flex items-center justify-center"
                style={{ background: accent }}
              >
                2
              </div>
              <h2 className="text-[16px] font-semibold text-[#2F2E2B]">Describe your feature</h2>
              <span className="text-[13px] text-[#8B8A82]">— we'll do the heavy lifting</span>
            </div>

            <div
              className="rounded-xl border p-7"
              style={{
                background: "white",
                borderColor: "#E6E4DC",
                boxShadow: "0 1px 2px rgba(0,0,0,0.04)",
              }}
            >
              {/* Preset chips */}
              <div className="mb-5">
                <div className="text-[12px] text-[#8B8A82] mb-2 font-medium">Try a sample brief</div>
                <div className="flex flex-wrap gap-2">
                  {[
                    { label: "Reward Redemption", active: true },
                    { label: "Two-Factor Enrollment" },
                    { label: "Statement PDF Export" },
                  ].map((c) => (
                    <button
                      key={c.label}
                      className={`px-3 py-1.5 rounded-full text-[13px] border transition ${
                        c.active
                          ? "text-[#2F2E2B] font-medium"
                          : "text-[#6B6A63] hover:bg-[#F7F5EF]"
                      }`}
                      style={{
                        background: c.active ? `${accent}12` : "white",
                        borderColor: c.active ? `${accent}55` : "#E6E4DC",
                      }}
                    >
                      <Sparkles className="w-3 h-3 inline mr-1.5 -mt-0.5" />
                      {c.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-5 mb-5">
                <div>
                  <label className="block text-[12.5px] font-medium text-[#5F5E57] mb-1.5">
                    Feature name
                  </label>
                  <input
                    readOnly
                    value="redeem-reward"
                    className="w-full h-10 rounded-lg border bg-white px-3 text-[14px] text-[#2F2E2B] font-mono focus:outline-none"
                    style={{ borderColor: "#E6E4DC" }}
                  />
                  <div className="text-[11.5px] text-[#9C9B92] mt-1">
                    Used as the slug for output artifacts.
                  </div>
                </div>
                <div>
                  <label className="block text-[12.5px] font-medium text-[#5F5E57] mb-1.5">
                    Repo URL <span className="text-[#9C9B92] font-normal">· optional</span>
                  </label>
                  <input
                    readOnly
                    value="https://github.com/acme/payments"
                    className="w-full h-10 rounded-lg border bg-white px-3 text-[14px] text-[#2F2E2B] focus:outline-none"
                    style={{ borderColor: "#E6E4DC" }}
                  />
                  <div className="text-[11.5px] text-[#9C9B92] mt-1">
                    Code-scanner reads this for context.
                  </div>
                </div>
              </div>

              <div className="mb-5">
                <label className="block text-[12.5px] font-medium text-[#5F5E57] mb-1.5">
                  Feature brief
                </label>
                <textarea
                  readOnly
                  rows={5}
                  className="w-full rounded-lg border bg-white p-3 text-[14px] text-[#2F2E2B] leading-relaxed resize-none focus:outline-none"
                  style={{ borderColor: "#E6E4DC" }}
                  value="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
                />
              </div>

              <div className="flex items-center justify-between pt-3 border-t" style={{ borderColor: "#F1EFE8" }}>
                <div className="text-[13px] text-[#6B6A63] flex items-center gap-2">
                  <Zap className="w-3.5 h-3.5" style={{ color: accent }} />
                  Will trigger <span className="font-semibold text-[#2F2E2B]">6 sub-agents</span> via the super-agent orchestrator.
                </div>
                <button
                  className="inline-flex items-center gap-2 h-11 px-5 rounded-lg text-white text-[14px] font-medium shadow"
                  style={{
                    background: `linear-gradient(180deg, ${accent}, ${accentDark})`,
                    boxShadow: "inset 0 1px 0 rgba(255,255,255,0.22), 0 2px 6px rgba(74,98,73,0.28)",
                  }}
                >
                  Run Pipeline
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </section>

          {/* 04 — LIVE RUN CONSOLE */}
          <section className="mb-14">
            <div className="flex items-center justify-between mb-5">
              <div>
                <div className="flex items-center gap-3 mb-1">
                  <h2 className="text-[18px] font-semibold text-[#2F2E2B]">Live run · redeem-reward</h2>
                  <span
                    className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wider"
                    style={{ background: "#FEF6E1", color: "#A07014", border: "1px solid #F0DEA8" }}
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-[#D8A734] animate-pulse" />
                    Running
                  </span>
                </div>
                <div className="text-[13px] text-[#8B8A82] font-mono">
                  run_01HXZ4F7K2QY3 · started 12:04:01 · elapsed 0m 42s
                </div>
              </div>
              <div className="flex gap-2">
                <button
                  className="h-9 px-3 rounded-md text-[13px] border text-[#5F5E57] bg-white"
                  style={{ borderColor: "#E6E4DC" }}
                >
                  View JSON
                </button>
                <button
                  className="h-9 px-3 rounded-md text-[13px] border text-[#A04545] bg-white"
                  style={{ borderColor: "#F0CCCC" }}
                >
                  Cancel run
                </button>
              </div>
            </div>

            <div className="grid grid-cols-5 gap-4">
              {/* Pipeline timeline */}
              <div
                className="col-span-3 rounded-xl border p-6"
                style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
              >
                <div className="flex items-center justify-between mb-5">
                  <h3 className="text-[14px] font-semibold text-[#2F2E2B]">Pipeline · reqdsgn</h3>
                  <div className="text-[12px] text-[#8B8A82]">2 of 6 complete</div>
                </div>
                <div className="relative">
                  {[
                    { name: "code_scanner", status: "done", ms: "1.4s", desc: "Parsed 287 files, indexed 42 endpoints." },
                    { name: "requirements_generator", status: "done", ms: "8.2s", desc: "Drafted 14 functional and 6 non-functional requirements." },
                    { name: "design_generator", status: "running", ms: "running…", desc: "Composing OpenAPI 3.1 schema and sequence diagram." },
                    { name: "testcase_generator", status: "pending", ms: "—", desc: "Will derive Gherkin scenarios from requirements." },
                    { name: "automation_generator", status: "pending", ms: "—", desc: "Will produce a JMeter test plan." },
                    { name: "gap_analyzer", status: "pending", ms: "—", desc: "Cross-checks artifacts for missing coverage." },
                  ].map((n, i, arr) => {
                    const isDone = n.status === "done";
                    const isRunning = n.status === "running";
                    return (
                      <div key={n.name} className="flex gap-4 pb-4 last:pb-0">
                        <div className="flex flex-col items-center">
                          <div
                            className="w-7 h-7 rounded-full flex items-center justify-center shrink-0 border-2"
                            style={{
                              background: isDone ? accent : isRunning ? "white" : "white",
                              borderColor: isDone ? accent : isRunning ? accent : "#E6E4DC",
                              color: isDone ? "white" : isRunning ? accent : "#C7C5BD",
                            }}
                          >
                            {isDone ? (
                              <Check className="w-3.5 h-3.5" strokeWidth={3} />
                            ) : isRunning ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" strokeWidth={2.5} />
                            ) : (
                              <Circle className="w-2 h-2 fill-current" />
                            )}
                          </div>
                          {i < arr.length - 1 && (
                            <div
                              className="w-px flex-1 mt-1"
                              style={{ background: isDone ? accent : "#ECEAE3" }}
                            />
                          )}
                        </div>
                        <div className="flex-1 pb-2">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span
                                className={`text-[14px] font-mono ${
                                  isDone || isRunning ? "text-[#2F2E2B]" : "text-[#9C9B92]"
                                }`}
                              >
                                {n.name}
                              </span>
                              {isRunning && (
                                <span
                                  className="text-[10px] uppercase tracking-wider font-semibold px-1.5 py-0.5 rounded"
                                  style={{ background: `${accent}15`, color: accentDark }}
                                >
                                  Running
                                </span>
                              )}
                            </div>
                            <span className="text-[12px] font-mono text-[#9C9B92]">{n.ms}</span>
                          </div>
                          <div className="text-[12.5px] text-[#6B6A63] mt-0.5">{n.desc}</div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Event stream */}
              <div
                className="col-span-2 rounded-xl border overflow-hidden"
                style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
              >
                <div
                  className="flex items-center justify-between px-4 py-3 border-b"
                  style={{ borderColor: "#ECEAE3", background: "#F7F5EF" }}
                >
                  <div className="flex items-center gap-2 text-[13px] font-semibold text-[#2F2E2B]">
                    <Activity className="w-3.5 h-3.5" style={{ color: accent }} />
                    Event stream
                  </div>
                  <span className="text-[11px] text-[#8B8A82] flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#5D7A5F] animate-pulse" />
                    live
                  </span>
                </div>
                <div className="p-3 space-y-1 font-mono text-[11.5px] leading-relaxed">
                  {[
                    { t: "12:04:42", e: "token_chunk", n: "design_generator", c: "#8B8A82" },
                    { t: "12:04:38", e: "tool_call", n: "openapi.lint", c: "#7A8AB8" },
                    { t: "12:04:31", e: "node_started", n: "design_generator", c: accentDark },
                    { t: "12:04:28", e: "node_succeeded", n: "requirements_generator", c: accentDark },
                    { t: "12:04:26", e: "guardrail_pass", n: "pii.redact", c: "#7A8AB8" },
                    { t: "12:04:21", e: "llm_completed", n: "gpt-4o · 1842 tok", c: "#8B8A82" },
                    { t: "12:04:12", e: "node_started", n: "requirements_generator", c: accentDark },
                    { t: "12:04:09", e: "node_succeeded", n: "code_scanner", c: accentDark },
                    { t: "12:04:05", e: "node_started", n: "code_scanner", c: accentDark },
                    { t: "12:04:01", e: "run_created", n: "super_agent.reqdsgn", c: "#C97B5E" },
                  ].map((ev, i) => (
                    <div key={i} className="flex gap-2">
                      <span className="text-[#B5B3AA]">[{ev.t}]</span>
                      <span style={{ color: ev.c }} className="font-semibold">
                        {ev.e}
                      </span>
                      <span className="text-[#5F5E57] truncate">{ev.n}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>

          {/* 05 — RESULTS VIEWER — ACCESSIBILITY */}
          <section className="mb-14">
            <div className="flex items-end justify-between mb-5">
              <div>
                <h2 className="text-[18px] font-semibold text-[#2F2E2B] mb-1">
                  Accessibility report · iana.org
                </h2>
                <div className="text-[13px] text-[#8B8A82] font-mono">
                  run_01HXZ3R9T6BK1 · https://www.iana.org · finished 11:48:22 · 1m 04s
                </div>
              </div>
              <button
                className="inline-flex items-center gap-2 h-9 px-3.5 rounded-md text-[13px] font-medium text-white"
                style={{
                  background: `linear-gradient(180deg, ${accent}, ${accentDark})`,
                  boxShadow: "inset 0 1px 0 rgba(255,255,255,0.2), 0 1px 2px rgba(74,98,73,0.25)",
                }}
              >
                <Download className="w-3.5 h-3.5" />
                Download bundle (.zip)
              </button>
            </div>

            {/* Tabs */}
            <div className="flex items-center gap-1 border-b mb-6" style={{ borderColor: "#ECEAE3" }}>
              {[
                { label: "Dashboard", active: true },
                { label: "Pages" },
                { label: "Report" },
              ].map((t) => (
                <button
                  key={t.label}
                  className={`px-4 py-2.5 text-[13.5px] -mb-px border-b-2 ${
                    t.active
                      ? "font-semibold text-[#2F2E2B]"
                      : "text-[#8B8A82] border-transparent hover:text-[#2F2E2B]"
                  }`}
                  style={t.active ? { borderColor: accent } : {}}
                >
                  {t.label}
                </button>
              ))}
              <div className="ml-auto text-[12px] text-[#9C9B92] pb-2.5">
                Audited with axe-core 4.10 · WCAG 2.2
              </div>
            </div>

            {/* Stat row */}
            <div className="grid grid-cols-3 gap-4 mb-6">
              {[
                { label: "Pages audited", val: "5", sub: "1 seed · depth 2" },
                { label: "Findings", val: "13", sub: "across 5 pages" },
                { label: "Average score", val: "86", suffix: "/100", sub: "▲ 4 from last run" },
              ].map((s) => (
                <div
                  key={s.label}
                  className="rounded-xl border p-5"
                  style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
                >
                  <div className="text-[12px] uppercase tracking-wider text-[#8B8A82] font-medium mb-2">
                    {s.label}
                  </div>
                  <div className="flex items-baseline gap-1">
                    <span className="text-[32px] font-semibold text-[#2F2E2B] tracking-tight">
                      {s.val}
                    </span>
                    {s.suffix && (
                      <span className="text-[16px] text-[#9C9B92] font-medium">{s.suffix}</span>
                    )}
                  </div>
                  <div className="text-[12.5px] text-[#6B6A63] mt-1">{s.sub}</div>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-5 gap-4">
              {/* WCAG bars */}
              <div
                className="col-span-3 rounded-xl border p-6"
                style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
              >
                <div className="flex items-center gap-2 mb-1">
                  <Shield className="w-4 h-4" style={{ color: accent }} />
                  <h3 className="text-[14px] font-semibold text-[#2F2E2B]">WCAG 2.2 pass rate</h3>
                </div>
                <p className="text-[12.5px] text-[#8B8A82] mb-5">
                  Percentage of applicable criteria passing across all audited pages.
                </p>
                <div className="space-y-5">
                  {[
                    { level: "Level A", pct: 80, hint: "Foundational — must pass", color: accent },
                    { level: "Level AA", pct: 100, hint: "Industry baseline — looking great 🎉", color: accent },
                    { level: "Level AAA", pct: 50, hint: "Aspirational — opportunities here", color: accent },
                  ].map((b) => (
                    <div key={b.level}>
                      <div className="flex items-baseline justify-between mb-2">
                        <div className="flex items-baseline gap-2">
                          <span className="text-[13.5px] font-semibold text-[#2F2E2B]">{b.level}</span>
                          <span className="text-[12px] text-[#8B8A82]">{b.hint}</span>
                        </div>
                        <span className="text-[14px] font-semibold text-[#2F2E2B] font-mono">{b.pct}%</span>
                      </div>
                      <div className="h-2 rounded-full overflow-hidden" style={{ background: "#F1EFE8" }}>
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${b.pct}%`,
                            background: `linear-gradient(90deg, ${b.color}AA, ${b.color})`,
                            boxShadow: "inset 0 1px 0 rgba(255,255,255,0.3)",
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Severity tiles */}
              <div
                className="col-span-2 rounded-xl border p-6"
                style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
              >
                <h3 className="text-[14px] font-semibold text-[#2F2E2B] mb-1">Findings by severity</h3>
                <p className="text-[12.5px] text-[#8B8A82] mb-4">13 issues across 5 pages.</p>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { label: "Critical", val: 0, color: "#A04545", bg: "#FCF1F1", icon: AlertCircle },
                    { label: "Serious", val: 3, color: "#B36A2A", bg: "#FBF1E5", icon: AlertTriangle },
                    { label: "Moderate", val: 7, color: "#A07014", bg: "#FEF6E1", icon: AlertTriangle },
                    { label: "Minor", val: 3, color: "#5F7E5F", bg: "#EFF4EF", icon: Info },
                  ].map((s) => {
                    const Icon = s.icon;
                    return (
                      <div
                        key={s.label}
                        className="rounded-lg border p-3"
                        style={{ background: s.bg, borderColor: `${s.color}22` }}
                      >
                        <div className="flex items-center gap-1.5 mb-1.5">
                          <Icon className="w-3.5 h-3.5" style={{ color: s.color }} />
                          <span className="text-[12px] font-semibold" style={{ color: s.color }}>
                            {s.label}
                          </span>
                        </div>
                        <div className="text-[22px] font-semibold" style={{ color: s.color }}>
                          {s.val}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </section>

          {/* 06 — RUNS HISTORY */}
          <section className="mb-14">
            <div className="flex items-end justify-between mb-5">
              <div>
                <h2 className="text-[18px] font-semibold text-[#2F2E2B] mb-1">Runs</h2>
                <p className="text-[13px] text-[#8B8A82]">
                  Everything you've shipped through the super-agent.
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  className="h-9 px-3 rounded-md text-[13px] border bg-white text-[#5F5E57]"
                  style={{ borderColor: "#E6E4DC" }}
                >
                  Filter
                </button>
                <button
                  className="h-9 px-3 rounded-md text-[13px] border bg-white text-[#5F5E57]"
                  style={{ borderColor: "#E6E4DC" }}
                >
                  Export CSV
                </button>
              </div>
            </div>

            <div className="grid grid-cols-4 gap-4 mb-5">
              {[
                { label: "Total runs", val: "47", color: "#2F2E2B" },
                { label: "Running", val: "1", color: "#A07014", dot: true },
                { label: "Succeeded", val: "42", color: accentDark },
                { label: "Failed", val: "4", color: "#A04545" },
              ].map((s) => (
                <div
                  key={s.label}
                  className="rounded-xl border p-4"
                  style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
                >
                  <div className="text-[12px] uppercase tracking-wider text-[#8B8A82] font-medium mb-1.5 flex items-center gap-1.5">
                    {s.dot && <span className="w-1.5 h-1.5 rounded-full bg-[#D8A734] animate-pulse" />}
                    {s.label}
                  </div>
                  <div className="text-[26px] font-semibold tracking-tight" style={{ color: s.color }}>
                    {s.val}
                  </div>
                </div>
              ))}
            </div>

            <div
              className="rounded-xl border overflow-hidden"
              style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
            >
              <table className="w-full text-[13.5px]">
                <thead>
                  <tr
                    className="text-left text-[11.5px] uppercase tracking-wider text-[#8B8A82] font-semibold"
                    style={{ background: "#F7F5EF" }}
                  >
                    <th className="px-5 py-2.5 font-semibold">Run ID</th>
                    <th className="px-5 py-2.5 font-semibold">Product</th>
                    <th className="px-5 py-2.5 font-semibold">Status</th>
                    <th className="px-5 py-2.5 font-semibold">Input</th>
                    <th className="px-5 py-2.5 font-semibold">Started</th>
                    <th className="px-5 py-2.5 font-semibold">Duration</th>
                    <th className="px-5 py-2.5 font-semibold w-px"></th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { id: "run_01HXZ4F7K2QY3", prod: "Req → Design → Test", pIcon: FileText, pColor: "#C97B5E", status: "running", input: "redeem-reward", time: "12:04:01", dur: "0m 42s" },
                    { id: "run_01HXZ3R9T6BK1", prod: "Accessibility", pIcon: Eye, pColor: accent, status: "succeeded", input: "https://www.iana.org", time: "11:47:18", dur: "1m 04s" },
                    { id: "run_01HXZ2X1MQDH8", prod: "PR Regression", pIcon: GitBranch, pColor: "#7A8AB8", status: "succeeded", input: "github.com/acme/payments/pull/482", time: "10:22:55", dur: "2m 18s" },
                    { id: "run_01HXZ1V4G9JN5", prod: "Req → Design → Test", pIcon: FileText, pColor: "#C97B5E", status: "succeeded", input: "two-factor-enroll", time: "Yesterday · 17:09", dur: "1m 51s" },
                    { id: "run_01HXZ0P3F2WD7", prod: "Accessibility", pIcon: Eye, pColor: accent, status: "failed", input: "https://staging.acme.dev", time: "Yesterday · 14:33", dur: "0m 18s" },
                    { id: "run_01HXYZ9K1NS4Q", prod: "PR Regression", pIcon: GitBranch, pColor: "#7A8AB8", status: "succeeded", input: "github.com/acme/payments/pull/479", time: "Yesterday · 11:07", dur: "1m 47s" },
                    { id: "run_01HXYY7H5C8RV", prod: "Req → Design → Test", pIcon: FileText, pColor: "#C97B5E", status: "succeeded", input: "statement-pdf-export", time: "Mon · 16:42", dur: "2m 03s" },
                    { id: "run_01HXYX2D6B9PM", prod: "Accessibility", pIcon: Eye, pColor: accent, status: "succeeded", input: "https://www.iana.org", time: "Mon · 09:12", dur: "0m 58s" },
                  ].map((r) => {
                    const Icon = r.pIcon;
                    const statusStyles: Record<string, { bg: string; color: string; border: string; label: string }> = {
                      running: { bg: "#FEF6E1", color: "#A07014", border: "#F0DEA8", label: "Running" },
                      succeeded: { bg: "#EFF4EF", color: accentDark, border: "#D2DCC8", label: "Succeeded" },
                      failed: { bg: "#FCF1F1", color: "#A04545", border: "#F0CCCC", label: "Failed" },
                    };
                    const st = statusStyles[r.status];
                    return (
                      <tr
                        key={r.id}
                        className="border-t hover:bg-[#FAFAF7] transition"
                        style={{ borderColor: "#F1EFE8" }}
                      >
                        <td className="px-5 py-3 font-mono text-[12.5px] text-[#2F2E2B]">{r.id}</td>
                        <td className="px-5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-[#5F5E57]">
                            <Icon className="w-3.5 h-3.5" style={{ color: r.pColor }} />
                            {r.prod}
                          </span>
                        </td>
                        <td className="px-5 py-3">
                          <span
                            className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11.5px] font-medium border"
                            style={{ background: st.bg, color: st.color, borderColor: st.border }}
                          >
                            {r.status === "running" && (
                              <span className="w-1.5 h-1.5 rounded-full bg-[#D8A734] animate-pulse" />
                            )}
                            {r.status === "succeeded" && <Check className="w-2.5 h-2.5" strokeWidth={3} />}
                            {r.status === "failed" && <AlertCircle className="w-2.5 h-2.5" />}
                            {st.label}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-[12.5px] text-[#6B6A63] font-mono truncate max-w-[220px]">
                          {r.input}
                        </td>
                        <td className="px-5 py-3 text-[#6B6A63]">{r.time}</td>
                        <td className="px-5 py-3 text-[#6B6A63] font-mono text-[12.5px]">{r.dur}</td>
                        <td className="px-5 py-3 text-right">
                          <button
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[12.5px] font-medium border bg-white text-[#5F5E57] hover:bg-[#F7F5EF]"
                            style={{ borderColor: "#E6E4DC" }}
                          >
                            Open
                            <ChevronRight className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div
                className="flex items-center justify-between px-5 py-3 border-t text-[12.5px] text-[#8B8A82]"
                style={{ borderColor: "#F1EFE8", background: "#FAFAF7" }}
              >
                <span>Showing 8 of 47 runs</span>
                <div className="flex gap-1.5">
                  <button className="px-2 py-1 rounded border bg-white" style={{ borderColor: "#E6E4DC" }}>Prev</button>
                  <button className="px-2 py-1 rounded border bg-white" style={{ borderColor: "#E6E4DC" }}>Next</button>
                </div>
              </div>
            </div>
          </section>

          {/* 07 — LOGIN PREVIEW */}
          <section className="mb-10">
            <div className="flex items-end justify-between mb-5">
              <div>
                <h2 className="text-[18px] font-semibold text-[#2F2E2B] mb-1">Sign-in screen</h2>
                <p className="text-[13px] text-[#8B8A82]">First impression for new operators.</p>
              </div>
              <span className="text-[12px] text-[#9C9B92] font-mono">/auth/login</span>
            </div>

            <div
              className="rounded-xl border overflow-hidden grid grid-cols-2"
              style={{ background: "white", borderColor: "#E6E4DC", boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}
            >
              {/* Sign-in form */}
              <div className="p-10">
                <div className="flex items-center gap-2.5 mb-10">
                  <div
                    className="w-7 h-7 rounded-lg flex items-center justify-center text-white"
                    style={{ background: `linear-gradient(135deg, ${accent}, ${accentDark})` }}
                  >
                    <Sparkles className="w-3.5 h-3.5" strokeWidth={2.5} />
                  </div>
                  <span className="text-[17px] font-semibold tracking-tight">Photon</span>
                </div>
                <h3 className="text-[24px] font-semibold tracking-tight text-[#2F2E2B] mb-1.5">
                  Welcome back
                </h3>
                <p className="text-[14px] text-[#6B6A63] mb-7">
                  Sign in to orchestrate your agents.
                </p>

                <label className="block text-[12.5px] font-medium text-[#5F5E57] mb-1.5">
                  Work email
                </label>
                <input
                  readOnly
                  value="maya.rivera@acme.com"
                  className="w-full h-10 rounded-lg border bg-white px-3 text-[14px] text-[#2F2E2B] mb-4"
                  style={{ borderColor: "#E6E4DC" }}
                />
                <div className="flex items-baseline justify-between mb-1.5">
                  <label className="text-[12.5px] font-medium text-[#5F5E57]">Password</label>
                  <a className="text-[12px]" style={{ color: accentDark }}>
                    Forgot?
                  </a>
                </div>
                <input
                  readOnly
                  type="password"
                  value="••••••••••••"
                  className="w-full h-10 rounded-lg border bg-white px-3 text-[14px] text-[#2F2E2B] mb-5"
                  style={{ borderColor: "#E6E4DC" }}
                />

                <button
                  className="w-full h-11 rounded-lg text-white text-[14px] font-medium inline-flex items-center justify-center gap-2"
                  style={{
                    background: `linear-gradient(180deg, ${accent}, ${accentDark})`,
                    boxShadow: "inset 0 1px 0 rgba(255,255,255,0.22), 0 2px 6px rgba(74,98,73,0.28)",
                  }}
                >
                  Sign in <ArrowRight className="w-4 h-4" />
                </button>

                <div className="flex items-center gap-3 my-5">
                  <div className="h-px flex-1" style={{ background: "#ECEAE3" }} />
                  <span className="text-[11.5px] text-[#9C9B92] uppercase tracking-wider">or</span>
                  <div className="h-px flex-1" style={{ background: "#ECEAE3" }} />
                </div>
                <button
                  className="w-full h-10 rounded-lg border bg-white text-[13.5px] font-medium text-[#2F2E2B]"
                  style={{ borderColor: "#E6E4DC" }}
                >
                  Continue with SSO
                </button>

                <p className="text-[12px] text-[#9C9B92] mt-7 text-center">
                  By signing in you agree to the <span className="underline">Acceptable Use Policy</span>.
                </p>
              </div>

              {/* Hero panel */}
              <div
                className="p-10 relative overflow-hidden"
                style={{
                  background:
                    "linear-gradient(135deg, #2F4233 0%, #3F5743 40%, #5D7A5F 100%)",
                  color: "white",
                }}
              >
                <div
                  className="absolute inset-0 opacity-[0.07] pointer-events-none"
                  style={{
                    backgroundImage:
                      "radial-gradient(circle at 20% 20%, white 1px, transparent 1px), radial-gradient(circle at 70% 60%, white 1px, transparent 1px)",
                    backgroundSize: "32px 32px, 48px 48px",
                  }}
                />
                <div className="relative">
                  <div className="text-[11px] uppercase tracking-[0.22em] text-white/60 mb-4">
                    PHTN.AI Console
                  </div>
                  <h3 className="text-[28px] leading-[1.15] font-semibold tracking-tight mb-3">
                    One super-agent.<br />Three products.
                  </h3>
                  <p className="text-[14px] text-white/75 leading-relaxed mb-8 max-w-sm">
                    Accessibility audits, requirements pipelines, and regression risk — all orchestrated from one warm, friendly console.
                  </p>

                  <div className="grid grid-cols-3 gap-2.5 mb-8">
                    {[
                      { label: "Products", val: "3" },
                      { label: "Sub-agents", val: "13" },
                      { label: "Schema", val: "v20" },
                    ].map((m) => (
                      <div
                        key={m.label}
                        className="rounded-lg p-3 backdrop-blur-sm"
                        style={{
                          background: "rgba(255,255,255,0.08)",
                          border: "1px solid rgba(255,255,255,0.14)",
                        }}
                      >
                        <div className="text-[10.5px] uppercase tracking-wider text-white/60 mb-1">
                          {m.label}
                        </div>
                        <div className="text-[22px] font-semibold tracking-tight">{m.val}</div>
                      </div>
                    ))}
                  </div>

                  <div
                    className="rounded-lg p-3.5 text-[12.5px] text-white/85 flex items-start gap-2.5"
                    style={{ background: "rgba(255,255,255,0.08)", border: "1px solid rgba(255,255,255,0.14)" }}
                  >
                    <Globe className="w-4 h-4 mt-0.5 shrink-0" />
                    <div>
                      <div className="font-medium mb-0.5">13 sub-agents online</div>
                      <div className="text-white/60 font-mono text-[11px]">
                        PHTN-SCHEMA v20 · PHTN-AGENT v10
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <footer className="pt-6 pb-12 border-t flex items-center justify-between text-[12px] text-[#9C9B92]" style={{ borderColor: "#ECEAE3" }}>
            <div>© 2025 Photon Labs · Agent Orchestration at Scale</div>
            <div className="flex items-center gap-4">
              <span>v2.4.1</span>
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full" style={{ background: accent }} />
                All systems normal
              </span>
            </div>
          </footer>
        </main>
      </div>
    </div>
  );
}

export default Notion;
