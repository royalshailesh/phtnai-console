import { useQuery } from "@tanstack/react-query";
import { Link } from "wouter";
import { api, type Run } from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  CheckCircle2,
  Loader2,
  XCircle,
  Circle,
  ArrowRight,
  Eye,
  FileText,
  GitBranch,
  type LucideIcon,
} from "lucide-react";

const PRODUCT_META: Record<string, { label: string; Icon: LucideIcon }> = {
  accessibility: { label: "Accessibility", Icon: Eye },
  reqdsgn: { label: "Req → Design → Test", Icon: FileText },
  prregression: { label: "PR Regression", Icon: GitBranch },
};

const STATUS_META: Record<
  string,
  { cls: string; Icon: LucideIcon; label: string; spin?: boolean }
> = {
  queued:    { cls: "text-[#FFFFFF] bg-[#1A1A1A] border-[#222222]",                 Icon: Loader2,      label: "Queued",    spin: true },
  running:   { cls: "bg-[rgba(224,180,124,0.12)] text-[#E0B47C] border-[rgba(224,180,124,0.3)]",           Icon: Loader2,      label: "Running",   spin: true },
  succeeded: { cls: "text-[#79D7A8] bg-[#43B17F]/12 border-[#43B17F]/30",     Icon: CheckCircle2, label: "Succeeded" },
  failed:    { cls: "text-red-300 bg-red-500/10 border-red-500/30",                 Icon: XCircle,      label: "Failed" },
  cancelled: { cls: "text-[#FFFFFF] bg-[#1A1A1A] border-[#222222]",                 Icon: Circle,       label: "Cancelled" },
};

function relativeTime(iso: string): string {
  const d = new Date(iso).getTime();
  const diff = (Date.now() - d) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function duration(r: Run): string {
  if (!r.finished_at) return "—";
  const ms = new Date(r.finished_at).getTime() - new Date(r.started_at).getTime();
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  return `${(ms / 60000).toFixed(1)}m`;
}

export default function RunsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["runs"],
    queryFn: () => api.listRuns(),
    refetchInterval: 3000,
  });

  const runs = data ?? [];
  const active = runs.filter((r) => r.status === "running" || r.status === "queued");
  const counts = {
    total: runs.length,
    succeeded: runs.filter((r) => r.status === "succeeded").length,
    failed: runs.filter((r) => r.status === "failed").length,
    running: active.length,
  };

  return (
    <div className="space-y-8 text-[#FFFFFF]">
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="text-[13px] uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">
            Run History
          </div>
          <h1 className="text-4xl font-bold tracking-tight mt-2 text-[#FFFFFF]">All Orchestrated Runs</h1>
          <p className="text-sm text-[#FFFFFF] mt-2">
            Every orchestrated agent run, across all products. Polled every 3s.
          </p>
        </div>
        <Link href="/">
          <Button size="sm" className="bg-[#E0B47C] hover:bg-[#EBC99A] text-[#000] gap-1.5 rounded-sm uppercase tracking-wider text-xs font-semibold h-10 px-4">
            Launch New Run <ArrowRight className="h-3.5 w-3.5" />
          </Button>
        </Link>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="Total runs"     value={counts.total}     accent="neutral" />
        <Stat label="Running"        value={counts.running}   accent="amber" pulse={counts.running > 0} />
        <Stat label="Succeeded"      value={counts.succeeded} accent="emerald" />
        <Stat label="Failed"         value={counts.failed}    accent="red" />
      </div>

      <div className="bg-[#141414] border border-[#222222] rounded-md overflow-hidden shadow-sm">
        {isLoading ? (
          <div className="p-12 text-center text-[#FFFFFF]">Loading runs…</div>
        ) : runs.length === 0 ? (
          <div className="p-12 text-center">
            <div className="text-[#FFFFFF] font-semibold">No runs yet.</div>
            <p className="text-sm text-[#FFFFFF] mt-1">Launch one from the Workflow page to populate this list.</p>
            <Link href="/">
              <Button className="mt-4 bg-[#E0B47C] hover:bg-[#EBC99A] text-[#000] rounded-sm uppercase tracking-wider text-xs font-semibold">
                Go to Workflow
              </Button>
            </Link>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] border-b border-[#222222] bg-[#141414]">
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
              {runs.map((r) => {
                const pm = PRODUCT_META[r.product] ?? { label: r.product, Icon: Circle };
                const sm = STATUS_META[r.status] ?? STATUS_META.queued;
                const Icon = pm.Icon;
                const SIcon = sm.Icon;
                return (
                  <tr key={r.id} className="border-b border-[#222222] last:border-0 hover:bg-[#1A1A1A] transition-colors">
                    <td className="px-4 py-3">
                      <Link href={`/run/${r.product}/${r.id}`} className="font-mono text-xs text-[#FFFFFF] hover:text-[#FFFFFF]">
                        {r.id}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5 px-2 py-1 text-xs font-medium border border-[#222222] bg-[#141414] text-[#FFFFFF]">
                        <Icon className="h-3.5 w-3.5 text-[#FFFFFF]" /> {pm.label}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-full border text-[12px] font-semibold uppercase tracking-[0.18em] ${sm.cls}`}>
                        <SIcon className={`h-3 w-3 ${sm.spin ? "animate-spin" : ""}`} /> {sm.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[#FFFFFF]">
                      <div>{relativeTime(r.started_at)}</div>
                      <div className="text-[12px] text-[#FFFFFF] font-mono">{new Date(r.started_at).toLocaleString()}</div>
                    </td>
                    <td className="px-4 py-3 text-[#FFFFFF] tabular-nums font-mono text-xs">{duration(r)}</td>
                    <td className="px-4 py-3 text-right">
                      <Link href={`/run/${r.product}/${r.id}`}>
                        <Button size="sm" variant="ghost" className="gap-1 text-[#FFFFFF] hover:text-[#E0B47C] hover:bg-[#1A1A1A] rounded-sm">
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, accent, pulse }: { label: string; value: number; accent: "neutral" | "amber" | "emerald" | "red"; pulse?: boolean }) {
  const text = {
    neutral: "text-[#FFFFFF]",
    amber: "text-[#FFFFFF]",
    emerald: "text-[#79D7A8]",
    red: "text-red-300",
  }[accent];
  const dot = {
    neutral: "bg-[#525252]", amber: "bg-amber-500", emerald: "bg-[#43B17F]", red: "bg-red-500",
  }[accent];
  return (
    <div className="rounded-md border border-[#222222] bg-[#141414] p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">{label}</div>
        <span className={`h-2 w-2 rounded-full ${dot} ${pulse ? "animate-pulse" : ""}`} />
      </div>
      <div className={`text-3xl font-bold tabular-nums mt-2 ${text}`}>{value}</div>
    </div>
  );
}
