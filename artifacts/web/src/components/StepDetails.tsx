import { useState } from "react";
import { ChevronDown, CheckCircle2, Loader2, Circle, XCircle, MinusCircle, Brain } from "lucide-react";
import { AGENT_META, summarizePayload } from "@/lib/agent-meta";
import type { RunEvent } from "@/lib/api";
import type { AgentStatus, OrchestratedAgent } from "./OrchestrationDiagram";

interface Props {
  agents: OrchestratedAgent[];
  events: RunEvent[];
}

const STATUS_BADGE: Record<AgentStatus, { text: string; cls: string; Icon: typeof CheckCircle2 }> = {
  pending:   { text: "PENDING",  cls: "bg-[#1A1A1A] text-[#FFFFFF] border border-[#2A2A2A]",                                      Icon: Circle },
  running:   { text: "RUNNING",  cls: "bg-[rgba(224,180,124,0.12)] text-[#E0B47C] border border-[rgba(224,180,124,0.35)]",         Icon: Loader2 },
  succeeded: { text: "COMPLETE", cls: "bg-[#43B17F]/12 text-[#57C690] border border-[#43B17F]/30",                           Icon: CheckCircle2 },
  failed:    { text: "FAILED",   cls: "bg-red-500/10 text-red-400 border border-red-500/30",                                       Icon: XCircle },
  skipped:   { text: "SKIPPED",  cls: "bg-[#1A1A1A] text-[#FFFFFF] border border-[#2A2A2A]",                                      Icon: MinusCircle },
};

export function StepDetails({ agents, events }: Props) {
  const payloadByKey: Record<string, Record<string, unknown>> = {};
  for (const e of events) {
    if (!e.node) continue;
    const cur = payloadByKey[e.node];
    if (!cur || e.event_type === "node_succeeded" || e.event_type === "node_failed") {
      payloadByKey[e.node] = (e.payload as Record<string, unknown>) ?? {};
    }
  }

  return (
    <div className="space-y-2">
      {agents.map((a, idx) => (
        <StepRow
          key={a.id}
          stepNum={idx + 1}
          agent={a}
          payload={payloadByKey[a.node_key] ?? {}}
          defaultOpen={a.status === "running" || a.status === "failed"}
        />
      ))}
    </div>
  );
}

function StepRow({
  stepNum,
  agent,
  payload,
  defaultOpen,
}: {
  stepNum: number;
  agent: OrchestratedAgent;
  payload: Record<string, unknown>;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(!!defaultOpen);
  const meta = AGENT_META[agent.node_key] ?? { label: agent.displayName || agent.node_key, oneLine: "" };
  const status = STATUS_BADGE[agent.status];
  const StatusIcon = status.Icon;
  const { reasoning, findings, confidencePct, preview } = summarizePayload(agent.node_key, payload);
  const hasContent = agent.status !== "pending";

  const iconCls =
    agent.status === "succeeded" ? "bg-[#43B17F]/12 text-[#57C690] border-[#43B17F]/30" :
    agent.status === "running"   ? "bg-[rgba(224,180,124,0.12)] text-[#E0B47C] border-[rgba(224,180,124,0.35)]" :
    agent.status === "failed"    ? "bg-red-500/10 text-red-400 border-red-500/30" :
                                   "bg-[#1A1A1A] text-[#FFFFFF] border-[#2A2A2A]";

  return (
    <div className="rounded-md bg-[#141414] border border-[#222222] overflow-hidden">
      <button
        onClick={() => hasContent && setOpen((v) => !v)}
        disabled={!hasContent}
        className={
          "w-full px-4 py-3 flex items-center gap-3 text-left transition-colors " +
          (hasContent ? "hover:bg-[#1A1A1A] cursor-pointer" : "cursor-default opacity-60")
        }
      >
        <div className={`h-6 w-6 grid place-items-center shrink-0 border rounded-sm ${iconCls}`}>
          <StatusIcon className={`h-3.5 w-3.5 ${agent.status === "running" ? "animate-spin" : ""}`} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs font-bold text-[#FFFFFF] tabular-nums font-mono">S{String(stepNum).padStart(2, "0")}</span>
            <span className="text-sm font-semibold text-[#FFFFFF]">Step {stepNum}: {meta.label}</span>
            <span className={`text-[12px] font-bold uppercase tracking-[0.22em] px-2 py-0.5 rounded-full ${status.cls}`}>
              {status.text}
            </span>
            <span className="text-[12px] font-mono text-[#FFFFFF]">{agent.node_key}</span>
          </div>
          <div className="text-xs text-[#FFFFFF] mt-0.5 truncate">{meta.oneLine}</div>
        </div>
        {hasContent && (
          <ChevronDown
            className={"h-4 w-4 text-[#FFFFFF] shrink-0 transition-transform " + (open ? "rotate-180" : "")}
          />
        )}
      </button>

      {open && hasContent && (
        <div className="px-4 pb-4 pt-1 border-t border-[#222222]">
          <div className="mt-3 flex items-center gap-2 text-[12px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]">
            <Brain className="h-3.5 w-3.5 text-[#E0B47C]" /> AI Reasoning
          </div>
          <p className="mt-1.5 text-sm text-[#FFFFFF] leading-relaxed">{reasoning}</p>

          <div className="mt-4 text-[12px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]">
            Key Findings
          </div>
          <ul className="mt-1.5 space-y-1">
            {findings.map((f, i) => (
              <li key={i} className="text-sm text-[#FFFFFF] flex gap-2">
                <Circle className="h-2 w-2 mt-2 shrink-0 fill-current text-[#E0B47C]" />
                <span>{f}</span>
              </li>
            ))}
          </ul>

          {preview && preview.length > 0 && (
            <div className="mt-4">
              <div className="text-[12px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF]">Output Preview</div>
              <div className="mt-1.5 space-y-2">
                {preview.map((p, i) => (
                  <details key={i} className="rounded-sm border border-[#222222] bg-[#111111]">
                    <summary className="cursor-pointer px-3 py-2 text-xs font-medium text-[#FFFFFF] hover:bg-[#1A1A1A] hover:text-[#FFFFFF] transition-colors">
                      {p.label}
                    </summary>
                    <pre className="px-3 py-2 text-[13px] font-mono leading-relaxed text-[#FFFFFF] overflow-x-auto whitespace-pre-wrap max-h-96 overflow-y-auto bg-[#0D0D0D] border-t border-[#222222]">
{p.body}
                    </pre>
                  </details>
                ))}
              </div>
            </div>
          )}

          {agent.status === "succeeded" && (
            <div className="mt-4 inline-flex items-center gap-2 px-3 py-1.5 rounded-sm bg-[#43B17F]/12 border border-[#43B17F]/30 text-[#57C690] text-xs font-medium">
              <CheckCircle2 className="h-3.5 w-3.5" /> Analysis Complete
              {confidencePct != null && (
                <span className="text-[#3C9C70] font-normal">· {confidencePct}% confidence</span>
              )}
            </div>
          )}
          {agent.status === "failed" && (
            <div className="mt-4 inline-flex items-center gap-2 px-3 py-1.5 rounded-sm bg-red-500/10 border border-red-500/30 text-red-400 text-xs font-medium">
              <XCircle className="h-3.5 w-3.5" /> Stage failed
            </div>
          )}
        </div>
      )}
    </div>
  );
}
