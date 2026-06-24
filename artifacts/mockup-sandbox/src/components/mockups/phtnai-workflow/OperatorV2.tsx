import {
  LayoutGrid,
  ListOrdered,
  Eye,
  FileCode2,
  GitPullRequest,
  LogOut,
  ChevronRight,
  Plus,
  Sparkles,
  Activity,
  Clock,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowRight,
  Cpu,
  FileText,
  Download,
} from "lucide-react";

const AMBER = "#ECBB68";

export function OperatorV2() {
  return (
    <div
      className="min-h-screen text-white flex"
      style={{
        background:
          "radial-gradient(ellipse at top, #0d0d0d 0%, #050505 70%)",
        fontFamily: "Inter, sans-serif",
      }}
    >
      {/* SIDEBAR */}
      <aside className="w-64 bg-black border-r border-[#1f1f1f] flex flex-col flex-shrink-0">
        <div className="h-16 px-6 border-b border-[#1f1f1f] flex items-center gap-3">
          <div
            className="h-7 w-7 grid place-items-center"
            style={{
              background: AMBER,
              clipPath:
                "polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%)",
            }}
          >
            <div className="h-2.5 w-2.5 bg-black rounded-sm" />
          </div>
          <span className="text-sm font-bold tracking-tight">PHOTON</span>
          <span className="text-[10px] uppercase tracking-[0.22em] text-[#737373] border-l border-[#1f1f1f] pl-3">
            Console
          </span>
        </div>

        <nav className="flex-1 overflow-y-auto py-6">
          <Group kicker="Workspace">
            <SideItem icon={LayoutGrid} label="Workflow" />
            <SideItem icon={ListOrdered} label="Runs" badge="2" />
          </Group>
          <Group kicker="Products">
            <SideItem
              icon={Eye}
              label="Accessibility"
              active
              status="running"
            />
            <SideItem icon={FileCode2} label="Req → Design → Test" status="healthy" />
            <SideItem icon={GitPullRequest} label="PR Regression" status="healthy" />
          </Group>
        </nav>

        {/* System status row */}
        <div className="border-t border-[#1f1f1f] px-6 py-3 flex items-center gap-2 text-[10px] uppercase tracking-[0.18em] text-[#737373]">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
          <span>Super-Agent</span>
          <span className="text-[#3a3a3a]">·</span>
          <span>13 agents</span>
          <span className="text-[#3a3a3a]">·</span>
          <span style={{ color: AMBER }}>v20</span>
        </div>

        <div className="border-t border-[#1f1f1f] p-4 flex items-center gap-3">
          <div
            className="h-8 w-8 grid place-items-center text-xs font-semibold border"
            style={{
              background: `${AMBER}26`,
              color: AMBER,
              borderColor: `${AMBER}4d`,
            }}
          >
            A
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs text-white font-mono truncate">
              admin@phtn.ai
            </div>
            <div className="text-[10px] text-[#525252] uppercase tracking-[0.18em]">
              Operator
            </div>
          </div>
          <LogOut className="h-4 w-4 text-[#525252]" />
        </div>
        <div
          className="h-[2px]"
          style={{
            background: `linear-gradient(to right, ${AMBER}66, ${AMBER}1a, transparent)`,
          }}
        />
      </aside>

      {/* MAIN */}
      <main className="flex-1 min-w-0 flex">
        {/* CENTER COLUMN */}
        <div className="flex-1 min-w-0 px-10 py-8 overflow-y-auto">
          {/* Breadcrumb + title */}
          <div className="flex items-center gap-2 text-[11px] font-mono text-[#525252] uppercase tracking-[0.18em] mb-3">
            <span>Workspace</span>
            <ChevronRight className="h-3 w-3" />
            <span className="text-neutral-400">Accessibility</span>
          </div>

          <div className="flex items-end justify-between mb-1">
            <h1 className="text-[44px] font-bold tracking-tight leading-none">
              Accessibility
            </h1>
            <button
              className="flex items-center gap-2 h-10 px-4 text-xs font-semibold uppercase tracking-wider rounded-sm"
              style={{ background: AMBER, color: "#000" }}
            >
              <Plus className="h-4 w-4" />
              New Run
              <kbd className="ml-1 text-[10px] font-mono bg-black/20 px-1.5 py-0.5 rounded-sm">
                ⌘↵
              </kbd>
            </button>
          </div>
          <p className="text-sm text-neutral-400 mb-6 max-w-2xl">
            Audit a live URL against WCAG 2.2 AA via ARIA snapshot + analyzer +
            reporter. 3 sub-agents orchestrated by the super-agent.
          </p>

          {/* METRICS STRIP */}
          <div className="grid grid-cols-4 gap-px bg-[#1f1f1f] border border-[#1f1f1f] mb-8">
            <Metric
              kicker="Runs Today"
              value="14"
              delta="+4"
              deltaTone="up"
            />
            <Metric
              kicker="Success Rate"
              value="92%"
              delta="+1.2%"
              deltaTone="up"
            />
            <Metric kicker="P95 Duration" value="48s" delta="−6s" deltaTone="up" />
            <Metric
              kicker="Last Run"
              value="Passed"
              valueTone="emerald"
              delta="2m ago"
            />
          </div>

          {/* CONFIGURE INPUT */}
          <SectionHeader step="01" title="Configure Input" />
          <div className="bg-[#0e0e0e] border border-[#1f1f1f] rounded-md p-6 mb-8">
            <label className="block text-[11px] uppercase tracking-[0.22em] font-semibold mb-2" style={{ color: AMBER }}>
              Target URL
            </label>
            <input
              defaultValue="https://example.com"
              className="w-full h-11 bg-black border border-[#262626] rounded-sm px-3 text-sm font-mono text-white focus:outline-none focus:border-[#ECBB68]"
            />
            <div className="flex items-center justify-between mt-4">
              <p className="text-xs text-[#737373]">
                Loaded in headless Chromium · Full ARIA tree captured for WCAG 2.2
                AA analysis.
              </p>
              <button
                className="flex items-center gap-2 h-11 px-5 text-xs font-semibold uppercase tracking-wider rounded-sm"
                style={{ background: AMBER, color: "#000" }}
              >
                Run Pipeline
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* ORCHESTRATION — HORIZONTAL */}
          <SectionHeader step="02" title="Live Orchestration" badge="RUNNING" />
          <div className="bg-[#0e0e0e] border border-[#1f1f1f] rounded-md p-6 mb-8">
            <div className="flex items-stretch gap-3">
              <FlowNode label="Input" sub="URL" tone="done" />
              <FlowConnector tone="done" />
              <AgentNode
                name="ARIA Snapshot"
                id="aria_snapshot_agent"
                tone="done"
                duration="6.2s"
              />
              <FlowConnector tone="done" />
              <AgentNode
                name="A11y Analyzer"
                id="a11y_analyzer_agent"
                tone="running"
                duration="03:14"
              />
              <FlowConnector tone="idle" />
              <AgentNode
                name="A11y Reporter"
                id="a11y_reporter_agent"
                tone="idle"
                duration="—"
              />
              <FlowConnector tone="idle" />
              <FlowNode label="Report" sub="MD + JSON" tone="idle" />
            </div>
          </div>

          {/* OUTPUT preview */}
          <SectionHeader step="03" title="Outputs" />
          <div className="bg-[#0e0e0e] border border-[#1f1f1f] rounded-md p-6">
            <div className="grid grid-cols-3 gap-3">
              <OutputCard name="aria-tree.json" size="48 KB" ready />
              <OutputCard name="violations.md" size="—" />
              <OutputCard name="report.html" size="—" />
            </div>
          </div>
        </div>

        {/* RIGHT RAIL */}
        <aside className="w-[340px] flex-shrink-0 border-l border-[#1f1f1f] bg-black/40 flex flex-col">
          {/* Activity */}
          <div className="px-6 py-5 border-b border-[#1f1f1f]">
            <div className="flex items-center justify-between mb-4">
              <div className="text-[11px] uppercase tracking-[0.22em] font-semibold" style={{ color: AMBER }}>
                Activity
              </div>
              <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-[0.18em] text-emerald-400">
                <Activity className="h-3 w-3" />
                live
              </div>
            </div>
            <div className="space-y-3">
              <ActivityLine
                t="03:14"
                tone="running"
                agent="a11y_analyzer"
                msg="Scoring violations against WCAG 2.2 AA…"
              />
              <ActivityLine
                t="03:08"
                tone="done"
                agent="aria_snapshot"
                msg="Captured 412 nodes from /home"
              />
              <ActivityLine
                t="03:02"
                tone="done"
                agent="super_agent"
                msg="Workflow started · run_8c91"
              />
              <ActivityLine
                t="02:51"
                tone="info"
                agent="bff"
                msg="Run accepted · input validated"
              />
            </div>
          </div>

          {/* Recent runs */}
          <div className="px-6 py-5 flex-1 overflow-y-auto">
            <div className="text-[11px] uppercase tracking-[0.22em] font-semibold mb-4" style={{ color: AMBER }}>
              Recent Runs
            </div>
            <div className="space-y-2">
              <RunRow
                id="run_8c91"
                target="example.com"
                status="running"
                time="now"
              />
              <RunRow
                id="run_8c8e"
                target="acme.io"
                status="done"
                time="12m ago"
              />
              <RunRow
                id="run_8c8a"
                target="stripe.com"
                status="done"
                time="38m ago"
              />
              <RunRow
                id="run_8c84"
                target="vercel.com"
                status="error"
                time="1h ago"
              />
              <RunRow
                id="run_8c7f"
                target="linear.app"
                status="done"
                time="2h ago"
              />
            </div>
            <button className="w-full mt-4 h-9 text-[11px] uppercase tracking-[0.18em] text-neutral-400 hover:text-white border border-[#1f1f1f] hover:border-[#262626] rounded-sm">
              View all runs →
            </button>
          </div>
        </aside>
      </main>
    </div>
  );
}

/* ─────────────────────── helpers ─────────────────────── */

function Group({ kicker, children }: { kicker: string; children: React.ReactNode }) {
  return (
    <div className="mb-5">
      <div
        className="px-6 mb-2 text-[10px] uppercase tracking-[0.22em] font-semibold"
        style={{ color: AMBER }}
      >
        {kicker}
      </div>
      <div className="flex flex-col">{children}</div>
    </div>
  );
}

function SideItem({
  icon: Icon,
  label,
  active,
  badge,
  status,
}: {
  icon: typeof LayoutGrid;
  label: string;
  active?: boolean;
  badge?: string;
  status?: "healthy" | "running" | "error";
}) {
  const dot =
    status === "healthy"
      ? "bg-emerald-500"
      : status === "running"
      ? "bg-[#ECBB68] animate-pulse"
      : status === "error"
      ? "bg-red-500"
      : null;
  return (
    <div
      className={
        "flex items-center gap-3 pl-6 pr-4 h-10 text-sm cursor-pointer border-l-2 transition-colors " +
        (active
          ? "border-[#ECBB68] text-white bg-[#111]"
          : "border-transparent text-neutral-400 hover:text-white hover:bg-[#0f0f0f]")
      }
    >
      <Icon className={"h-4 w-4 " + (active ? "text-[#ECBB68]" : "")} />
      <span className="truncate flex-1">{label}</span>
      {dot && <span className={"h-1.5 w-1.5 rounded-full " + dot} />}
      {badge && (
        <span
          className="text-[10px] font-mono font-semibold px-1.5 h-4 grid place-items-center rounded-sm"
          style={{ background: `${AMBER}26`, color: AMBER }}
        >
          {badge}
        </span>
      )}
    </div>
  );
}

function Metric({
  kicker,
  value,
  delta,
  deltaTone,
  valueTone,
}: {
  kicker: string;
  value: string;
  delta?: string;
  deltaTone?: "up" | "down";
  valueTone?: "emerald";
}) {
  return (
    <div className="bg-[#0a0a0a] p-5">
      <div className="text-[10px] uppercase tracking-[0.22em] font-semibold mb-2" style={{ color: AMBER }}>
        {kicker}
      </div>
      <div className="flex items-baseline gap-2">
        <div
          className={
            "text-3xl font-bold font-mono tracking-tight " +
            (valueTone === "emerald" ? "text-emerald-400" : "text-white")
          }
        >
          {value}
        </div>
        {delta && (
          <div
            className={
              "text-[11px] font-mono " +
              (deltaTone === "up" ? "text-emerald-400" : "text-neutral-500")
            }
          >
            {delta}
          </div>
        )}
      </div>
    </div>
  );
}

function SectionHeader({
  step,
  title,
  badge,
}: {
  step: string;
  title: string;
  badge?: string;
}) {
  return (
    <div className="flex items-center gap-3 mb-3">
      <span className="text-[11px] font-mono text-[#525252]">STEP {step}</span>
      <span className="h-px flex-1 bg-[#1f1f1f]" />
      <span className="text-sm font-semibold tracking-tight">{title}</span>
      {badge && (
        <span
          className="text-[10px] uppercase tracking-[0.22em] font-semibold px-2 py-1 rounded-sm border flex items-center gap-1.5"
          style={{ color: AMBER, borderColor: `${AMBER}4d` }}
        >
          <span
            className="h-1.5 w-1.5 rounded-full animate-pulse"
            style={{ background: AMBER }}
          />
          {badge}
        </span>
      )}
    </div>
  );
}

function FlowNode({ label, sub, tone }: { label: string; sub: string; tone: "done" | "running" | "idle" }) {
  const tint =
    tone === "done"
      ? "border-emerald-500/40 bg-emerald-500/5"
      : tone === "running"
      ? "border-[#ECBB68]/50 bg-[#ECBB68]/10"
      : "border-[#1f1f1f] bg-[#0a0a0a]";
  return (
    <div className={"flex-shrink-0 w-24 border rounded-sm p-3 flex flex-col items-center text-center " + tint}>
      <FileText className="h-4 w-4 text-neutral-500 mb-1.5" />
      <div className="text-[11px] font-semibold text-white">{label}</div>
      <div className="text-[9px] font-mono text-[#525252] uppercase mt-0.5">{sub}</div>
    </div>
  );
}

function FlowConnector({ tone }: { tone: "done" | "idle" }) {
  return (
    <div className="flex-shrink-0 self-center w-6 flex items-center">
      <div
        className="h-px w-full"
        style={{
          background:
            tone === "done"
              ? "linear-gradient(to right, #10b98166, #10b98166)"
              : "#1f1f1f",
        }}
      />
    </div>
  );
}

function AgentNode({
  name,
  id,
  tone,
  duration,
}: {
  name: string;
  id: string;
  tone: "done" | "running" | "idle";
  duration: string;
}) {
  const tint =
    tone === "done"
      ? { border: "rgba(16,185,129,0.4)", bg: "rgba(16,185,129,0.05)" }
      : tone === "running"
      ? { border: "rgba(236,187,104,0.5)", bg: "rgba(236,187,104,0.08)" }
      : { border: "#1f1f1f", bg: "#0a0a0a" };
  const dotColor =
    tone === "done" ? "#10b981" : tone === "running" ? AMBER : "#525252";
  const StatusIcon =
    tone === "done" ? CheckCircle2 : tone === "running" ? Loader2 : Cpu;
  return (
    <div
      className="flex-1 min-w-0 border rounded-sm p-3 flex flex-col"
      style={{ borderColor: tint.border, background: tint.bg }}
    >
      <div className="flex items-center gap-2 mb-1">
        <StatusIcon
          className={"h-3.5 w-3.5 " + (tone === "running" ? "animate-spin" : "")}
          style={{ color: dotColor }}
        />
        <span className="text-[10px] uppercase tracking-[0.18em] font-semibold" style={{ color: dotColor }}>
          {tone === "done" ? "Done" : tone === "running" ? "Running" : "Idle"}
        </span>
        <span className="ml-auto text-[10px] font-mono text-[#737373]">
          {duration}
        </span>
      </div>
      <div className="text-sm font-semibold text-white truncate">{name}</div>
      <div className="text-[10px] font-mono text-[#525252] truncate">{id}</div>
    </div>
  );
}

function ActivityLine({
  t,
  tone,
  agent,
  msg,
}: {
  t: string;
  tone: "done" | "running" | "info" | "error";
  agent: string;
  msg: string;
}) {
  const Icon =
    tone === "done"
      ? CheckCircle2
      : tone === "running"
      ? Loader2
      : tone === "error"
      ? AlertCircle
      : Sparkles;
  const color =
    tone === "done"
      ? "text-emerald-400"
      : tone === "running"
      ? "text-[#ECBB68]"
      : tone === "error"
      ? "text-red-400"
      : "text-neutral-500";
  return (
    <div className="flex gap-3 text-xs">
      <span className="text-[10px] font-mono text-[#525252] pt-0.5 w-10 flex-shrink-0">
        {t}
      </span>
      <Icon
        className={"h-3.5 w-3.5 mt-0.5 flex-shrink-0 " + color + (tone === "running" ? " animate-spin" : "")}
      />
      <div className="min-w-0">
        <div className="text-[10px] font-mono text-neutral-400 uppercase tracking-[0.12em]">
          {agent}
        </div>
        <div className="text-neutral-200 leading-snug">{msg}</div>
      </div>
    </div>
  );
}

function RunRow({
  id,
  target,
  status,
  time,
}: {
  id: string;
  target: string;
  status: "done" | "running" | "error";
  time: string;
}) {
  const cfg =
    status === "done"
      ? { bg: "rgba(16,185,129,0.1)", color: "#10b981", label: "OK" }
      : status === "running"
      ? { bg: "rgba(236,187,104,0.15)", color: AMBER, label: "RUN" }
      : { bg: "rgba(239,68,68,0.12)", color: "#ef4444", label: "ERR" };
  return (
    <div className="flex items-center gap-3 px-3 py-2.5 border border-[#1f1f1f] hover:border-[#262626] hover:bg-[#0f0f0f] cursor-pointer rounded-sm">
      <span
        className="text-[9px] font-mono font-bold px-1.5 py-0.5 rounded-sm"
        style={{ background: cfg.bg, color: cfg.color }}
      >
        {cfg.label}
      </span>
      <div className="min-w-0 flex-1">
        <div className="text-xs text-white truncate">{target}</div>
        <div className="text-[10px] font-mono text-[#525252] truncate">{id}</div>
      </div>
      <div className="flex items-center gap-1 text-[10px] text-[#525252] flex-shrink-0">
        <Clock className="h-3 w-3" />
        {time}
      </div>
    </div>
  );
}

function OutputCard({ name, size, ready }: { name: string; size: string; ready?: boolean }) {
  return (
    <div
      className={
        "border rounded-sm p-4 flex items-center gap-3 " +
        (ready
          ? "border-[#262626] bg-[#0a0a0a] hover:border-[#ECBB68]/40 cursor-pointer"
          : "border-[#1f1f1f] bg-[#080808] opacity-60")
      }
    >
      <div
        className="h-9 w-9 grid place-items-center rounded-sm border"
        style={{
          color: ready ? AMBER : "#525252",
          borderColor: ready ? `${AMBER}40` : "#1f1f1f",
          background: ready ? `${AMBER}10` : "transparent",
        }}
      >
        <Download className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="text-xs font-mono text-white truncate">{name}</div>
        <div className="text-[10px] font-mono text-[#525252] uppercase tracking-wider">
          {size}
        </div>
      </div>
    </div>
  );
}
