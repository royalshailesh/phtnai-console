import { CheckCircle2, Loader2, Circle, XCircle, MinusCircle, Workflow } from "lucide-react";
import { AGENT_META } from "@/lib/agent-meta";

export type AgentStatus = "pending" | "running" | "succeeded" | "failed" | "skipped";

export interface OrchestratedAgent {
  id: string;
  node_key: string;
  displayName: string;
  status: AgentStatus;
}

const STATUS_STYLE: Record<AgentStatus, { border: string; bg: string; label: string; text: string }> = {
  pending:   { border: "border-[#2A2A2A]",                       bg: "bg-[#111111]",                          label: "Pending",  text: "text-[#FFFFFF]" },
  running:   { border: "border-[rgba(224,180,124,0.35)]",        bg: "bg-[rgba(224,180,124,0.07)]",           label: "Running",  text: "text-[#E0B47C]" },
  succeeded: { border: "border-[#43B17F]/30",                  bg: "bg-[#43B17F]/[0.07]",                 label: "Success",  text: "text-[#57C690]" },
  failed:    { border: "border-red-500/30",                      bg: "bg-red-500/[0.07]",                     label: "Failed",   text: "text-red-400" },
  skipped:   { border: "border-[#2A2A2A]",                       bg: "bg-[#111111]",                          label: "Skipped",  text: "text-[#FFFFFF]" },
};

function StatusIcon({ s }: { s: AgentStatus }) {
  if (s === "running")   return <Loader2    className="h-3.5 w-3.5 animate-spin text-[#E0B47C]" />;
  if (s === "succeeded") return <CheckCircle2 className="h-3.5 w-3.5 text-[#57C690]" />;
  if (s === "failed")    return <XCircle    className="h-3.5 w-3.5 text-red-400" />;
  if (s === "skipped")   return <MinusCircle className="h-3.5 w-3.5 text-[#FFFFFF]" />;
  return <Circle className="h-3.5 w-3.5 text-[#FFFFFF]" />;
}

export function OrchestrationDiagram({
  agents,
  superStatus,
  productLabel,
}: {
  agents: OrchestratedAgent[];
  superStatus: AgentStatus;
  productLabel: string;
}) {
  const n = agents.length || 1;
  const completed = agents.filter((a) => a.status === "succeeded").length;
  const superStyle = STATUS_STYLE[superStatus];

  return (
    <div className="flex flex-col items-center">
      <div className="self-start mb-4">
        <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#1A1A1A] border border-[#333333] text-[#FFFFFF] text-[12px] font-semibold uppercase tracking-[0.22em] font-mono">
          {completed}/{n} Complete
        </span>
      </div>

      {/* Super-agent node */}
      <div className={`relative inline-flex flex-col items-center px-6 py-3.5 rounded-md ${superStyle.bg} border ${superStyle.border} min-w-[220px]`}>
        <div className="flex items-center gap-2">
          <div className="h-7 w-7 bg-[#1A1A1A] border border-[#333333] text-[#FFFFFF] grid place-items-center rounded-sm">
            <Workflow className="h-4 w-4" />
          </div>
          <div className="font-semibold text-[#FFFFFF] text-sm">Super Agent</div>
        </div>
        <div className={`text-[12px] uppercase tracking-[0.22em] font-semibold mt-1.5 flex items-center gap-1 ${superStyle.text}`}>
          <StatusIcon s={superStatus} />
          {superStyle.label}
        </div>
      </div>

      {/* Vertical connector */}
      <div className="w-px h-6 bg-[#2A2A2A]" />

      {/* Sub-agent row */}
      <div className="w-full relative">
        <div className="h-px bg-[#2A2A2A] mx-auto" style={{ width: `calc(${((n - 1) / n) * 100}% + 0px)` }} />
        <div className="grid gap-3" style={{ gridTemplateColumns: `repeat(${n}, minmax(0,1fr))` }}>
          {agents.map((a) => {
            const meta = AGENT_META[a.node_key] ?? { label: a.displayName || a.node_key, Icon: Circle, color: "slate" as const };
            const s = STATUS_STYLE[a.status];
            const Icon = meta.Icon;
            return (
              <div key={a.id} className="flex flex-col items-center pt-6 relative">
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-px h-6 bg-[#2A2A2A]" />
                <div className={`w-full rounded-md ${s.bg} border ${s.border} px-3 py-3 flex flex-col items-center text-center`}>
                  <div className="h-8 w-8 grid place-items-center mb-1.5 bg-[#1A1A1A] border border-[#333333] text-[#FFFFFF] rounded-sm">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="text-[13px] font-semibold text-[#FFFFFF] leading-tight">
                    {meta.label}
                  </div>
                  <div className="text-[11px] font-mono text-[#FFFFFF] mt-0.5 truncate max-w-full">
                    {a.node_key}
                  </div>
                  <div className={`text-[11px] uppercase tracking-[0.22em] font-semibold mt-1.5 flex items-center gap-1 ${s.text}`}>
                    <StatusIcon s={a.status} />
                    {s.label}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-4 text-[13px] text-[#FFFFFF]">
        Pipeline: <span className="font-medium text-[#FFFFFF]">{productLabel}</span> · {n} sub-agent{n === 1 ? "" : "s"} orchestrated by Super Agent
      </div>
    </div>
  );
}
