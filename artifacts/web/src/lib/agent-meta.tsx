import {
  Eye,
  Search,
  FileText,
  ClipboardCheck,
  Cpu,
  Globe,
  GitBranch,
  Network,
  Activity,
  Wrench,
  Layers,
  Database,
  type LucideIcon,
} from "lucide-react";

export type AccentColor = "blue" | "purple" | "amber" | "emerald" | "rose" | "slate" | "indigo" | "teal";

export interface AgentMeta {
  label: string;
  Icon: LucideIcon;
  color: AccentColor;
  oneLine: string;
}

// Pre-resolved tailwind classes so the JIT scanner can see every utility.
export const ACCENT_CLASSES: Record<AccentColor, { iconBg: string; iconText: string }> = {
  blue:    { iconBg: "bg-blue-100",    iconText: "text-blue-600" },
  purple:  { iconBg: "bg-purple-100",  iconText: "text-purple-600" },
  amber:   { iconBg: "bg-amber-100",   iconText: "text-amber-600" },
  emerald: { iconBg: "bg-emerald-100", iconText: "text-emerald-600" },
  rose:    { iconBg: "bg-rose-100",    iconText: "text-rose-600" },
  slate:   { iconBg: "bg-slate-100",   iconText: "text-slate-600" },
  indigo:  { iconBg: "bg-indigo-100",  iconText: "text-indigo-600" },
  teal:    { iconBg: "bg-teal-100",    iconText: "text-teal-600" },
};

export const AGENT_META: Record<string, AgentMeta> = {
  // Accessibility
  site_crawler_agent: {
    label: "Site Crawler",
    Icon: Network,
    color: "blue",
    oneLine: "Discovers same-origin URLs from a seed via breadth-first crawl.",
  },
  site_auditor_agent: {
    label: "Site Auditor",
    Icon: Search,
    color: "purple",
    oneLine: "Audits every discovered page against WCAG 2.2 A/AA/AAA checks.",
  },
  aria_snapshot_agent: {
    label: "ARIA Snapshot",
    Icon: Eye,
    color: "blue",
    oneLine: "Loads the target URL in Chromium and captures a deep ARIA accessibility tree.",
  },
  a11y_analyzer_agent: {
    label: "A11y Analyzer",
    Icon: Search,
    color: "purple",
    oneLine: "Heuristically scores the snapshot against WCAG 2.2 AA rules.",
  },
  a11y_reporter_agent: {
    label: "A11y Reporter",
    Icon: FileText,
    color: "emerald",
    oneLine: "Renders a remediation report from the analyzer's findings.",
  },

  // Req → Design → Test
  requirements_generator_agent: {
    label: "Requirements",
    Icon: FileText,
    color: "blue",
    oneLine: "Drafts a DSP-shaped requirements.md from a feature brief, optionally seeded from a repo URL.",
  },
  design_generator_agent: {
    label: "Design + OpenAPI",
    Icon: Globe,
    color: "purple",
    oneLine: "Produces a design.md plus an OpenAPI 3.0 spec, citing REQ-/US- IDs.",
  },
  testcase_generator_agent: {
    label: "Test Cases",
    Icon: ClipboardCheck,
    color: "amber",
    oneLine: "Generates Gherkin acceptance scenarios per requirement, tagged for traceability.",
  },
  automation_generator_agent: {
    label: "JMX + Mock API",
    Icon: Cpu,
    color: "emerald",
    oneLine: "Produces a JMeter test plan, CSV fixtures, and a SoapUI MockAPI for offline execution.",
  },

  // PR Regression (placeholders to match the catalog scaffold)
  code_scanner_agent: {
    label: "Code Scanner",
    Icon: Database,
    color: "blue",
    oneLine: "Walks the repository and builds a structural inventory of modules, routes, schemas, tests.",
  },
  feature_extractor_agent: {
    label: "Feature Extractor",
    Icon: Layers,
    color: "purple",
    oneLine: "Extracts the feature graph from product docs and code.",
  },
  graph_builder_agent: {
    label: "Graph Builder",
    Icon: Network,
    color: "indigo",
    oneLine: "Stitches code + feature graphs into a unified PR impact graph.",
  },
  impact_scorer_agent: {
    label: "Impact Scorer",
    Icon: Activity,
    color: "amber",
    oneLine: "Scores each touched node for regression risk.",
  },
  regression_reporter_agent: {
    label: "Regression Reporter",
    Icon: FileText,
    color: "emerald",
    oneLine: "Renders the PR impact + risk report.",
  },
  gap_analyzer_agent: {
    label: "Gap Analyzer",
    Icon: Search,
    color: "teal",
    oneLine: "Identifies gaps between existing artifacts and the target spec.",
  },
};

export const PRODUCT_AGENT_ORDER: Record<string, string[]> = {
  accessibility: ["site_crawler_agent", "site_auditor_agent", "a11y_reporter_agent"],
  reqdsgn: [
    "code_scanner_agent",
    "requirements_generator_agent",
    "design_generator_agent",
    "testcase_generator_agent",
    "automation_generator_agent",
    "gap_analyzer_agent",
  ],
  prregression: [
    "code_scanner_agent",
    "feature_extractor_agent",
    "graph_builder_agent",
    "impact_scorer_agent",
    "regression_reporter_agent",
  ],
};

export function orderAgents<T extends { node_key: string }>(product: string, agents: T[]): T[] {
  const order = PRODUCT_AGENT_ORDER[product];
  if (!order) return agents;
  const byKey = new Map(agents.map((a) => [a.node_key, a]));
  const ordered = order.map((n) => byKey.get(n)).filter(Boolean) as T[];
  const extras = agents.filter((a) => !order.includes(a.node_key));
  return [...ordered, ...extras];
}

export function summarizePayload(agentName: string, payload: Record<string, unknown>): {
  reasoning: string;
  findings: string[];
  confidencePct?: number;
  preview?: { label: string; body: string }[];
} {
  const findings: string[] = [];
  const preview: { label: string; body: string }[] = [];
  let reasoning = AGENT_META[agentName]?.oneLine ?? "Agent executed.";
  let confidencePct: number | undefined;

  const usage = (payload.usage as Record<string, number> | undefined) ?? undefined;
  const model = payload.model as string | undefined;

  // requirements
  if (typeof payload.requirements_md === "string") {
    const md = payload.requirements_md;
    const reqs = (md.match(/^\s*REQ-\d+/gm) || []).length;
    const us = (md.match(/^\s*US-\d+/gm) || []).length;
    const lines = md.split("\n").length;
    findings.push(`Produced ${md.length.toLocaleString()}-char requirements.md (${lines} lines)`);
    if (reqs) findings.push(`${reqs} numbered requirements (REQ-001 …)`);
    if (us) findings.push(`${us} user stories (US-001 …)`);
    if ((payload.repo as { summary?: string } | undefined)?.summary)
      findings.push(`Repo prior-art: ${(payload.repo as { summary?: string }).summary}`);
    reasoning = "Parsed the feature brief, loaded the DSP requirements template as a system prompt, and produced a numbered requirements.md with explicit acceptance criteria + user stories.";
    preview.push({ label: "requirements.md (preview)", body: md.slice(0, 4000) });
    confidencePct = reqs >= 5 ? 95 : 80;
  }
  // design
  if (typeof payload.design_md === "string") {
    const md = payload.design_md;
    const oa = payload.openapi_json as { paths?: Record<string, unknown>; info?: { title?: string } } | undefined;
    const paths = oa?.paths ? Object.keys(oa.paths) : [];
    const mermaid = (md.match(/```mermaid/g) || []).length;
    findings.push(`Produced ${md.length.toLocaleString()}-char design.md`);
    if (paths.length) findings.push(`OpenAPI: ${paths.length} path${paths.length === 1 ? "" : "s"} — ${paths.slice(0, 3).join(", ")}${paths.length > 3 ? ", …" : ""}`);
    if (mermaid) findings.push(`${mermaid} mermaid sequence diagram${mermaid === 1 ? "" : "s"}`);
    reasoning = "Loaded the DSP design template plus API/DUTCHSPEC/PYTHON global specs and synthesized a design.md + OpenAPI 3.0 spec citing the requirements.";
    preview.push({ label: "design.md (preview)", body: md.slice(0, 4000) });
    if (oa) preview.push({ label: "openapi.json (preview)", body: JSON.stringify(oa, null, 2).slice(0, 3000) });
    confidencePct = paths.length ? 92 : 78;
  }
  // testcase
  if (typeof payload.testcases_md === "string") {
    const md = payload.testcases_md;
    const tcs = (md.match(/^\s*##?\s*TC-\d+|^TC-\d+/gm) || []).length;
    const gherkin = (md.match(/```gherkin/g) || []).length;
    findings.push(`Produced ${md.length.toLocaleString()}-char Test-<feature>.md`);
    if (tcs) findings.push(`${tcs} test case${tcs === 1 ? "" : "s"} (TC-001 …)`);
    if (gherkin) findings.push(`${gherkin} Gherkin scenario block${gherkin === 1 ? "" : "s"}`);
    reasoning = "Read requirements + design + OpenAPI and emitted rigorous Gherkin acceptance scenarios tagged for traceability to REQ-/US- IDs.";
    preview.push({ label: "Test-<feature>.md (preview)", body: md.slice(0, 4000) });
    confidencePct = gherkin >= 5 ? 93 : 80;
  }
  // automation
  if (typeof payload.jmx === "string") {
    const jmx = payload.jmx;
    const td = payload.test_data as Record<string, string> | undefined;
    const mock = payload.mock_api as string | undefined;
    const samplers = (jmx.match(/<HTTPSamplerProxy/g) || []).length;
    const threadGroups = (jmx.match(/<ThreadGroup\b/g) || []).length;
    findings.push(`JMX: ${jmx.length.toLocaleString()} bytes · ${threadGroups} ThreadGroup${threadGroups === 1 ? "" : "s"} · ${samplers} HTTP samplers`);
    if (td && Object.keys(td).length)
      findings.push(`CSV fixtures: ${Object.keys(td).join(", ")}`);
    if (mock) findings.push(`SoapUI MockAPI: ${mock.length.toLocaleString()} bytes`);
    reasoning = "Loaded the QAdutchspec JMX, CSV, mock + test-generation specs and produced a JMeter 5.x plan, CSV fixtures, and a SoapUI MockService scaffold so the plan runs offline.";
    preview.push({ label: "JMeter plan (preview)", body: jmx.slice(0, 3000) });
    if (td) {
      for (const [name, body] of Object.entries(td)) {
        preview.push({ label: `fixture: ${name}`, body: String(body).slice(0, 1500) });
      }
    }
    if (mock) preview.push({ label: "SoapUI mock (preview)", body: mock.slice(0, 3000) });
    confidencePct = samplers > 0 ? 90 : 70;
  }
  // code_scan
  if (typeof payload.code_scan_md === "string") {
    const md = payload.code_scan_md;
    const inv = payload.code_scan_inventory as Record<string, string[]> | undefined;
    const repo = payload.code_scan_repo as { owner?: string; repo?: string; file_count?: number } | undefined;
    findings.push(`Produced ${md.length.toLocaleString()}-char code_scan.md`);
    if (repo?.owner && repo?.repo) findings.push(`Repo: ${repo.owner}/${repo.repo} · ${repo.file_count ?? "?"} files indexed`);
    if (inv) {
      const summary = (["modules", "routes", "schemas", "tests", "configs", "docs"] as const)
        .map((k) => `${k}: ${(inv[k] || []).length}`)
        .join(" · ");
      findings.push(`Inventory — ${summary}`);
    }
    reasoning = "Pulled the repo tree + top-level manifests, bucketed files into modules/routes/schemas/tests, and asked the LLM to produce a structured code_scan.md for downstream stages.";
    preview.push({ label: "code_scan.md (preview)", body: md.slice(0, 4000) });
    confidencePct = repo?.file_count ? 90 : 70;
  }
  // gap_analysis
  if (typeof payload.gap_analysis_md === "string") {
    const md = payload.gap_analysis_md;
    const cov = payload.gap_coverage as
      | { requirements?: { pct?: number }; openapi_paths?: { pct?: number }; testcases?: { total?: number } }
      | undefined;
    findings.push(`Produced ${md.length.toLocaleString()}-char gap_analysis.md`);
    if (cov?.requirements?.pct !== undefined)
      findings.push(`Requirement coverage: ${cov.requirements.pct}%`);
    if (cov?.openapi_paths?.pct !== undefined)
      findings.push(`OpenAPI path coverage: ${cov.openapi_paths.pct}%`);
    if (cov?.testcases?.total !== undefined)
      findings.push(`Total test cases: ${cov.testcases.total}`);
    reasoning = "Cross-checked requirements, design, OpenAPI, test cases and code_scan to compute traceability and surface gaps the reviewer should act on.";
    preview.push({ label: "gap_analysis.md (preview)", body: md.slice(0, 4000) });
    confidencePct = cov?.requirements?.pct ?? 75;
  }
  // accessibility — site crawler
  if (Array.isArray(payload.pages) && (payload.discovered !== undefined || payload.visited !== undefined)) {
    const pages = payload.pages as unknown[];
    findings.push(`Discovered ${(payload.discovered as number | undefined)?.toLocaleString() ?? "?"} URLs, visited ${(payload.visited as number | undefined) ?? "?"}, queued ${pages.length} for audit`);
    if (payload.base_url) findings.push(`Seed: ${String(payload.base_url)}`);
    const skipped = payload.skipped_count as number | undefined;
    if (skipped) findings.push(`Skipped ${skipped} non-HTML / off-origin links`);
    reasoning = "BFS-crawled same-origin links from the seed, normalized URLs (strip fragment, trailing slash), and stopped at the configured page/depth cap.";
    confidencePct = pages.length > 0 ? 90 : 40;
  }
  // accessibility — site auditor
  if (Array.isArray(payload.audit_pages)) {
    const ap = payload.audit_pages as Array<{ score?: number; findings?: unknown[]; ok?: boolean }>;
    const overall = payload.overall as { avg_score?: number; wcag?: { A?: number; AA?: number; AAA?: number }; findings_total?: number } | undefined;
    const ok = ap.filter((p) => p.ok !== false).length;
    findings.push(`Audited ${ap.length} page${ap.length === 1 ? "" : "s"} (${ok} ok), ${overall?.findings_total ?? ap.reduce((s, p) => s + (p.findings?.length ?? 0), 0)} findings total`);
    if (overall?.avg_score !== undefined) findings.push(`Average score: ${overall.avg_score}/100`);
    if (overall?.wcag) findings.push(`WCAG pass-rate — A: ${overall.wcag.A}% · AA: ${overall.wcag.AA}% · AAA: ${overall.wcag.AAA}%`);
    reasoning = "Fetched each crawled URL, parsed it with BeautifulSoup, and ran 11 WCAG 2.2 checks classified by conformance level (A/AA/AAA) and severity.";
    confidencePct = overall?.avg_score;
  }
  // accessibility — aria snapshot
  if (payload.snapshot || payload.ax_tree) {
    const snap = (payload.snapshot ?? payload.ax_tree) as unknown;
    const sz = typeof snap === "string" ? snap.length : JSON.stringify(snap).length;
    findings.push(`Captured ARIA tree (${sz.toLocaleString()} bytes)`);
    if (payload.url) findings.push(`URL: ${String(payload.url)}`);
    reasoning = "Launched headless Chromium, navigated to the target URL, and serialized the full accessibility tree.";
  }
  // accessibility — analyzer
  if (Array.isArray(payload.violations)) {
    const vs = payload.violations as unknown[];
    findings.push(`${vs.length} violation${vs.length === 1 ? "" : "s"} flagged`);
    if (typeof payload.score === "number") findings.push(`Heuristic score: ${payload.score}/100`);
    reasoning = "Walked the ARIA tree and applied a rules pack derived from WCAG 2.2 AA.";
    confidencePct = typeof payload.score === "number" ? payload.score : undefined;
  }
  // accessibility — reporter
  if (typeof payload.report_md === "string") {
    findings.push(`Produced ${payload.report_md.length.toLocaleString()}-char remediation report`);
    preview.push({ label: "report.md (preview)", body: payload.report_md.slice(0, 4000) });
  }
  // skipped
  if (payload.reason && typeof payload.reason === "string") {
    findings.push(`Skipped: ${payload.reason}`);
  }
  // error
  if (payload.error) {
    findings.push(`Error: ${String(payload.error).slice(0, 200)}`);
  }
  // model / usage tag
  if (model || usage) {
    const u = usage
      ? ` · tokens ${usage.prompt_tokens ?? "?"}/${usage.completion_tokens ?? "?"} (total ${usage.total_tokens ?? "?"})`
      : "";
    findings.push(`Model: ${model ?? "n/a"}${u}`);
  }
  if (!findings.length) findings.push("Agent executed successfully.");
  return { reasoning, findings, confidencePct, preview };
}
