import {
  Eye,
  FileText,
  GitBranch,
  ArrowRight,
  Check,
  ChevronDown,
  Search,
  Download,
  Play,
  Triangle,
  Github,
  Loader2,
} from "lucide-react";

const ACCENT = "#0070F3";

function Dot({ color, pulse = false }: { color: string; pulse?: boolean }) {
  return (
    <span className="relative inline-flex h-2 w-2">
      {pulse && (
        <span
          className="absolute inline-flex h-full w-full animate-ping rounded-full opacity-60"
          style={{ backgroundColor: color }}
        />
      )}
      <span
        className="relative inline-flex h-2 w-2 rounded-full"
        style={{ backgroundColor: color }}
      />
    </span>
  );
}

export function Vercel() {
  return (
    <div className="min-h-screen bg-white font-sans text-black antialiased" style={{ fontFamily: "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Inter, sans-serif" }}>
      {/* 01 — TOP NAV */}
      <header className="sticky top-0 z-30 border-b border-[#EAEAEA] bg-white/80 backdrop-blur">
        <div className="flex h-16 items-center px-10">
          <div className="flex items-center gap-2">
            <Triangle className="h-5 w-5 fill-black text-black" />
            <span className="text-[15px] font-semibold tracking-tight">photon</span>
            <span className="ml-2 rounded border border-[#EAEAEA] px-1.5 py-0.5 font-mono text-[10px] text-neutral-500">
              PHTN-SCHEMA v20
            </span>
          </div>

          <nav className="absolute left-1/2 flex -translate-x-1/2 items-center gap-7 text-[13.5px] font-medium">
            <a className="text-black" href="#">Workflow</a>
            <a className="text-neutral-500 hover:text-black" href="#">Runs</a>
            <a className="text-neutral-500 hover:text-black" href="#">Agents</a>
            <a className="text-neutral-500 hover:text-black" href="#">Settings</a>
          </nav>

          <div className="ml-auto flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-md border border-[#EAEAEA] px-2.5 py-1.5 text-[12.5px] text-neutral-500 md:flex">
              <Search className="h-3.5 w-3.5" />
              <span>Search…</span>
              <span className="ml-6 rounded border border-[#EAEAEA] px-1 font-mono text-[10px]">⌘K</span>
            </div>
            <button className="rounded-md border border-[#EAEAEA] px-2.5 py-1.5 text-[12.5px] text-neutral-700 hover:bg-neutral-50">
              Feedback
            </button>
            <div className="flex items-center gap-1.5 rounded-full border border-[#EAEAEA] py-0.5 pl-0.5 pr-2 hover:bg-neutral-50">
              <div className="grid h-7 w-7 place-items-center rounded-full bg-gradient-to-br from-fuchsia-500 to-orange-400 text-[11px] font-semibold text-white">
                AR
              </div>
              <ChevronDown className="h-3.5 w-3.5 text-neutral-500" />
            </div>
          </div>
        </div>
      </header>

      {/* HERO STRIP */}
      <section className="px-10 pb-10 pt-16">
        <div className="flex items-center gap-2 text-[12px] text-neutral-500">
          <span>Console</span>
          <span>/</span>
          <span>Workflow</span>
          <span className="ml-3 inline-flex items-center gap-1.5 rounded-full border border-[#EAEAEA] px-2 py-0.5">
            <Dot color="#10B981" pulse />
            <span className="text-[11px] text-neutral-700">13 sub-agents online</span>
          </span>
        </div>
        <h1 className="mt-4 max-w-3xl text-[56px] font-semibold leading-[1.05] tracking-tight">
          Agent Orchestration<br />at Scale.
        </h1>
        <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-neutral-500">
          One super-agent. Three products. Launch a workflow, watch every node run, and ship the artifacts —
          PHTN-SCHEMA v20 · PHTN-AGENT v10.
        </p>
      </section>

      {/* 02 — PRODUCTS PICKER */}
      <section className="px-10 pb-20">
        <div className="mb-6 flex items-end justify-between">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">Step 01</div>
            <h2 className="mt-1 text-[22px] font-semibold tracking-tight">Choose a product</h2>
          </div>
          <div className="text-[12.5px] text-neutral-500">Powered by the PHTN super-agent</div>
        </div>

        <div className="grid grid-cols-3 gap-5">
          {/* Card 1 */}
          <div className="group rounded-lg border border-[#EAEAEA] bg-white p-6 transition-all hover:shadow-[0_4px_20px_rgba(0,0,0,0.04)]">
            <div className="flex items-start justify-between">
              <div className="grid h-10 w-10 place-items-center rounded-md border border-[#EAEAEA]">
                <Eye className="h-5 w-5" />
              </div>
              <span className="font-mono text-[10px] text-neutral-500">v20 · 3 agents</span>
            </div>
            <div className="mt-6 text-[18px] font-semibold tracking-tight">Accessibility</div>
            <p className="mt-1.5 text-[13px] leading-relaxed text-neutral-500">
              Crawl, audit, and report. Site-wide WCAG 2.2 A/AA/AAA coverage.
            </p>
            <div className="mt-6 flex items-center justify-between text-[12px] text-neutral-500">
              <span>site_crawler · site_auditor · a11y_reporter</span>
              <ArrowRight className="h-3.5 w-3.5 opacity-0 transition-opacity group-hover:opacity-100" />
            </div>
          </div>

          {/* Card 2 — Selected */}
          <div
            className="relative rounded-lg border bg-white p-6 shadow-[0_4px_24px_rgba(0,112,243,0.10)]"
            style={{ borderColor: ACCENT }}
          >
            <div
              className="absolute -top-2.5 left-6 rounded px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white"
              style={{ backgroundColor: ACCENT }}
            >
              Selected
            </div>
            <div className="flex items-start justify-between">
              <div
                className="grid h-10 w-10 place-items-center rounded-md text-white"
                style={{ backgroundColor: ACCENT }}
              >
                <FileText className="h-5 w-5" />
              </div>
              <span className="font-mono text-[10px] text-neutral-500">v20 · 6 agents</span>
            </div>
            <div className="mt-6 text-[18px] font-semibold tracking-tight">Req → Design → Test</div>
            <p className="mt-1.5 text-[13px] leading-relaxed text-neutral-500">
              6-stage LLM pipeline. From brief to requirements, design, OpenAPI, tests, JMeter, and gaps.
            </p>
            <div className="mt-6 flex items-center justify-between text-[12px]" style={{ color: ACCENT }}>
              <span className="font-medium">Continue with reqdsgn</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </div>

          {/* Card 3 */}
          <div className="group rounded-lg border border-[#EAEAEA] bg-white p-6 transition-all hover:shadow-[0_4px_20px_rgba(0,0,0,0.04)]">
            <div className="flex items-start justify-between">
              <div className="grid h-10 w-10 place-items-center rounded-md border border-[#EAEAEA]">
                <GitBranch className="h-5 w-5" />
              </div>
              <span className="font-mono text-[10px] text-neutral-500">v20 · 5 agents</span>
            </div>
            <div className="mt-6 text-[18px] font-semibold tracking-tight">PR Regression Impact</div>
            <p className="mt-1.5 text-[13px] leading-relaxed text-neutral-500">
              Score regression risk for any pull request — code graph, diff, feature graph, selection, test bank.
            </p>
            <div className="mt-6 flex items-center justify-between text-[12px] text-neutral-500">
              <span className="truncate font-mono">github.com/acme/payments/pull/482</span>
              <ArrowRight className="h-3.5 w-3.5 opacity-0 transition-opacity group-hover:opacity-100" />
            </div>
          </div>
        </div>
      </section>

      {/* 03 — RUN LAUNCHER */}
      <section className="border-t border-[#EAEAEA] bg-[#FAFAFA] px-10 py-20">
        <div className="mb-6 flex items-end justify-between">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">Step 02</div>
            <h2 className="mt-1 text-[22px] font-semibold tracking-tight">Configure the run</h2>
          </div>
          <div className="text-[12.5px] text-neutral-500">reqdsgn · 6 sub-agents</div>
        </div>

        <div className="grid grid-cols-3 gap-5">
          <div className="col-span-2 rounded-lg border border-[#EAEAEA] bg-white p-8">
            <div className="mb-4 flex items-center gap-2">
              <span className="text-[12px] font-medium text-neutral-700">Sample briefs</span>
              <div className="flex flex-wrap gap-2">
                {["Reward Redemption", "Two-Factor Enrollment", "Statement PDF Export"].map((s, i) => (
                  <button
                    key={s}
                    className={`rounded-full border px-2.5 py-1 text-[11.5px] transition ${
                      i === 0
                        ? "border-black bg-black text-white"
                        : "border-[#EAEAEA] bg-white text-neutral-700 hover:border-neutral-300"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-[11.5px] font-medium text-neutral-700">Feature name</label>
                <input
                  defaultValue="reward-redemption"
                  className="mt-1.5 w-full rounded-md border border-[#EAEAEA] bg-white px-3 py-2 font-mono text-[13px] outline-none focus:border-black"
                />
              </div>
              <div>
                <label className="text-[11.5px] font-medium text-neutral-700">
                  Repo URL <span className="text-neutral-400">(optional)</span>
                </label>
                <div className="mt-1.5 flex items-center rounded-md border border-[#EAEAEA] bg-white pl-3">
                  <Github className="h-3.5 w-3.5 text-neutral-400" />
                  <input
                    defaultValue="https://github.com/acme/payments"
                    className="w-full bg-transparent px-2 py-2 font-mono text-[13px] outline-none"
                  />
                </div>
              </div>
            </div>

            <div className="mt-4">
              <label className="text-[11.5px] font-medium text-neutral-700">Feature brief</label>
              <textarea
                rows={6}
                defaultValue="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
                className="mt-1.5 w-full resize-none rounded-md border border-[#EAEAEA] bg-white px-3 py-2.5 text-[13px] leading-relaxed text-neutral-800 outline-none focus:border-black"
              />
            </div>

            <div className="mt-6 flex items-center justify-between border-t border-[#EAEAEA] pt-6">
              <div className="text-[12px] text-neutral-500">
                Will trigger <span className="font-medium text-black">6 sub-agents</span> via the super-agent orchestrator.
              </div>
              <button
                className="inline-flex items-center gap-2 rounded-md px-5 py-2.5 text-[13.5px] font-medium text-white shadow-sm transition hover:opacity-90"
                style={{ backgroundColor: ACCENT }}
              >
                Run Pipeline
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Side outputs preview */}
          <div className="rounded-lg border border-[#EAEAEA] bg-white p-6">
            <div className="text-[12px] font-medium text-neutral-700">Will produce</div>
            <ul className="mt-4 space-y-3 font-mono text-[12.5px]">
              {[
                "requirements.md",
                "design.md",
                "openapi.json",
                "test-cases.md",
                "plan.jmx",
                "gap_analysis.md",
              ].map((f) => (
                <li key={f} className="flex items-center justify-between border-b border-[#EAEAEA] pb-2.5">
                  <span className="text-black">{f}</span>
                  <span className="text-[10px] text-neutral-400">pending</span>
                </li>
              ))}
            </ul>
            <div className="mt-6 rounded-md bg-neutral-50 p-3 text-[11.5px] leading-relaxed text-neutral-500">
              Outputs are written to <span className="font-mono text-neutral-800">runs/&lt;run_id&gt;/</span> and zipped on completion.
            </div>
          </div>
        </div>
      </section>

      {/* 04 — LIVE RUN CONSOLE */}
      <section className="border-t border-[#EAEAEA] px-10 py-20">
        <div className="mb-8 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-3">
              <span className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">Live run</span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#EAEAEA] bg-white px-2 py-0.5 text-[11px] font-medium">
                <Dot color={ACCENT} pulse />
                RUNNING
              </span>
            </div>
            <h2 className="mt-2 text-[22px] font-semibold tracking-tight">
              run_01HXZ4F7K2QY3 <span className="text-neutral-400">·</span>{" "}
              <span className="text-neutral-500">reqdsgn / reward-redemption</span>
            </h2>
          </div>
          <div className="flex items-center gap-3 text-[12px] text-neutral-500">
            <span>Started 12:04:08</span>
            <span>·</span>
            <span>Elapsed 00:00:23</span>
            <button className="ml-3 rounded-md border border-[#EAEAEA] px-3 py-1.5 text-[12px] text-neutral-700 hover:bg-neutral-50">
              Cancel
            </button>
          </div>
        </div>

        <div className="grid grid-cols-5 gap-5">
          {/* Pipeline */}
          <div className="col-span-3 rounded-lg border border-[#EAEAEA] bg-white p-6">
            <div className="mb-5 flex items-center justify-between">
              <div className="text-[13px] font-medium">Pipeline</div>
              <div className="font-mono text-[11px] text-neutral-500">2/6 complete · 33%</div>
            </div>
            <div className="mb-6 h-1 w-full rounded-full bg-neutral-100">
              <div className="h-1 rounded-full" style={{ width: "33%", backgroundColor: ACCENT }} />
            </div>

            <ol className="relative space-y-1">
              {[
                { name: "code_scanner", status: "done", dur: "4.1s", note: "Scanned 318 files" },
                { name: "requirements_generator", status: "done", dur: "12.6s", note: "24 requirements drafted" },
                { name: "design_generator", status: "running", dur: "5.8s", note: "Composing openapi.json…" },
                { name: "testcase_generator", status: "pending", dur: "—", note: "Awaits design.md" },
                { name: "automation_generator", status: "pending", dur: "—", note: "Awaits test-cases.md" },
                { name: "gap_analyzer", status: "pending", dur: "—", note: "Final stage" },
              ].map((n, i) => {
                const color =
                  n.status === "done" ? "#10B981" : n.status === "running" ? ACCENT : "#D4D4D4";
                return (
                  <li key={n.name} className="flex items-center gap-4 border-b border-[#EAEAEA] py-3 last:border-b-0">
                    <span className="grid h-7 w-7 place-items-center rounded-full border border-[#EAEAEA] bg-white">
                      {n.status === "done" ? (
                        <Check className="h-3.5 w-3.5 text-emerald-500" />
                      ) : n.status === "running" ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" style={{ color: ACCENT }} />
                      ) : (
                        <span className="font-mono text-[10px] text-neutral-400">0{i + 1}</span>
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[13px] text-black">{n.name}</span>
                        <Dot color={color} pulse={n.status === "running"} />
                      </div>
                      <div className="text-[11.5px] text-neutral-500">{n.note}</div>
                    </div>
                    <div className="font-mono text-[11.5px] text-neutral-500">{n.dur}</div>
                  </li>
                );
              })}
            </ol>
          </div>

          {/* Event stream */}
          <div className="col-span-2 overflow-hidden rounded-lg border border-[#EAEAEA] bg-white">
            <div className="flex items-center justify-between border-b border-[#EAEAEA] px-5 py-3">
              <div className="text-[13px] font-medium">Event stream</div>
              <div className="flex items-center gap-1.5 text-[11px] text-neutral-500">
                <Dot color={ACCENT} pulse />
                live
              </div>
            </div>
            <div className="space-y-1.5 px-5 py-4 font-mono text-[11.5px] leading-relaxed">
              {[
                ["12:04:31", "node_started", "design_generator", ACCENT],
                ["12:04:28", "node_succeeded", "requirements_generator", "#10B981"],
                ["12:04:28", "artifact_written", "requirements.md", "#737373"],
                ["12:04:12", "node_started", "requirements_generator", ACCENT],
                ["12:04:12", "node_succeeded", "code_scanner", "#10B981"],
                ["12:04:11", "tool_call", "ast.scan(repo)", "#737373"],
                ["12:04:09", "node_started", "code_scanner", ACCENT],
                ["12:04:08", "run_created", "run_01HXZ4F7K2QY3", "#737373"],
                ["12:04:08", "super_agent", "dispatch=reqdsgn", "#737373"],
                ["12:04:08", "auth_ok", "user=ar@phtn.ai", "#737373"],
              ].map(([t, evt, target, color], i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="text-neutral-400">[{t}]</span>
                  <Dot color={color as string} />
                  <span className="text-neutral-700">{evt}</span>
                  <span className="truncate text-black">{target}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 05 — RESULTS VIEWER (A11Y) */}
      <section className="border-t border-[#EAEAEA] bg-[#FAFAFA] px-10 py-20">
        <div className="mb-6 flex items-end justify-between">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">Results · Accessibility</div>
            <h2 className="mt-1 text-[22px] font-semibold tracking-tight">
              iana.org <span className="text-neutral-400">·</span>{" "}
              <span className="text-neutral-500 font-mono text-[15px]">run_01HXZ3M0P9V8B</span>
            </h2>
            <div className="mt-1 text-[12.5px] text-neutral-500">
              Seed: <span className="font-mono">https://www.iana.org</span> · max_pages 5 · max_depth 2
            </div>
          </div>
          <button className="inline-flex items-center gap-2 rounded-md border border-black bg-black px-3.5 py-2 text-[12.5px] font-medium text-white hover:bg-neutral-800">
            <Download className="h-3.5 w-3.5" />
            Download bundle (.zip)
          </button>
        </div>

        <div className="rounded-lg border border-[#EAEAEA] bg-white">
          <div className="flex items-center gap-6 border-b border-[#EAEAEA] px-6">
            {["Dashboard", "Pages", "Report"].map((t, i) => (
              <button
                key={t}
                className={`relative -mb-px py-3.5 text-[13px] ${
                  i === 0 ? "text-black" : "text-neutral-500 hover:text-black"
                }`}
              >
                {t}
                {i === 0 && <span className="absolute inset-x-0 -bottom-px h-px bg-black" />}
              </button>
            ))}
            <div className="ml-auto text-[11.5px] text-neutral-500">Updated 2 min ago</div>
          </div>

          <div className="grid grid-cols-12 gap-6 px-6 py-7">
            {/* Stats */}
            {[
              { label: "Pages audited", value: "5" },
              { label: "Findings", value: "13" },
              { label: "Avg score", value: "86", suffix: "/100" },
            ].map((s) => (
              <div key={s.label} className="col-span-4">
                <div className="text-[11px] uppercase tracking-wider text-neutral-500">{s.label}</div>
                <div className="mt-2 flex items-baseline gap-1">
                  <span className="text-[56px] font-semibold leading-none tracking-tight tabular-nums">
                    {s.value}
                  </span>
                  {s.suffix && <span className="text-[18px] text-neutral-400">{s.suffix}</span>}
                </div>
              </div>
            ))}

            {/* WCAG bars */}
            <div className="col-span-7 mt-4 rounded-md border border-[#EAEAEA] p-5">
              <div className="mb-4 text-[13px] font-medium">WCAG 2.2 pass rate</div>
              <div className="space-y-3.5">
                {[
                  { lvl: "A", pct: 80, color: "#10B981" },
                  { lvl: "AA", pct: 100, color: ACCENT },
                  { lvl: "AAA", pct: 50, color: "#F5A623" },
                ].map((b) => (
                  <div key={b.lvl} className="flex items-center gap-4">
                    <span className="w-6 font-mono text-[12px] text-neutral-500">{b.lvl}</span>
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-neutral-100">
                      <div className="h-full" style={{ width: `${b.pct}%`, backgroundColor: b.color }} />
                    </div>
                    <span className="w-12 text-right font-mono text-[12.5px] tabular-nums">{b.pct}%</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Severity tiles */}
            <div className="col-span-5 mt-4 grid grid-cols-2 gap-3">
              {[
                { label: "Critical", value: 0, color: "#E5484D" },
                { label: "Serious", value: 3, color: "#F76808" },
                { label: "Moderate", value: 7, color: "#F5A623" },
                { label: "Minor", value: 3, color: "#0070F3" },
              ].map((sv) => (
                <div key={sv.label} className="rounded-md border border-[#EAEAEA] p-4">
                  <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-neutral-500">
                    <Dot color={sv.color} />
                    {sv.label}
                  </div>
                  <div className="mt-1 text-[32px] font-semibold leading-none tabular-nums">{sv.value}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 06 — RUNS HISTORY */}
      <section className="border-t border-[#EAEAEA] px-10 py-20">
        <div className="mb-6 flex items-end justify-between">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">History</div>
            <h2 className="mt-1 text-[22px] font-semibold tracking-tight">Runs</h2>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-2 rounded-md border border-[#EAEAEA] px-2.5 py-1.5 text-[12.5px] text-neutral-500">
              <Search className="h-3.5 w-3.5" />
              <span>Filter runs…</span>
            </div>
            <button className="rounded-md border border-[#EAEAEA] px-2.5 py-1.5 text-[12.5px] text-neutral-700 hover:bg-neutral-50">
              All products
              <ChevronDown className="ml-1 inline h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="mb-6 grid grid-cols-4 gap-5">
          {[
            { label: "Total", value: 47 },
            { label: "Running", value: 1, color: ACCENT },
            { label: "Succeeded", value: 42, color: "#10B981" },
            { label: "Failed", value: 4, color: "#E5484D" },
          ].map((s) => (
            <div key={s.label} className="rounded-lg border border-[#EAEAEA] bg-white p-6">
              <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-neutral-500">
                {s.color && <Dot color={s.color} pulse={s.label === "Running"} />}
                {s.label}
              </div>
              <div className="mt-2 text-[56px] font-semibold leading-none tracking-tight tabular-nums">
                {s.value}
              </div>
            </div>
          ))}
        </div>

        <div className="rounded-lg border border-[#EAEAEA] bg-white">
          <div className="grid grid-cols-12 px-6 py-3 text-[11px] uppercase tracking-wider text-neutral-500">
            <div className="col-span-4">Run</div>
            <div className="col-span-2">Product</div>
            <div className="col-span-2">Status</div>
            <div className="col-span-2">Started</div>
            <div className="col-span-1">Duration</div>
            <div className="col-span-1 text-right">Action</div>
          </div>
          {[
            { id: "run_01HXZ4F7K2QY3", product: "reqdsgn", status: "running", started: "12:04:08", dur: "00:00:23", color: ACCENT },
            { id: "run_01HXZ3M0P9V8B", product: "accessibility", status: "succeeded", started: "11:52:41", dur: "00:01:47", color: "#10B981" },
            { id: "run_01HXZ2C4B1NJ7", product: "prregression", status: "succeeded", started: "11:38:02", dur: "00:00:54", color: "#10B981" },
            { id: "run_01HXZ1Q9XJ4F2", product: "reqdsgn", status: "succeeded", started: "10:21:18", dur: "00:02:12", color: "#10B981" },
            { id: "run_01HXZ0R3K8DV1", product: "accessibility", status: "failed", started: "09:47:50", dur: "00:00:31", color: "#E5484D" },
            { id: "run_01HXYZ8L5P0M6", product: "prregression", status: "succeeded", started: "09:12:09", dur: "00:01:08", color: "#10B981" },
            { id: "run_01HXYY1G6T9C4", product: "reqdsgn", status: "succeeded", started: "08:44:33", dur: "00:01:55", color: "#10B981" },
            { id: "run_01HXYX5W2H3K8", product: "accessibility", status: "succeeded", started: "08:02:17", dur: "00:02:39", color: "#10B981" },
          ].map((r) => (
            <div
              key={r.id}
              className="grid grid-cols-12 items-center border-t border-[#EAEAEA] px-6 py-3.5 text-[13px] hover:bg-neutral-50"
            >
              <div className="col-span-4 font-mono text-[12.5px] text-black">{r.id}</div>
              <div className="col-span-2 text-neutral-700">{r.product}</div>
              <div className="col-span-2 flex items-center gap-2 text-neutral-700">
                <Dot color={r.color} pulse={r.status === "running"} />
                <span className="capitalize">{r.status}</span>
              </div>
              <div className="col-span-2 font-mono text-[12.5px] text-neutral-500">{r.started}</div>
              <div className="col-span-1 font-mono text-[12.5px] text-neutral-500">{r.dur}</div>
              <div className="col-span-1 text-right">
                <button className="inline-flex items-center gap-1 text-[12.5px] font-medium text-black hover:underline">
                  Open <ArrowRight className="h-3 w-3" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 07 — LOGIN */}
      <section className="border-t border-[#EAEAEA] bg-[#FAFAFA] px-10 py-20">
        <div className="mb-6">
          <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-500">Sign in</div>
          <h2 className="mt-1 text-[22px] font-semibold tracking-tight">Welcome back</h2>
        </div>

        <div className="grid grid-cols-2 overflow-hidden rounded-lg border border-[#EAEAEA] bg-white">
          {/* Form */}
          <div className="p-12">
            <div className="flex items-center gap-2">
              <Triangle className="h-5 w-5 fill-black text-black" />
              <span className="text-[15px] font-semibold tracking-tight">photon</span>
            </div>
            <h3 className="mt-10 text-[32px] font-semibold tracking-tight">Sign in to Console</h3>
            <p className="mt-2 text-[13.5px] text-neutral-500">
              Use your work email — SSO is enforced for enterprise tenants.
            </p>

            <div className="mt-8 space-y-4">
              <button className="flex w-full items-center justify-center gap-2 rounded-md border border-[#EAEAEA] bg-white px-3 py-2.5 text-[13px] font-medium hover:bg-neutral-50">
                <Github className="h-4 w-4" />
                Continue with GitHub
              </button>
              <div className="flex items-center gap-3 text-[11px] text-neutral-400">
                <div className="h-px flex-1 bg-[#EAEAEA]" />
                OR
                <div className="h-px flex-1 bg-[#EAEAEA]" />
              </div>
              <div>
                <label className="text-[11.5px] font-medium text-neutral-700">Email</label>
                <input
                  defaultValue="ar@phtn.ai"
                  className="mt-1.5 w-full rounded-md border border-[#EAEAEA] bg-white px-3 py-2.5 font-mono text-[13px] outline-none focus:border-black"
                />
              </div>
              <button
                className="flex w-full items-center justify-center gap-2 rounded-md px-3 py-2.5 text-[13px] font-medium text-white"
                style={{ backgroundColor: ACCENT }}
              >
                Continue with Email
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="mt-10 text-[11.5px] text-neutral-400">
              By signing in you agree to PHTN.AI's Terms and Privacy.
            </div>
          </div>

          {/* Hero */}
          <div className="relative overflow-hidden border-l border-[#EAEAEA] bg-black p-12 text-white">
            <div
              className="absolute inset-0 opacity-50"
              style={{
                backgroundImage:
                  "radial-gradient(600px 300px at 70% 20%, rgba(0,112,243,0.45), transparent), radial-gradient(400px 200px at 20% 80%, rgba(236,72,153,0.25), transparent)",
              }}
            />
            <div className="relative">
              <div className="font-mono text-[11px] uppercase tracking-wider text-white/60">
                PHTN-SCHEMA v20 · PHTN-AGENT v10
              </div>
              <h3 className="mt-4 text-[44px] font-semibold leading-[1.05] tracking-tight">
                One super-agent.<br />Three products.
              </h3>
              <p className="mt-4 max-w-sm text-[14px] leading-relaxed text-white/60">
                Accessibility, reqdsgn, and PR regression — orchestrated by a single LangGraph runtime.
              </p>

              <div className="mt-12 grid grid-cols-3 gap-4">
                {[
                  { label: "Products", value: "3" },
                  { label: "Sub-agents", value: "13" },
                  { label: "Schema", value: "v20" },
                ].map((m) => (
                  <div key={m.label} className="rounded-lg border border-white/10 bg-white/5 p-4 backdrop-blur">
                    <div className="text-[10px] uppercase tracking-wider text-white/50">{m.label}</div>
                    <div className="mt-1 text-[36px] font-semibold leading-none tracking-tight tabular-nums">
                      {m.value}
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-12 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-[11px] text-white/70">
                <Dot color="#10B981" pulse />
                13 sub-agents online · agent orchestration at scale
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="border-t border-[#EAEAEA] px-10 py-10 text-[12px] text-neutral-500">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Triangle className="h-3.5 w-3.5 fill-black text-black" />
            <span>photon · PHTN.AI Console</span>
          </div>
          <div className="flex items-center gap-5">
            <a href="#">Docs</a>
            <a href="#">Changelog</a>
            <a href="#">Status</a>
            <span className="inline-flex items-center gap-1.5">
              <Dot color="#10B981" pulse />
              All systems normal
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
