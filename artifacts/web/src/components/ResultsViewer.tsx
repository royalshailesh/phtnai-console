import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Download,
  FileText,
  Globe,
  ClipboardCheck,
  Cpu,
  Eye,
  Search,
  Code2,
  Table as TableIcon,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Info,
  ChevronRight,
  X,
  Copy,
  Check,
  ExternalLink,
  type LucideIcon,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import type { RunEvent } from "@/lib/api";

interface Props {
  product: string;
  events: RunEvent[];
  repoUrl?: string;
}

// Parse a github.com URL down to { owner, repo, branch } or return null.
function parseGitHubRepo(url: string | undefined): { owner: string; repo: string; branch: string } | null {
  if (!url) return null;
  const m = url.match(/^https?:\/\/github\.com\/([^/]+)\/([^/#?]+?)(?:\.git)?(?:\/|$)/i);
  if (!m) return null;
  return { owner: m[1], repo: m[2], branch: "HEAD" };
}

// Build a GitHub deep-link that lands the user on the offending line of code.
// We can't always know the source file (especially for accessibility runs over
// a live URL), so we use GitHub's code search scoped to the repo with the
// snippet as the query. GitHub will surface the matching file at the line.
function githubDeepLink(
  repo: { owner: string; repo: string; branch: string },
  snippet: string,
  line: number,
): string {
  const probe = (snippet || "").trim().slice(0, 80).replace(/\s+/g, " ");
  if (probe) {
    const q = encodeURIComponent(`${probe} repo:${repo.owner}/${repo.repo}`);
    return `https://github.com/search?q=${q}&type=code`;
  }
  // Last resort: open the repo tree so the user can navigate manually.
  return `https://github.com/${repo.owner}/${repo.repo}#L${line}`;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Tiny HTML syntax highlighter. Returns an HTML string safe to drop into
// dangerouslySetInnerHTML because we escape the source first, then re-wrap
// the already-escaped tokens with <span class=...>.
function highlightHtmlSnippet(src: string): string {
  const esc = escapeHtml(src);
  // Match an escaped tag: &lt;/?name ...&gt; (or self-closing /&gt;)
  return esc.replace(
    /(&lt;\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:=&quot;[^&]*&quot;)?)*)(\s*\/?&gt;)/g,
    (_full, lt: string, tag: string, attrs: string, gt: string) => {
      const attrsHl = attrs.replace(
        /(\s+)([\w:-]+)(=&quot;)([^&]*)(&quot;)/g,
        (_m: string, sp: string, name: string, eq: string, val: string, q: string) =>
          `${sp}<span class="text-amber-300">${name}</span>${eq}<span class="text-[#79D7A8]">${val}</span>${q}`,
      );
      return `<span class="text-[#FFFFFF]">${lt}</span><span class="text-rose-700">${tag}</span>${attrsHl}<span class="text-[#FFFFFF]">${gt}</span>`;
    },
  );
}

function HighlightedHtml({ code, className }: { code: string; className?: string }) {
  return (
    <code
      className={className}
      dangerouslySetInnerHTML={{ __html: highlightHtmlSnippet(code) }}
    />
  );
}

function CopyButton({ value, label = "Copy fix" }: { value: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      onClick={async (e) => {
        e.stopPropagation();
        try {
          await navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {
          /* clipboard blocked — ignore */
        }
      }}
      className="inline-flex items-center gap-1 px-2 py-1 rounded-sm border border-[#43B17F]/30 bg-[#141414] text-[#79D7A8] hover:bg-[#43B17F]/12 text-[12px] uppercase tracking-[0.18em] font-semibold transition-colors"
      aria-label={copied ? "Copied" : label}
    >
      {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
      <span>{copied ? "Copied" : label}</span>
    </button>
  );
}

// Index node_succeeded payloads by node name.
function indexPayloads(events: RunEvent[]): Record<string, Record<string, unknown>> {
  const out: Record<string, Record<string, unknown>> = {};
  for (const e of events) {
    if (!e.node) continue;
    if (e.event_type === "node_succeeded" || !out[e.node]) {
      out[e.node] = (e.payload as Record<string, unknown>) ?? {};
    }
  }
  return out;
}

export function ResultsViewer({ product, events, repoUrl }: Props) {
  const payloads = useMemo(() => indexPayloads(events), [events]);

  if (product === "reqdsgn") return <ReqdsgnResults payloads={payloads} />;
  if (product === "accessibility") return <AccessibilityResults payloads={payloads} repoUrl={repoUrl} />;
  return <GenericResults payloads={payloads} />;
}

const TABS_LIST_CLS = "w-full justify-start h-auto p-1 bg-[#141414] border border-[#222222] gap-1 rounded-sm";
const TABS_TRIGGER_CLS =
  "gap-1.5 data-[state=active]:bg-[#1A1A1A] data-[state=active]:text-[#FFFFFF] data-[state=active]:border data-[state=active]:border-[#333333] text-[#FFFFFF] hover:text-[#FFFFFF] px-3 rounded-sm";

// =====================================================================
// REQDSGN — 4 tabs
// =====================================================================

function ReqdsgnResults({ payloads }: { payloads: Record<string, Record<string, unknown>> }) {
  const req = payloads.requirements_generator_agent ?? {};
  const des = payloads.design_generator_agent ?? {};
  const tcs = payloads.testcase_generator_agent ?? {};
  const aut = payloads.automation_generator_agent ?? {};

  const scn = payloads.code_scanner_agent ?? {};
  const isCodebase =
    scn.scan_mode === "codebase" ||
    Array.isArray(tcs.per_file_testcases) ||
    Array.isArray(aut.playwright_specs);

  const tabs: { id: string; label: string; Icon: LucideIcon; ready: boolean; node: React.ReactNode }[] = isCodebase
    ? [
        { id: "scn", label: "Scanned Files", Icon: FileText,       ready: Array.isArray(scn.scanned_files),          node: <ScannedFilesTab payload={scn} /> },
        { id: "tcs", label: "Test Cases",    Icon: ClipboardCheck, ready: Array.isArray(tcs.per_file_testcases) || typeof tcs.testcases_md === "string", node: <PerFileTestCasesTab payload={tcs} /> },
        { id: "aut", label: "Playwright",    Icon: Cpu,            ready: Array.isArray(aut.playwright_specs),       node: <PlaywrightTab payload={aut} /> },
      ]
    : [
        { id: "req", label: "Requirements", Icon: FileText,       ready: typeof req.requirements_md === "string", node: <RequirementsTab payload={req} /> },
        { id: "des", label: "Design + API", Icon: Globe,          ready: typeof des.design_md === "string",       node: <DesignTab payload={des} /> },
        { id: "tcs", label: "Test Cases",   Icon: ClipboardCheck, ready: typeof tcs.testcases_md === "string",    node: <TestCasesTab payload={tcs} /> },
        { id: "aut", label: "Automation",   Icon: Cpu,            ready: typeof aut.jmx === "string",             node: <AutomationTab payload={aut} /> },
      ];

  const firstReady = tabs.find((t) => t.ready)?.id ?? "req";

  return (
    <Tabs defaultValue={firstReady} className="w-full">
      <TabsList className={TABS_LIST_CLS}>
        {tabs.map((t) => {
          const I = t.Icon;
          return (
            <TabsTrigger key={t.id} value={t.id} disabled={!t.ready} className={TABS_TRIGGER_CLS}>
              <I className="h-3.5 w-3.5" />
              <span className="text-xs font-medium">{t.label}</span>
              {!t.ready && <span className="text-[12px] text-[#FFFFFF] ml-1">pending</span>}
            </TabsTrigger>
          );
        })}
      </TabsList>
      {tabs.map((t) => (
        <TabsContent key={t.id} value={t.id} className="mt-4 focus:outline-none">
          {t.ready ? t.node : <EmptyState label={`${t.label} not produced yet`} />}
        </TabsContent>
      ))}
    </Tabs>
  );
}

function RequirementsTab({ payload }: { payload: Record<string, unknown> }) {
  const md = String(payload.requirements_md ?? "");
  const reqs = (md.match(/^\s*REQ-\d+/gm) || []).length;
  const us = (md.match(/^\s*US-\d+/gm) || []).length;
  return (
    <ArtifactPanel
      title="requirements.md"
      stats={[
        { label: "Requirements", value: String(reqs || "—") },
        { label: "User stories", value: String(us || "—") },
        { label: "Length", value: formatBytes(md.length) },
      ]}
      downloads={[{ filename: "requirements.md", content: md, mime: "text/markdown" }]}
      meta={payload}
    >
      <Markdown body={md} />
    </ArtifactPanel>
  );
}

function DesignTab({ payload }: { payload: Record<string, unknown> }) {
  const md = String(payload.design_md ?? "");
  const oa = payload.openapi_json as
    | { paths?: Record<string, Record<string, unknown>>; info?: { title?: string; version?: string } }
    | undefined;
  const paths = oa?.paths ? Object.entries(oa.paths) : [];

  const downloads = [
    { filename: "design.md", content: md, mime: "text/markdown" },
    ...(oa
      ? [{ filename: "openapi.json", content: JSON.stringify(oa, null, 2), mime: "application/json" }]
      : []),
  ];

  return (
    <ArtifactPanel
      title="design.md"
      stats={[
        { label: "API paths", value: String(paths.length || "—") },
        { label: "Title", value: oa?.info?.title ?? "—" },
        { label: "Length", value: formatBytes(md.length) },
      ]}
      downloads={downloads}
      meta={payload}
    >
      {paths.length > 0 && (
        <div className="mb-5 rounded-sm border border-[#222222] overflow-hidden">
          <div className="px-3 py-2 bg-[#141414] border-b border-[#222222] text-[13px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF] flex items-center gap-2">
            <Globe className="h-3 w-3" /> OpenAPI Routes ({paths.length})
          </div>
          <table className="w-full text-xs">
            <tbody>
              {paths.flatMap(([path, methods]) =>
                Object.entries(methods as Record<string, unknown>)
                  .filter(([m]) => ["get", "post", "put", "patch", "delete"].includes(m.toLowerCase()))
                  .map(([method, op]) => {
                    const o = op as { summary?: string; operationId?: string };
                    return (
                      <tr key={`${method}-${path}`} className="border-t border-[#222222] hover:bg-[#1A1A1A]">
                        <td className="px-3 py-2 w-20"><MethodBadge method={method} /></td>
                        <td className="px-3 py-2 font-mono text-[#FFFFFF]">{path}</td>
                        <td className="px-3 py-2 text-[#FFFFFF] truncate max-w-md">
                          {o?.summary ?? o?.operationId ?? ""}
                        </td>
                      </tr>
                    );
                  }),
              )}
            </tbody>
          </table>
        </div>
      )}
      <Markdown body={md} />
    </ArtifactPanel>
  );
}

function TestCasesTab({ payload }: { payload: Record<string, unknown> }) {
  const md = String(payload.testcases_md ?? "");
  const tcs = (md.match(/^\s*##?\s*TC-\d+|^TC-\d+/gm) || []).length;
  const gh = (md.match(/```gherkin/g) || []).length;
  const filename = (payload.filename as string) || "test-cases.md";
  return (
    <ArtifactPanel
      title={filename}
      stats={[
        { label: "Test cases", value: String(tcs || "—") },
        { label: "Gherkin blocks", value: String(gh || "—") },
        { label: "Length", value: formatBytes(md.length) },
      ]}
      downloads={[{ filename, content: md, mime: "text/markdown" }]}
      meta={payload}
    >
      <Markdown body={md} />
    </ArtifactPanel>
  );
}

function decodeXml(s: string): string {
  return s
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, "&");
}

function getStringProp(xml: string, name: string): string {
  const re = new RegExp(`<stringProp name="${name.replace(/\./g, "\\.")}">([\\s\\S]*?)<\\/stringProp>`);
  const m = xml.match(re);
  return m ? decodeXml(m[1]) : "";
}

function getBoolProp(xml: string, name: string): boolean {
  const re = new RegExp(`<boolProp name="${name.replace(/\./g, "\\.")}">([^<]+)<\\/boolProp>`);
  const m = xml.match(re);
  return m ? m[1].trim() === "true" : false;
}

interface SamplerArg {
  name: string;
  value: string;
  use_equals?: boolean;
}

function parseHttpArguments(xml: string): SamplerArg[] {
  const argsBlockMatch = xml.match(/<elementProp name="HTTPsampler\.Arguments"[\s\S]*?<collectionProp name="Arguments\.arguments">([\s\S]*?)<\/collectionProp>/);
  if (!argsBlockMatch) return [];
  const block = argsBlockMatch[1];
  const out: SamplerArg[] = [];
  const re = /<elementProp[^>]*elementType="HTTPArgument"[^>]*>([\s\S]*?)<\/elementProp>/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(block)) !== null) {
    const inner = m[1];
    out.push({
      name: getStringProp(inner, "Argument.name"),
      value: getStringProp(inner, "Argument.value"),
      use_equals: getBoolProp(inner, "HTTPArgument.use_equals"),
    });
  }
  return out;
}

function parseHeaders(xml: string): { name: string; value: string }[] {
  // Headers live in the sibling <hashTree><HeaderManager>… block, which our
  // capture regex already includes because it greedily consumes through the
  // sampler's trailing hashTree.
  const block = xml.match(/<HeaderManager\b[\s\S]*?<\/HeaderManager>/);
  if (!block) return [];
  const colMatch = block[0].match(/<collectionProp name="HeaderManager\.headers">([\s\S]*?)<\/collectionProp>/);
  if (!colMatch) return [];
  const out: { name: string; value: string }[] = [];
  const re = /<elementProp[^>]*elementType="Header"[^>]*>([\s\S]*?)<\/elementProp>/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(colMatch[1])) !== null) {
    out.push({
      name: getStringProp(m[1], "Header.name"),
      value: getStringProp(m[1], "Header.value"),
    });
  }
  return out;
}

function SamplerRow({ name, xml }: { name: string; xml: string }) {
  const [open, setOpen] = useState(false);
  const [showXml, setShowXml] = useState(false);
  const method = getStringProp(xml, "HTTPSampler.method");
  const path = getStringProp(xml, "HTTPSampler.path");
  const domain = getStringProp(xml, "HTTPSampler.domain");
  const port = getStringProp(xml, "HTTPSampler.port");
  const protocol = getStringProp(xml, "HTTPSampler.protocol");
  const postBodyRaw = getBoolProp(xml, "HTTPSampler.postBodyRaw");
  const args = parseHttpArguments(xml);
  const headers = parseHeaders(xml);

  // When postBodyRaw is true, JMeter stores the request body as a single
  // unnamed argument's value.
  const body = postBodyRaw && args.length > 0 ? args[0].value : "";
  const queryArgs = !postBodyRaw ? args : [];

  const fullUrl = domain
    ? `${protocol || "http"}://${domain}${port ? `:${port}` : ""}${path || ""}`
    : path || "";

  return (
    <li className="text-xs text-[#FFFFFF]">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full px-3 py-2 flex items-center gap-2 hover:bg-[#1A1A1A] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#E0B47C] text-left"
        aria-expanded={open}
      >
        <ChevronRight className={`h-3 w-3 text-[#FFFFFF] transition-transform ${open ? "rotate-90" : ""}`} />
        <span className="font-mono text-[#FFFFFF] truncate flex-shrink min-w-0">{name}</span>
        {method && <MethodBadge method={method} />}
        {path && <span className="font-mono text-[#FFFFFF] truncate flex-1 min-w-0">{path}</span>}
        <span className="ml-auto flex items-center gap-2 shrink-0 text-[12px] text-[#FFFFFF]">
          {queryArgs.length > 0 && <span>{queryArgs.length} param{queryArgs.length === 1 ? "" : "s"}</span>}
          {body && <span>body</span>}
          {headers.length > 0 && <span>{headers.length} header{headers.length === 1 ? "" : "s"}</span>}
        </span>
      </button>
      {open && (
        <div className="px-3 pb-3 pt-2 bg-[#1A1A1A]/60 border-t border-[#222222] space-y-3">
          <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13px]">
            {method && (<><span className="text-[#FFFFFF] uppercase tracking-wider">Method</span><span className="font-mono text-[#FFFFFF]">{method}</span></>)}
            {fullUrl && (<><span className="text-[#FFFFFF] uppercase tracking-wider">URL</span><span className="font-mono text-[#FFFFFF] break-all">{fullUrl}</span></>)}
          </div>

          {queryArgs.length > 0 && (
            <div>
              <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] mb-1">
                {method === "GET" ? "Query parameters" : "Form parameters"}
              </div>
              <div className="rounded-sm border border-[#222222] bg-[#141414] overflow-hidden">
                <table className="w-full text-[13px]">
                  <tbody>
                    {queryArgs.map((a, i) => (
                      <tr key={i} className={i > 0 ? "border-t border-[#222222]" : ""}>
                        <td className="px-2 py-1 font-mono text-[#FFFFFF] align-top w-1/3 break-all">{a.name}</td>
                        <td className="px-2 py-1 font-mono text-[#FFFFFF] break-all">{a.value || <span className="text-[#FFFFFF]">—</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {body && (
            <div>
              <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] mb-1">Request body</div>
              <pre className="text-[13px] font-mono text-[#FFFFFF] bg-[#141414] border border-[#222222] rounded-sm p-2 overflow-x-auto max-h-48 whitespace-pre-wrap break-all">{body}</pre>
            </div>
          )}

          {headers.length > 0 && (
            <div>
              <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] mb-1">Headers</div>
              <div className="rounded-sm border border-[#222222] bg-[#141414] overflow-hidden">
                <table className="w-full text-[13px]">
                  <tbody>
                    {headers.map((h, i) => (
                      <tr key={i} className={i > 0 ? "border-t border-[#222222]" : ""}>
                        <td className="px-2 py-1 font-mono text-[#FFFFFF] align-top w-1/3 break-all">{h.name}</td>
                        <td className="px-2 py-1 font-mono text-[#FFFFFF] break-all">{h.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div>
            <button
              type="button"
              onClick={() => setShowXml((s) => !s)}
              className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] hover:text-[#FFFFFF]"
            >
              {showXml ? "Hide" : "Show"} raw XML
            </button>
            {showXml && (
              <pre className="mt-1 text-[13px] font-mono text-[#FFFFFF] bg-[#141414] border border-[#222222] rounded-sm p-2 overflow-x-auto max-h-64">
                <HighlightedHtml code={xml} />
              </pre>
            )}
          </div>
        </div>
      )}
    </li>
  );
}

function AutomationTab({ payload }: { payload: Record<string, unknown> }) {
  const jmx = String(payload.jmx ?? "");
  const mock = String(payload.mock_api ?? "");
  const td = (payload.test_data as Record<string, string> | undefined) ?? {};
  const samplers: { name: string; xml: string }[] = [];
  {
    const re = /<HTTPSamplerProxy\b[^>]*testname="([^"]*)"[\s\S]*?<\/HTTPSamplerProxy>(?:\s*<hashTree>[\s\S]*?<\/hashTree>)?/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(jmx)) !== null) samplers.push({ name: m[1], xml: m[0] });
  }
  const threadGroups = [...jmx.matchAll(/<ThreadGroup[^>]*testname="([^"]*)"/g)].map((m) => m[1]);
  const jmxName = (payload.jmx_filename as string) || "plan.jmx";
  const mockName = (payload.mock_api_filename as string) || "mock-api.xml";

  const downloads = [
    { filename: jmxName, content: jmx, mime: "application/xml" },
    ...(mock ? [{ filename: mockName, content: mock, mime: "application/xml" }] : []),
    ...Object.entries(td).map(([n, b]) => ({ filename: n, content: String(b), mime: "text/csv" })),
  ];

  return (
    <ArtifactPanel
      title={jmxName}
      stats={[
        { label: "Thread groups", value: String(threadGroups.length || "—") },
        { label: "HTTP samplers", value: String(samplers.length || "—") },
        { label: "CSV fixtures", value: String(Object.keys(td).length || "—") },
        { label: "Total size", value: formatBytes(jmx.length + mock.length) },
      ]}
      downloads={downloads}
      meta={payload}
    >
      {samplers.length > 0 && (
        <div className="mb-5 rounded-sm border border-[#222222] overflow-hidden">
          <div className="px-3 py-2 bg-[#141414] border-b border-[#222222] text-[13px] font-semibold uppercase tracking-[0.22em] text-[#FFFFFF] flex items-center gap-2">
            <Cpu className="h-3 w-3" /> JMeter Samplers ({samplers.length})
          </div>
          <ul className="divide-y divide-[#222222]">
            {samplers.map((s, i) => (
              <SamplerRow key={i} name={s.name} xml={s.xml} />
            ))}
          </ul>
        </div>
      )}

      {Object.keys(td).length > 0 && (
        <div className="mb-5 space-y-3">
          {Object.entries(td).map(([name, body]) => (
            <CsvPreview key={name} name={name} body={String(body)} />
          ))}
        </div>
      )}

      <CodeBlock language="XML" body={jmx} label="JMeter plan (XML)" defaultOpen={false} />
      {mock && (
        <div className="mt-3">
          <CodeBlock language="XML" body={mock} label="SoapUI MockService (XML)" defaultOpen={false} />
        </div>
      )}
    </ArtifactPanel>
  );
}

// =====================================================================
// REQDSGN — codebase mode tabs
// =====================================================================

interface ScannedFile { path?: string; language?: string; content?: string; bytes?: number }

function ScannedFilesTab({ payload }: { payload: Record<string, unknown> }) {
  const files = (Array.isArray(payload.scanned_files) ? payload.scanned_files : []) as ScannedFile[];
  const notes = Array.isArray(payload.scan_notes)
    ? (payload.scan_notes as unknown[]).filter((n): n is string => typeof n === "string")
    : typeof payload.scan_notes === "string" && payload.scan_notes
      ? [payload.scan_notes]
      : [];
  const totalBytes = files.reduce((n, f) => n + (typeof f.bytes === "number" ? f.bytes : (f.content?.length ?? 0)), 0);

  return (
    <ArtifactPanel
      title="scanned source files"
      stats={[
        { label: "Files", value: String(files.length || "—") },
        { label: "Total size", value: formatBytes(totalBytes) },
      ]}
      downloads={[]}
      meta={payload}
    >
      {notes.length > 0 && (
        <ul className="text-xs text-[#FFFFFF] mb-4 space-y-1 list-disc pl-4">
          {notes.map((n, i) => <li key={i}>{n}</li>)}
        </ul>
      )}
      <div className="space-y-2">
        {files.map((f, i) => (
          <CodeBlock
            key={f.path ?? i}
            language={f.language || "text"}
            label={f.path || `file-${i}`}
            body={String(f.content ?? "")}
            defaultOpen={false}
          />
        ))}
      </div>
    </ArtifactPanel>
  );
}

interface PerFileTC { source_file?: string; filename?: string; content?: string }

function PerFileTestCasesTab({ payload }: { payload: Record<string, unknown> }) {
  const items = (Array.isArray(payload.per_file_testcases) ? payload.per_file_testcases : []) as PerFileTC[];
  const combined = typeof payload.testcases_md === "string" ? payload.testcases_md : "";

  const downloads: DownloadSpec[] = items
    .filter((it) => typeof it.filename === "string" && typeof it.content === "string")
    .map((it) => ({ filename: `test-cases/${it.filename}`, content: String(it.content), mime: "text/markdown" }));
  if (combined) downloads.unshift({ filename: "test-cases.md", content: combined, mime: "text/markdown" });

  return (
    <ArtifactPanel
      title="per-file test cases"
      stats={[
        { label: "Files", value: String(items.length || "—") },
        { label: "Combined size", value: formatBytes(combined.length) },
      ]}
      downloads={downloads}
      meta={payload}
    >
      {items.length > 0 ? (
        <div className="space-y-3">
          {items.map((it, i) => (
            <div key={it.filename ?? i} className="rounded-sm border border-[#222222] overflow-hidden">
              <div className="px-3 py-2 bg-[#141414] border-b border-[#222222] text-xs font-mono text-[#FFFFFF] flex items-center gap-2">
                <ClipboardCheck className="h-3 w-3" /> {it.source_file || it.filename}
              </div>
              <div className="p-3">
                <Markdown body={String(it.content ?? "")} />
              </div>
            </div>
          ))}
        </div>
      ) : (
        <Markdown body={combined} />
      )}
    </ArtifactPanel>
  );
}

interface PlaywrightSpec { filename?: string; content?: string }

function PlaywrightTab({ payload }: { payload: Record<string, unknown> }) {
  const specs = (Array.isArray(payload.playwright_specs) ? payload.playwright_specs : []) as PlaywrightSpec[];
  const config = typeof payload.playwright_config === "string" ? payload.playwright_config : "";

  const downloads: DownloadSpec[] = [];
  if (config) downloads.push({ filename: "playwright.config.ts", content: config, mime: "text/plain" });
  for (const s of specs) {
    if (typeof s.filename === "string" && typeof s.content === "string")
      downloads.push({ filename: s.filename.replace(/^\/+/, ""), content: s.content, mime: "text/plain" });
  }

  return (
    <ArtifactPanel
      title="playwright suite"
      stats={[
        { label: "Spec files", value: String(specs.length || "—") },
        { label: "Config", value: config ? "✓" : "—" },
      ]}
      downloads={downloads}
      meta={payload}
    >
      {config && (
        <div className="mb-3">
          <CodeBlock language="TS" label="playwright.config.ts" body={config} defaultOpen={false} />
        </div>
      )}
      <div className="space-y-2">
        {specs.map((s, i) => (
          <CodeBlock
            key={s.filename ?? i}
            language="TS"
            label={s.filename || `spec-${i}.spec.ts`}
            body={String(s.content ?? "")}
            defaultOpen={specs.length === 1}
          />
        ))}
      </div>
    </ArtifactPanel>
  );
}

// =====================================================================
// ACCESSIBILITY
// =====================================================================

interface PageAudit {
  url: string;
  ok?: boolean;
  title?: string;
  score?: number;
  findings?: Finding[];
  checks?: { A?: { pass: number; total: number }; AA?: { pass: number; total: number }; AAA?: { pass: number; total: number } };
  snapshot_chars?: number;
  elapsed_ms?: number;
  error?: string;
}
interface OverallA11y {
  pages_count?: number;
  ok_count?: number;
  avg_score?: number;
  wcag?: { A: number; AA: number; AAA: number };
  findings_total?: number;
  by_severity?: Record<string, number>;
}

function AccessibilityResults({ payloads, repoUrl }: { payloads: Record<string, Record<string, unknown>>; repoUrl?: string }) {
  const crawl = payloads.site_crawler_agent ?? {};
  const audit = payloads.site_auditor_agent ?? {};
  const rep = payloads.a11y_reporter_agent ?? {};

  // Prefer auditor's audit_pages (cleanest source); reporter mirrors them.
  const auditPages = ((audit.audit_pages || rep.audit_pages) as PageAudit[] | undefined) ?? [];
  const overall = ((audit.overall || rep.overall) as OverallA11y | undefined) ?? {};
  const baseUrl = (audit.base_url || crawl.base_url || rep.base_url || "—") as string;
  const reportMd = typeof rep.report_md === "string" ? (rep.report_md as string) : "";

  // Multi-page path (new). Fall back to legacy single-URL view if pipeline is the old one.
  if (auditPages.length > 0) {
    return <MultiPageA11y baseUrl={baseUrl} pages={auditPages} overall={overall} reportMd={reportMd} crawl={crawl} repoUrl={repoUrl} />;
  }

  // ---- Legacy single-URL fallback (kept so old runs still render). ----
  const snap = payloads.aria_snapshot_agent ?? {};
  const ana = payloads.a11y_analyzer_agent ?? {};
  const score = typeof ana.score === "number" ? (ana.score as number) : typeof rep.score === "number" ? (rep.score as number) : undefined;
  const findings = (ana.findings || rep.findings || []) as Finding[];
  const url = (ana.url || rep.url || snap.url || "—") as string;

  const tabs: { id: string; label: string; Icon: LucideIcon; ready: boolean; node: React.ReactNode }[] = [
    { id: "overview", label: "Overview", Icon: Eye, ready: true, node: <A11yOverview url={url} score={score} findings={findings} /> },
    { id: "findings", label: `Findings (${findings.length})`, Icon: Search, ready: findings.length > 0, node: <A11yFindings findings={findings} /> },
    {
      id: "report", label: "Report", Icon: FileText, ready: !!reportMd,
      node: (
        <ArtifactPanel title="report.md" stats={[{ label: "Length", value: formatBytes(reportMd.length) }]}
          downloads={[{ filename: "report.md", content: reportMd, mime: "text/markdown" }]} meta={rep}>
          <Markdown body={reportMd} />
        </ArtifactPanel>
      ),
    },
  ];

  return (
    <Tabs defaultValue="overview" className="w-full">
      <TabsList className={TABS_LIST_CLS}>
        {tabs.map((t) => {
          const I = t.Icon;
          return (
            <TabsTrigger key={t.id} value={t.id} disabled={!t.ready} className={TABS_TRIGGER_CLS}>
              <I className="h-3.5 w-3.5" />
              <span className="text-xs font-medium">{t.label}</span>
            </TabsTrigger>
          );
        })}
      </TabsList>
      {tabs.map((t) => (
        <TabsContent key={t.id} value={t.id} className="mt-4 focus:outline-none">
          {t.ready ? t.node : <EmptyState label={`${t.label} not produced yet`} />}
        </TabsContent>
      ))}
    </Tabs>
  );
}

const SEVERITY_OPTIONS = ["Critical", "High", "Medium", "Low"] as const;
type SeverityKey = (typeof SEVERITY_OPTIONS)[number];

const LEVEL_TAB_IDS = ["level-a", "level-aa", "level-aaa", "pages"] as const;
type LevelTabId = (typeof LEVEL_TAB_IDS)[number];
const LVL_TO_TAB: Record<string, LevelTabId> = {
  A: "level-a", AA: "level-aa", AAA: "level-aaa", PAGES: "pages",
};
const TAB_TO_LVL: Record<LevelTabId, string> = {
  "level-a": "A", "level-aa": "AA", "level-aaa": "AAA", "pages": "pages",
};

function parseSeverityParam(raw: string | null): Set<SeverityKey> {
  const out = new Set<SeverityKey>();
  if (!raw) return out;
  const valid = new Set<string>(SEVERITY_OPTIONS);
  for (const part of raw.split(",")) {
    const t = part.trim();
    if (!t) continue;
    const cap = t.charAt(0).toUpperCase() + t.slice(1).toLowerCase();
    if (valid.has(cap)) out.add(cap as SeverityKey);
  }
  return out;
}

function parseLevelParam(raw: string | null): LevelTabId {
  if (!raw) return "level-a";
  const trimmed = raw.trim();
  const upper = trimmed.toUpperCase();
  if (LVL_TO_TAB[upper]) return LVL_TO_TAB[upper];
  if ((LEVEL_TAB_IDS as readonly string[]).includes(trimmed)) return trimmed as LevelTabId;
  return "level-a";
}

// Sync severity / search / level filters with the URL search string so the
// view is shareable + bookmarkable. Discrete actions (severity toggle, level
// tab change, clear all) push a new history entry so browser back/forward
// steps between filter states. Search typing uses replaceState during the
// keystroke burst and then pushes a single history entry once the user pauses
// (debounced commit) so back/forward also walks through prior search states
// without flooding history with one entry per character.
function useUrlFilterState() {
  const readParams = () => {
    if (typeof window === "undefined") return new URLSearchParams();
    return new URLSearchParams(window.location.search);
  };

  const [severityFilter, setSeverityFilter] = useState<Set<SeverityKey>>(() =>
    parseSeverityParam(readParams().get("sev"))
  );
  const [searchQuery, setSearchQuery] = useState<string>(() => readParams().get("q") ?? "");
  const [activeTab, setActiveTabState] = useState<LevelTabId>(() =>
    parseLevelParam(readParams().get("lvl"))
  );

  // Re-sync state when the user uses browser back/forward.
  useEffect(() => {
    const onPop = () => {
      const sp = readParams();
      setSeverityFilter(parseSeverityParam(sp.get("sev")));
      setSearchQuery(sp.get("q") ?? "");
      setActiveTabState(parseLevelParam(sp.get("lvl")));
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const writeUrl = useCallback(
    (mut: (sp: URLSearchParams) => void, mode: "replace" | "push") => {
      if (typeof window === "undefined") return;
      const sp = new URLSearchParams(window.location.search);
      mut(sp);
      const qs = sp.toString();
      const next = `${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`;
      if (mode === "push") window.history.pushState({}, "", next);
      else window.history.replaceState({}, "", next);
    },
    []
  );

  const toggleSeverity = useCallback(
    (s: SeverityKey) => {
      setSeverityFilter((prev) => {
        const next = new Set(prev);
        if (next.has(s)) next.delete(s);
        else next.add(s);
        // Discrete user action — push a new history entry so back/forward
        // walks through prior severity selections.
        writeUrl((sp) => {
          if (next.size === 0) sp.delete("sev");
          else sp.set("sev", Array.from(next).join(","));
        }, "push");
        return next;
      });
    },
    [writeUrl]
  );

  // Bulk severity setter — used by preset application to replace the entire
  // selection in one shot. Pushes a history entry so back/forward steps
  // between preset applications.
  const setSeverityFilterUrl = useCallback(
    (next: Set<SeverityKey>) => {
      setSeverityFilter(new Set(next));
      writeUrl((sp) => {
        if (next.size === 0) sp.delete("sev");
        else sp.set("sev", Array.from(next).join(","));
      }, "push");
    },
    [writeUrl]
  );

  // Per-burst history strategy for the search input:
  //   * The first keystroke of a burst pushes a brand-new history entry with
  //     the in-progress value (so the prior filter state — including the
  //     previous `q` value — is preserved on the back stack).
  //   * Subsequent keystrokes within the burst replace that entry in place
  //     (so we don't flood history with one entry per character).
  //   * A 500ms idle timer ends the burst — the next keystroke starts a new
  //     burst and pushes another entry.
  // Net effect: back/forward walks between meaningful committed query states
  // (initial → "alt" → "alt text" → …), never producing duplicate adjacent
  // entries.
  const searchBurstActive = useRef(false);
  const searchBurstTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    return () => {
      if (searchBurstTimer.current) clearTimeout(searchBurstTimer.current);
    };
  }, []);

  const setSearchQueryUrl = useCallback(
    (q: string) => {
      setSearchQuery(q);
      if (typeof window === "undefined") return;
      const currentQ = new URLSearchParams(window.location.search).get("q") ?? "";
      // No-op writes (e.g. programmatic set to the same value) shouldn't
      // touch history at all.
      if (q !== currentQ) {
        const mode: "push" | "replace" = searchBurstActive.current ? "replace" : "push";
        searchBurstActive.current = true;
        writeUrl((sp) => {
          if (!q) sp.delete("q");
          else sp.set("q", q);
        }, mode);
      }
      if (searchBurstTimer.current) clearTimeout(searchBurstTimer.current);
      searchBurstTimer.current = setTimeout(() => {
        searchBurstTimer.current = null;
        searchBurstActive.current = false;
      }, 500);
    },
    [writeUrl]
  );

  const setActiveTab = useCallback(
    (tab: string) => {
      const t = (LEVEL_TAB_IDS as readonly string[]).includes(tab) ? (tab as LevelTabId) : "level-a";
      setActiveTabState(t);
      writeUrl((sp) => {
        // Level A is the default — drop the param so the canonical URL stays clean.
        if (t === "level-a") sp.delete("lvl");
        else sp.set("lvl", TAB_TO_LVL[t]);
      }, "push");
    },
    [writeUrl]
  );

  const clearFilters = useCallback(() => {
    setSeverityFilter(new Set());
    setSearchQuery("");
    if (searchBurstTimer.current) {
      clearTimeout(searchBurstTimer.current);
      searchBurstTimer.current = null;
    }
    searchBurstActive.current = false;
    writeUrl((sp) => {
      sp.delete("sev");
      sp.delete("q");
    }, "push");
  }, [writeUrl]);

  return {
    severityFilter,
    searchQuery,
    activeTab,
    toggleSeverity,
    setSeverityFilter: setSeverityFilterUrl,
    setSearchQuery: setSearchQueryUrl,
    setActiveTab,
    clearFilters,
  };
}

function findingMatches(f: Finding, severities: Set<SeverityKey>, query: string): boolean {
  if (severities.size > 0) {
    const sev = (f.severity || "Low").toLowerCase();
    const want = new Set(Array.from(severities).map((s) => s.toLowerCase()));
    if (!want.has(sev)) return false;
  }
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const haystack = [
    f.id,
    f.problem,
    f.selector,
    f.where,
    f.snippet,
    typeof f.fix === "string" ? f.fix : f.fix?.summary,
    typeof f.fix === "object" ? f.fix?.how_to_fix : "",
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
  return haystack.includes(q);
}

type A11yTabId = "level-a" | "level-aa" | "level-aaa" | "pages";

interface A11yPreset {
  id: string;
  name: string;
  severities: SeverityKey[];
  query: string;
  tab: A11yTabId;
  builtIn?: boolean;
}

const PRESETS_STORAGE_KEY = "phtn:a11y:filter-presets:v1";

const BUILT_IN_PRESETS: A11yPreset[] = [
  {
    id: "builtin:blockers",
    name: "Blockers only",
    severities: ["Critical", "High"],
    query: "",
    tab: "level-a",
    builtIn: true,
  },
];

function loadUserPresets(): A11yPreset[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(PRESETS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((p): p is A11yPreset =>
      p && typeof p === "object" && typeof p.id === "string" && typeof p.name === "string"
        && Array.isArray(p.severities) && typeof p.query === "string" && typeof p.tab === "string"
    );
  } catch {
    return [];
  }
}

function saveUserPresets(presets: A11yPreset[]) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(PRESETS_STORAGE_KEY, JSON.stringify(presets));
  } catch {
    // ignore quota / disabled storage
  }
}

function presetMatches(p: A11yPreset, severities: Set<SeverityKey>, query: string, tab: A11yTabId): boolean {
  if (p.tab !== tab) return false;
  if (p.query.trim() !== query.trim()) return false;
  if (p.severities.length !== severities.size) return false;
  for (const s of p.severities) if (!severities.has(s)) return false;
  return true;
}

function MultiPageA11y({
  baseUrl, pages, overall, reportMd, crawl, repoUrl,
}: {
  baseUrl: string;
  pages: PageAudit[];
  overall: OverallA11y;
  reportMd: string;
  crawl: Record<string, unknown>;
  repoUrl?: string;
}) {
  const [selected, setSelected] = useState<PageAudit | null>(null);
  const {
    severityFilter,
    searchQuery,
    activeTab,
    toggleSeverity,
    setSeverityFilter,
    setSearchQuery,
    setActiveTab,
    clearFilters,
  } = useUrlFilterState();
  const [userPresets, setUserPresets] = useState<A11yPreset[]>(() => loadUserPresets());
  const discovered = (crawl.discovered as number | undefined) ?? pages.length;
  const visited = (crawl.visited as number | undefined) ?? pages.length;

  useEffect(() => {
    saveUserPresets(userPresets);
  }, [userPresets]);
  const filterActive = severityFilter.size > 0 || searchQuery.trim().length > 0;

  const applyPreset = (p: A11yPreset) => {
    setSeverityFilter(new Set(p.severities));
    setSearchQuery(p.query);
    setActiveTab(p.tab);
  };

  const savePreset = () => {
    if (typeof window === "undefined") return;
    const raw = window.prompt("Name this preset", "");
    if (raw === null) return;
    const name = raw.trim();
    if (!name) return;
    const preset: A11yPreset = {
      id: `user:${Date.now().toString(36)}:${Math.random().toString(36).slice(2, 7)}`,
      name,
      severities: Array.from(severityFilter),
      query: searchQuery,
      tab: activeTab,
    };
    setUserPresets((prev) => {
      const filtered = prev.filter((p) => p.name.toLowerCase() !== name.toLowerCase());
      return [...filtered, preset];
    });
  };

  const deletePreset = (id: string) => {
    setUserPresets((prev) => prev.filter((p) => p.id !== id));
  };

  const allPresets = useMemo(() => [...BUILT_IN_PRESETS, ...userPresets], [userPresets]);
  const activePresetId = useMemo(() => {
    const m = allPresets.find((p) => presetMatches(p, severityFilter, searchQuery, activeTab));
    return m?.id ?? null;
  }, [allPresets, severityFilter, searchQuery, activeTab]);

  // Count findings per level across all pages for tab badges, honoring the active filter
  const counts = { A: 0, AA: 0, AAA: 0 } as Record<"A" | "AA" | "AAA", number>;
  let totalMatched = 0;
  for (const p of pages) {
    for (const f of (p.findings ?? []) as Finding[]) {
      if (!findingMatches(f, severityFilter, searchQuery)) continue;
      const lv = (f.wcag_level || "A") as "A" | "AA" | "AAA";
      if (lv in counts) counts[lv] += 1;
      totalMatched += 1;
    }
  }

  // Primary tabs are WCAG-level-first per Senthil spec. Dashboard is lifted
  // out as an always-visible header summary; Pages stays as a secondary tab
  // for per-URL drilldown; the Report download is exposed alongside (and
  // separately via the Export HTML/PDF buttons on the run-launcher).
  const tabs: { id: A11yTabId; label: string; Icon: LucideIcon; ready: boolean; node: React.ReactNode }[] = [
    {
      id: "level-a", label: `Level A (${counts.A})`, Icon: AlertTriangle, ready: true,
      node: <A11yLevelAggregate pages={pages} level="A" severities={severityFilter} query={searchQuery} />,
    },
    {
      id: "level-aa", label: `Level AA (${counts.AA})`, Icon: AlertTriangle, ready: true,
      node: <A11yLevelAggregate pages={pages} level="AA" severities={severityFilter} query={searchQuery} />,
    },
    {
      id: "level-aaa", label: `Level AAA (${counts.AAA})`, Icon: AlertTriangle, ready: true,
      node: <A11yLevelAggregate pages={pages} level="AAA" severities={severityFilter} query={searchQuery} />,
    },
    {
      id: "pages", label: `Pages (${pages.length})`, Icon: FileText, ready: pages.length > 0,
      node: <A11yPagesList pages={pages} onSelect={setSelected} severities={severityFilter} query={searchQuery} />,
    },
  ];

  return (
    <>
      {/* Always-visible site summary header (replaces the old Dashboard tab) */}
      <div className="mb-5">
        <A11yDashboard baseUrl={baseUrl} overall={overall} discovered={discovered} visited={visited} pages={pages} />
      </div>

      <A11yFilterBar
        severityFilter={severityFilter}
        searchQuery={searchQuery}
        onToggleSeverity={toggleSeverity}
        onSearchChange={setSearchQuery}
        onClear={clearFilters}
        filterActive={filterActive}
        totalMatched={totalMatched}
        presets={allPresets}
        activePresetId={activePresetId}
        onApplyPreset={applyPreset}
        onSavePreset={savePreset}
        onDeletePreset={deletePreset}
      />

      <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <div className="flex items-end justify-between gap-3 flex-wrap">
          <TabsList className={TABS_LIST_CLS}>
            {tabs.map((t) => {
              const I = t.Icon;
              return (
                <TabsTrigger key={t.id} value={t.id} disabled={!t.ready} className={TABS_TRIGGER_CLS}>
                  <I className="h-3.5 w-3.5" />
                  <span className="text-xs font-medium">{t.label}</span>
                </TabsTrigger>
              );
            })}
          </TabsList>
          {reportMd && (
            <a
              href={`data:text/markdown;charset=utf-8,${encodeURIComponent(reportMd)}`}
              download="report.md"
              className="text-[13px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] hover:text-[#FFFFFF] flex items-center gap-1.5 mb-1"
            >
              <FileText className="h-3.5 w-3.5" /> report.md
            </a>
          )}
        </div>
        {tabs.map((t) => (
          <TabsContent key={t.id} value={t.id} className="mt-4 focus:outline-none">
            {t.ready ? t.node : <EmptyState label={`${t.label} not produced yet`} />}
          </TabsContent>
        ))}
      </Tabs>
      <Sheet open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        <SheetContent side="right" className="w-full sm:max-w-2xl bg-[#141414] border-l border-[#222222] text-[#FFFFFF] overflow-y-auto">
          {selected && <A11yPageDetail page={selected} severities={severityFilter} query={searchQuery} repoUrl={repoUrl} />}
        </SheetContent>
      </Sheet>
    </>
  );
}

function WcagBar({ level, pct }: { level: string; pct: number }) {
  const color = pct >= 90 ? "bg-[#43B17F]" : pct >= 70 ? "bg-[#E0B47C]" : "bg-red-500";
  const text  = pct >= 90 ? "text-[#79D7A8]" : pct >= 70 ? "text-[#FFFFFF]" : "text-red-300";
  return (
    <div>
      <div className="flex items-baseline justify-between mb-1">
        <div className="text-[13px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF]">Level {level}</div>
        <div className={`text-lg font-bold tabular-nums ${text}`}>{pct}%</div>
      </div>
      <div className="h-2 rounded-sm bg-[#222222] overflow-hidden">
        <div className={`h-full ${color} transition-all`} style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} />
      </div>
    </div>
  );
}

function A11yDashboard({
  baseUrl, overall, discovered, visited, pages,
}: {
  baseUrl: string;
  overall: OverallA11y;
  discovered: number;
  visited: number;
  pages: PageAudit[];
}) {
  const wcag = overall.wcag ?? { A: 0, AA: 0, AAA: 0 };
  const sev = overall.by_severity ?? {};
  const avg = overall.avg_score ?? 0;
  const avgColor = avg >= 90 ? "text-[#79D7A8]" : avg >= 70 ? "text-[#FFFFFF]" : "text-red-300";

  return (
    <div className="space-y-4">
      <div className="grid md:grid-cols-3 gap-4">
        <div className="rounded-md border border-[#222222] p-5 bg-[#141414]">
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-3">Site</div>
          <div className="font-mono text-xs text-[#FFFFFF] break-all mb-3">{baseUrl}</div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div><div className="text-xl font-bold text-[#FFFFFF] tabular-nums">{discovered}</div><div className="text-[12px] uppercase tracking-[0.18em] text-[#FFFFFF]">Discovered</div></div>
            <div><div className="text-xl font-bold text-[#FFFFFF] tabular-nums">{visited}</div><div className="text-[12px] uppercase tracking-[0.18em] text-[#FFFFFF]">Visited</div></div>
            <div><div className="text-xl font-bold text-[#FFFFFF] tabular-nums">{pages.length}</div><div className="text-[12px] uppercase tracking-[0.18em] text-[#FFFFFF]">Audited</div></div>
          </div>
        </div>
        <div className="rounded-md border border-[#222222] p-5 bg-[#141414] flex flex-col items-center justify-center">
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-3">Avg Score</div>
          <div className={`text-5xl font-bold tabular-nums ${avgColor}`}>{avg}</div>
          <div className="text-xs text-[#FFFFFF] mt-2">across {overall.ok_count ?? pages.length} pages</div>
        </div>
        <div className="rounded-md border border-[#222222] p-5 bg-[#141414]">
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-3">Findings</div>
          <div className="text-3xl font-bold text-[#FFFFFF] tabular-nums mb-3">{overall.findings_total ?? 0}</div>
          <div className="grid grid-cols-2 gap-1.5 text-xs">
            {(["Critical", "High", "Medium", "Low"] as const).map((s) => (
              <div key={s} className="flex justify-between font-mono">
                <span className="text-[#FFFFFF]">{s}</span>
                <span className="text-[#FFFFFF] tabular-nums">{sev[s] ?? 0}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="rounded-md border border-[#222222] p-5 bg-[#141414] space-y-4">
        <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">WCAG 2.2 Conformance</div>
        <WcagBar level="A"   pct={wcag.A   ?? 0} />
        <WcagBar level="AA"  pct={wcag.AA  ?? 0} />
        <WcagBar level="AAA" pct={wcag.AAA ?? 0} />
        <div className="text-[13px] text-[#FFFFFF] pt-2 border-t border-[#222222]">
          Pass-rate = (checks passed across all pages) / (checks evaluated). Level AAA includes contrast/target-size checks that require visual verification.
        </div>
      </div>
    </div>
  );
}

function A11yPagesList({
  pages, onSelect, severities, query,
}: {
  pages: PageAudit[];
  onSelect: (p: PageAudit) => void;
  severities: Set<SeverityKey>;
  query: string;
}) {
  const filterActive = severities.size > 0 || query.trim().length > 0;
  return (
    <div className="rounded-md border border-[#222222] overflow-hidden bg-[#141414]">
      <table className="w-full text-xs">
        <thead>
          <tr>
            <th className="px-3 py-2 text-left bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]">Score</th>
            <th className="px-3 py-2 text-left bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]">Page</th>
            <th className="px-3 py-2 text-right bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]">
              {filterActive ? "Matched / Total" : "Findings"}
            </th>
            <th className="px-3 py-2 text-right bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]">Latency</th>
            <th className="px-3 py-2 text-right bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]"></th>
          </tr>
        </thead>
        <tbody>
          {pages.map((p, i) => {
            const s = p.score ?? 0;
            const color = !p.ok ? "text-red-300" : s >= 90 ? "text-[#79D7A8]" : s >= 70 ? "text-[#FFFFFF]" : "text-red-300";
            const all = (p.findings ?? []) as Finding[];
            const matched = filterActive ? all.filter((f) => findingMatches(f, severities, query)).length : all.length;
            return (
              <tr key={i}
                className="border-b border-[#222222] last:border-0 hover:bg-[#1A1A1A] cursor-pointer transition-colors"
                onClick={() => onSelect(p)}
              >
                <td className={`px-3 py-2 font-mono font-semibold tabular-nums ${color}`}>{p.ok === false ? "—" : s}</td>
                <td className="px-3 py-2 font-mono text-[#FFFFFF]">
                  <div className="truncate max-w-md" title={p.url}>{p.url}</div>
                  {p.title && <div className="text-[12px] text-[#FFFFFF] truncate max-w-md">{p.title}</div>}
                </td>
                <td className="px-3 py-2 text-right font-mono text-[#FFFFFF] tabular-nums">
                  {filterActive ? (
                    <span>
                      <span className={matched > 0 ? "text-[#FFFFFF] font-semibold" : "text-[#FFFFFF]"}>{matched}</span>
                      <span className="text-[#FFFFFF]"> / {all.length}</span>
                    </span>
                  ) : (
                    all.length
                  )}
                </td>
                <td className="px-3 py-2 text-right font-mono text-[#FFFFFF] tabular-nums">{p.elapsed_ms ?? 0}ms</td>
                <td className="px-3 py-2 text-right text-[#FFFFFF] text-[13px]">Open →</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function A11yFilterBar({
  severityFilter, searchQuery, onToggleSeverity, onSearchChange, onClear, filterActive, totalMatched,
  presets, activePresetId, onApplyPreset, onSavePreset, onDeletePreset,
}: {
  severityFilter: Set<SeverityKey>;
  searchQuery: string;
  onToggleSeverity: (s: SeverityKey) => void;
  onSearchChange: (q: string) => void;
  onClear: () => void;
  filterActive: boolean;
  totalMatched: number;
  presets: A11yPreset[];
  activePresetId: string | null;
  onApplyPreset: (p: A11yPreset) => void;
  onSavePreset: () => void;
  onDeletePreset: (id: string) => void;
}) {
  return (
    <div className="mb-4 rounded-md border border-[#222222] bg-[#141414] p-3 space-y-2.5">
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mr-1">Presets</span>
      {presets.map((p) => {
        const active = activePresetId === p.id;
        return (
          <span
            key={p.id}
            className={`group inline-flex items-center rounded-full border text-[13px] font-semibold uppercase tracking-[0.12em] transition-colors ${
              active
                ? "border-[#E0B47C] bg-[rgba(224,180,124,0.12)] text-[#E0B47C]"
                : "border-[#222222] bg-[#141414] text-[#FFFFFF] hover:border-[#333333] hover:text-[#FFFFFF]"
            }`}
          >
            <button
              type="button"
              onClick={() => onApplyPreset(p)}
              aria-pressed={active}
              className="pl-2.5 pr-2 py-1 flex items-center gap-1.5"
              title={`${p.severities.length ? p.severities.join(", ") : "Any severity"}${p.query ? ` · "${p.query}"` : ""} · ${p.tab}`}
            >
              {p.builtIn && <span className="h-1.5 w-1.5 rounded-full bg-[#E0B47C]" />}
              {p.name}
            </button>
            {!p.builtIn && (
              <button
                type="button"
                onClick={() => onDeletePreset(p.id)}
                aria-label={`Delete preset ${p.name}`}
                className="pr-2 pl-0.5 py-1 text-[#FFFFFF] hover:text-red-300"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </span>
        );
      })}
      <button
        type="button"
        onClick={onSavePreset}
        disabled={!filterActive}
        className="ml-1 px-2.5 py-1 rounded-full border border-dashed border-[#333333] text-[13px] uppercase tracking-[0.12em] font-semibold text-[#FFFFFF] hover:border-[#E0B47C] hover:text-[#FFFFFF] disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:border-[#333333] disabled:hover:text-[#FFFFFF]"
        title={filterActive ? "Save current filters as a preset" : "Adjust filters to enable saving"}
      >
        + Save preset
      </button>
    </div>
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex items-center gap-1.5 flex-wrap">
        <span className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mr-1">Severity</span>
        {SEVERITY_OPTIONS.map((s) => {
          const active = severityFilter.has(s);
          const meta = SEV_META[s.toLowerCase()] ?? SEV_META.low;
          return (
            <button
              key={s}
              type="button"
              onClick={() => onToggleSeverity(s)}
              aria-pressed={active}
              className={`px-2.5 py-1 rounded-sm border text-[13px] font-semibold uppercase tracking-[0.12em] flex items-center gap-1.5 transition-colors ${
                active ? meta.cls : "border-[#222222] bg-[#141414] text-[#FFFFFF] hover:border-[#333333] hover:text-[#FFFFFF]"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
              {s}
            </button>
          );
        })}
      </div>
      <div className="flex-1 min-w-[200px] relative">
        <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#FFFFFF] pointer-events-none" />
        <Input
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search findings (check id, problem, selector, snippet)…"
          aria-label="Search findings"
          className="h-9 pl-8 pr-8 text-xs"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => onSearchChange("")}
            aria-label="Clear search"
            className="absolute right-2 top-1/2 -translate-y-1/2 text-[#FFFFFF] hover:text-[#FFFFFF]"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
      {filterActive && (
        <>
          <div className="text-[13px] font-mono text-[#FFFFFF] tabular-nums">
            <span className="font-semibold text-[#FFFFFF]">{totalMatched}</span> matched
          </div>
          <button
            type="button"
            onClick={onClear}
            className="text-[13px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] hover:text-[#FFFFFF] flex items-center gap-1"
          >
            <X className="h-3 w-3" /> Clear
          </button>
        </>
      )}
    </div>
    </div>
  );
}

function A11yPageDetail({
  page, severities, query, repoUrl,
}: {
  page: PageAudit;
  severities: Set<SeverityKey>;
  query: string;
  repoUrl?: string;
}) {
  const allFindings = page.findings ?? [];
  const filterActive = severities.size > 0 || query.trim().length > 0;
  const findings = filterActive
    ? allFindings.filter((f) => findingMatches(f, severities, query))
    : allFindings;
  const checks = page.checks ?? {};
  const groups: Record<"A" | "AA" | "AAA", Finding[]> = { A: [], AA: [], AAA: [] };
  for (const f of findings) {
    const lv = (f.wcag_level || "A") as "A" | "AA" | "AAA";
    if (lv in groups) groups[lv].push(f);
  }
  const firstWithFindings = (["A", "AA", "AAA"] as const).find((lv) => groups[lv].length > 0) ?? "A";

  return (
    <div className="space-y-5 py-2">
      <SheetHeader>
        <SheetTitle className="text-[#FFFFFF] text-base font-semibold break-all">{page.title || page.url}</SheetTitle>
        <SheetDescription className="font-mono text-xs break-all text-[#FFFFFF]">{page.url}</SheetDescription>
      </SheetHeader>
      {page.ok === false ? (
        <div className="rounded-sm border border-red-500/30 bg-red-500/10 text-red-300 text-xs p-3 font-mono">
          {page.error || "fetch failed"}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-sm border border-[#222222] bg-[#141414] p-3">
              <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] mb-1">Score</div>
              <div className="text-3xl font-bold tabular-nums text-[#FFFFFF]">{page.score ?? 0}</div>
            </div>
            <div className="rounded-sm border border-[#222222] bg-[#141414] p-3">
              <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF] mb-1">Snapshot</div>
              <div className="text-xs font-mono text-[#FFFFFF]">{formatBytes(page.snapshot_chars ?? 0)} · {page.elapsed_ms ?? 0}ms</div>
            </div>
          </div>
          <div className="rounded-sm border border-[#222222] bg-[#141414] p-3 space-y-2">
            <div className="text-[12px] uppercase tracking-[0.18em] font-semibold text-[#FFFFFF]">WCAG pass-rate</div>
            {(["A", "AA", "AAA"] as const).map((lvl) => {
              const c = (checks as Record<string, { pass: number; total: number } | undefined>)[lvl] ?? { pass: 0, total: 0 };
              const pct = c.total ? Math.round((100 * c.pass) / c.total) : 0;
              return (
                <div key={lvl} className="flex items-center gap-3">
                  <div className="text-[13px] font-mono w-10 text-[#FFFFFF]">{lvl}</div>
                  <div className="flex-1 h-1.5 rounded-sm bg-[#222222] overflow-hidden">
                    <div className={`h-full ${pct >= 90 ? "bg-[#43B17F]" : pct >= 70 ? "bg-[#E0B47C]" : "bg-red-500"}`} style={{ width: `${pct}%` }} />
                  </div>
                  <div className="text-xs font-mono tabular-nums w-20 text-right text-[#FFFFFF]">{c.pass}/{c.total} · {pct}%</div>
                </div>
              );
            })}
          </div>
          <div>
            <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-2">
              Findings ({findings.length}) — grouped by WCAG level
            </div>
            {findings.length === 0 ? (
              <div className="rounded-sm border border-dashed border-[#222222] text-xs text-[#FFFFFF] p-3 bg-[#141414]">No failed checks on this page.</div>
            ) : (
              <Tabs defaultValue={firstWithFindings} className="w-full">
                <TabsList className={TABS_LIST_CLS}>
                  {(["A", "AA", "AAA"] as const).map((lv) => (
                    <TabsTrigger key={lv} value={lv} className={TABS_TRIGGER_CLS} disabled={groups[lv].length === 0}>
                      <span className="text-xs font-semibold">Level {lv}</span>
                      <Badge variant="outline" className="ml-1 text-[12px] font-mono border-[#222222] text-[#FFFFFF] bg-[#141414]">
                        {groups[lv].length}
                      </Badge>
                    </TabsTrigger>
                  ))}
                </TabsList>
                {(["A", "AA", "AAA"] as const).map((lv) => (
                  <TabsContent key={lv} value={lv} className="mt-3 space-y-2 focus:outline-none">
                    {groups[lv].length === 0 ? (
                      <div className="text-xs text-[#FFFFFF] p-3 bg-[#141414] rounded-sm border border-dashed border-[#222222]">
                        No Level {lv} findings on this page.
                      </div>
                    ) : (
                      groups[lv].map((f, i) => <FindingCard key={i} finding={f} index={i + 1} repoUrl={repoUrl} />)
                    )}
                  </TabsContent>
                ))}
              </Tabs>
            )}
          </div>
        </>
      )}
    </div>
  );
}

interface FindingFix {
  summary?: string;
  how_to_fix?: string;
  before?: string | null;
  after?: string | null;
}

interface Finding {
  severity?: string;
  where?: string;
  problem?: string;
  fix?: string | FindingFix;
  wcag_level?: string;
  selector?: string;
  snippet?: string;
  line?: number;
  id?: string;
}

const SEV_META: Record<string, { cls: string; dot: string; Icon: LucideIcon }> = {
  critical: { cls: "border-red-500/30 bg-red-500/10 text-red-300",            dot: "bg-red-500",     Icon: XCircle },
  high:     { cls: "border-orange-500/30 bg-orange-500/10 text-orange-300",   dot: "bg-orange-500",  Icon: AlertTriangle },
  medium:   { cls: "border-[#E0B47C]/30 bg-[#E0B47C]/10 text-[#E0B47C]",     dot: "bg-[#E0B47C]",   Icon: AlertTriangle },
  low:      { cls: "border-[#444444]/60 bg-[#2A2A2A] text-[#FFFFFF]",         dot: "bg-[#9A9A9A]",   Icon: Info },
  info:     { cls: "border-[#222222] bg-[#1A1A1A] text-[#FFFFFF]",           dot: "bg-[#555555]",   Icon: Info },
};

function normalizeFix(fix: Finding["fix"], snippet: string): Required<FindingFix> {
  if (fix && typeof fix === "object") {
    return {
      summary: fix.summary || "",
      how_to_fix: fix.how_to_fix || "",
      before: fix.before ?? snippet ?? "",
      after: fix.after ?? "",
    };
  }
  return { summary: "", how_to_fix: typeof fix === "string" ? fix : "", before: snippet || "", after: "" };
}

function FindingCard({ finding, index, pageUrl, repoUrl }: { finding: Finding; index: number; pageUrl?: string; repoUrl?: string }) {
  const [open, setOpen] = useState(false);
  const sev = (finding.severity || "low").toLowerCase();
  const m = SEV_META[sev] ?? SEV_META.low;
  const I = m.Icon;
  const sel = finding.selector || finding.where || "";
  const line = finding.line || 0;
  const snippet = finding.snippet || "";
  const fix = normalizeFix(finding.fix, snippet);
  const panelId = `finding-${finding.id || "x"}-${index}`;
  const repo = parseGitHubRepo(repoUrl);
  const lineHref = repo ? githubDeepLink(repo, snippet, line) : null;
  const copyValue = fix.after || fix.before || "";
  return (
    <div className={`rounded-sm border ${m.cls} overflow-hidden`}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={panelId}
        className="w-full px-3 py-2.5 flex items-start gap-3 text-left hover:bg-[#141414]/50 transition-colors"
      >
        <span className={`mt-1 h-1.5 w-1.5 rounded-full ${m.dot} shrink-0`} />
        <I className="h-4 w-4 mt-0.5 shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-0.5 flex-wrap">
            <span className="text-[12px] uppercase tracking-[0.18em] font-bold opacity-80">{finding.severity || "Low"}</span>
            <span className="text-[12px] uppercase tracking-[0.18em] font-bold text-[#FFFFFF]">#{index}</span>
            {finding.id && <code className="text-[12px] font-mono text-[#FFFFFF]">{finding.id}</code>}
            {sel && <code className="text-[12px] font-mono text-[#FFFFFF] truncate max-w-xs">{sel}</code>}
            {line > 0 && (
              lineHref ? (
                <a
                  href={lineHref}
                  target="_blank"
                  rel="noreferrer noopener"
                  onClick={(e) => e.stopPropagation()}
                  className="text-[12px] font-mono text-[#ECBB68] hover:underline inline-flex items-center gap-0.5"
                  title={`Find this element in ${repo!.owner}/${repo!.repo} on GitHub`}
                >
                  line {line} <ExternalLink className="h-2.5 w-2.5" />
                </a>
              ) : (
                <span className="text-[12px] font-mono text-[#FFFFFF]">line {line}</span>
              )
            )}
          </div>
          <div className="text-sm font-medium text-[#FFFFFF]">{finding.problem}</div>
          {pageUrl && (
            <div className="text-[12px] font-mono text-[#FFFFFF] truncate mt-0.5" title={pageUrl}>
              on {pageUrl}
            </div>
          )}
        </div>
        <ChevronRight className={`h-4 w-4 text-[#FFFFFF] shrink-0 mt-1 transition-transform ${open ? "rotate-90" : ""}`} />
      </button>
      {open && (
        <div id={panelId} className="border-t border-[#222222] bg-[#141414] grid md:grid-cols-2 gap-px">
          <div className="bg-[#1A1A1A] p-3">
            <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-2 flex items-center gap-1.5 flex-wrap">
              <Code2 className="h-3 w-3 text-red-500" />
              <span>Before</span>
              {line > 0 && (
                lineHref ? (
                  <a
                    href={lineHref}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="font-mono normal-case tracking-normal text-[#ECBB68] hover:underline inline-flex items-center gap-0.5"
                    title={`Open in ${repo!.owner}/${repo!.repo}`}
                  >
                    · line {line} <ExternalLink className="h-2.5 w-2.5" />
                  </a>
                ) : (
                  <span className="font-mono normal-case tracking-normal text-[#FFFFFF]">· line {line}</span>
                )
              )}
              {fix.before && (
                <span className="ml-auto">
                  <CopyButton value={fix.before} label="Copy" />
                </span>
              )}
            </div>
            {fix.before ? (
              <pre className="text-[13px] font-mono text-[#FFFFFF] bg-[#141414] p-2.5 rounded-sm border border-[#222222] overflow-x-auto max-h-48 whitespace-pre-wrap break-all leading-relaxed">
                <HighlightedHtml code={fix.before} />
              </pre>
            ) : (
              <div className="text-xs text-[#FFFFFF] italic p-2.5">No element snippet (page-level check).</div>
            )}
          </div>
          <div className="bg-[#43B17F]/12 p-3 space-y-2">
            <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] flex items-center gap-1.5 flex-wrap">
              <CheckCircle2 className="h-3 w-3 text-[#79D7A8]" />
              <span>After {fix.after ? "(suggested)" : ""}</span>
              {copyValue && (
                <span className="ml-auto">
                  <CopyButton value={copyValue} label={fix.after ? "Copy fix" : "Copy"} />
                </span>
              )}
            </div>
            {fix.after ? (
              <pre className="text-[13px] font-mono text-[#79D7A8] bg-[#141414] p-2.5 rounded-sm border border-[#43B17F]/30 overflow-x-auto max-h-48 whitespace-pre-wrap break-all leading-relaxed">
                <HighlightedHtml code={fix.after} />
              </pre>
            ) : (
              <div className="text-xs text-[#FFFFFF] italic p-2.5 bg-[#141414] border border-dashed border-[#222222] rounded-sm">
                No auto-repair available for this check — apply the guidance below.
              </div>
            )}
            <div>
              {fix.summary && (
                <div className="text-sm font-semibold text-[#FFFFFF] mb-0.5">{fix.summary}</div>
              )}
              <div className="text-xs text-[#FFFFFF] leading-relaxed">{fix.how_to_fix || "—"}</div>
            </div>
            <div className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF] pt-1 border-t border-[#43B17F]/20">
              <span className="font-semibold">WCAG</span>{" "}
              <span className="font-mono text-[#FFFFFF] normal-case tracking-normal">Level {finding.wcag_level || "A"}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ---- Run-wide aggregation by WCAG level ----
type AggFinding = Finding & { pageUrl: string };

function A11yLevelAggregate({
  pages, level, severities, query,
}: {
  pages: PageAudit[];
  level: "A" | "AA" | "AAA";
  severities: Set<SeverityKey>;
  query: string;
}) {
  const filterActive = severities.size > 0 || query.trim().length > 0;
  const all: AggFinding[] = [];
  for (const p of pages) {
    for (const f of (p.findings ?? []) as Finding[]) {
      if ((f.wcag_level || "A") !== level) continue;
      if (!findingMatches(f, severities, query)) continue;
      all.push({ ...f, pageUrl: p.url });
    }
  }
  if (all.length === 0) {
    if (filterActive) {
      return (
        <div className="rounded-sm border border-dashed border-[#222222] bg-[#1A1A1A] p-4 text-xs text-[#FFFFFF]">
          No Level {level} findings match the current filter.
        </div>
      );
    }
    return (
      <div className="rounded-sm border border-dashed border-[#43B17F]/30 bg-[#43B17F]/12 p-4 text-xs text-[#79D7A8]">
        No Level {level} findings across any audited page. ✓
      </div>
    );
  }
  // Group by check id
  const groups = new Map<string, AggFinding[]>();
  for (const f of all) {
    const k = f.id || "unknown";
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(f);
  }
  const groupList = Array.from(groups.entries()).sort((a, b) => b[1].length - a[1].length);

  return (
    <div className="space-y-3">
      <div className="text-[13px] text-[#FFFFFF]">
        <span className="font-semibold text-[#FFFFFF]">{all.length}</span> Level {level} finding{all.length !== 1 ? "s" : ""}{" "}
        across <span className="font-semibold text-[#FFFFFF]">{new Set(all.map((f) => f.pageUrl)).size}</span> page(s),
        grouped by check id.
      </div>
      {groupList.map(([checkId, items]) => (
        <A11yCheckGroup key={checkId} checkId={checkId} items={items} />
      ))}
    </div>
  );
}

function A11yCheckGroup({ checkId, items }: { checkId: string; items: AggFinding[] }) {
  const [open, setOpen] = useState(false);
  const sev = (items[0]?.severity || "low").toLowerCase();
  const m = SEV_META[sev] ?? SEV_META.low;
  const problem = items[0]?.problem || checkId;
  const panelId = `group-${checkId}`;
  return (
    <div className="rounded-md border border-[#222222] bg-[#141414] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={panelId}
        className="w-full px-4 py-3 flex items-center gap-3 text-left hover:bg-[#1A1A1A] transition-colors"
      >
        <span className={`h-2 w-2 rounded-full ${m.dot} shrink-0`} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <code className="text-[13px] font-mono text-[#FFFFFF] font-semibold">{checkId}</code>
            <span className="text-[12px] uppercase tracking-[0.18em] font-bold text-[#FFFFFF]">
              {items[0]?.severity || "Low"}
            </span>
            <span className="text-[12px] font-mono text-[#FFFFFF]">
              {items.length} instance{items.length !== 1 ? "s" : ""}
            </span>
          </div>
          <div className="text-sm text-[#FFFFFF] mt-0.5 truncate">{problem}</div>
        </div>
        <ChevronRight className={`h-4 w-4 text-[#FFFFFF] shrink-0 transition-transform ${open ? "rotate-90" : ""}`} />
      </button>
      {open && (
        <div id={panelId} className="border-t border-[#222222] p-3 space-y-2 bg-[#1A1A1A]/40">
          {items.map((f, i) => (
            <FindingCard key={i} finding={f} index={i + 1} pageUrl={f.pageUrl} />
          ))}
        </div>
      )}
    </div>
  );
}

function A11yOverview({ url, score, findings }: { url: string; score?: number; findings: Finding[] }) {
  const sev = countBySeverity(findings);
  const scoreColor = score == null ? "text-[#FFFFFF]" : score >= 90 ? "text-[#79D7A8]" : score >= 70 ? "text-[#FFFFFF]" : "text-red-300";
  const ringColor = score == null ? "stroke-[#333333]" : score >= 90 ? "stroke-[#43B17F]" : score >= 70 ? "stroke-[#E0B47C]" : "stroke-red-500";
  const dash = score != null ? (score / 100) * 251.2 : 0;

  return (
    <div className="grid md:grid-cols-3 gap-4">
      <div className="rounded-md border border-[#222222] p-5 flex flex-col items-center justify-center bg-[#141414]">
        <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-3">Score</div>
        <div className="relative h-28 w-28">
          <svg className="h-28 w-28 -rotate-90" viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="40" strokeWidth="8" className="stroke-[#2A2A2A] fill-none" />
            <circle cx="50" cy="50" r="40" strokeWidth="8" strokeLinecap="round"
              className={`fill-none transition-all ${ringColor}`} strokeDasharray={`${dash} 251.2`} />
          </svg>
          <div className="absolute inset-0 grid place-items-center">
            <div className={`text-3xl font-bold tabular-nums ${scoreColor}`}>{score ?? "—"}</div>
          </div>
        </div>
        <div className="text-xs text-[#FFFFFF] mt-2">WCAG 2.2 AA heuristic</div>
      </div>

      <div className="md:col-span-2 rounded-md border border-[#222222] p-5 bg-[#141414]">
        <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF] mb-3">Target</div>
        <div className="font-mono text-sm text-[#FFFFFF] break-all mb-4">{url}</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <SevTile label="Critical" count={sev.critical} cls="bg-red-500/10 text-red-300 border-red-500/30" />
          <SevTile label="High" count={sev.high} cls="bg-orange-500/10 text-orange-300 border-orange-500/30" />
          <SevTile label="Medium" count={sev.medium} cls="bg-violet-500/10 text-violet-300 border-violet-500/30" />
          <SevTile label="Low" count={sev.low} cls="bg-[#2A2A2A] text-[#FFFFFF] border-[#444444]/60" />
        </div>
      </div>
    </div>
  );
}

function SevTile({ label, count, cls }: { label: string; count: number; cls: string }) {
  return (
    <div className={`rounded-sm border px-3 py-2 ${cls}`}>
      <div className="text-2xl font-bold tabular-nums leading-tight">{count}</div>
      <div className="text-[12px] uppercase tracking-[0.22em] font-semibold opacity-80">{label}</div>
    </div>
  );
}

function A11yFindings({ findings }: { findings: Finding[] }) {
  return (
    <div className="space-y-2">
      {findings.map((f, i) => (
        <FindingRow key={i} finding={f} />
      ))}
    </div>
  );
}

function FindingRow({ finding }: { finding: Finding }) {
  const sev = (finding.severity || "low").toLowerCase();
  const meta: Record<string, { cls: string; Icon: LucideIcon }> = {
    critical: { cls: "border-red-500/30 bg-red-500/10",         Icon: XCircle },
    high:     { cls: "border-orange-500/30 bg-orange-500/10",   Icon: AlertTriangle },
    medium:   { cls: "border-violet-500/30 bg-violet-500/10",   Icon: AlertTriangle },
    low:      { cls: "border-[#444444]/60 bg-[#2A2A2A]",        Icon: Info },
  };
  const m = meta[sev] ?? meta.low;
  const I = m.Icon;
  return (
    <div className={`rounded-sm border ${m.cls} p-3.5`}>
      <div className="flex items-start gap-3">
        <I className="h-4 w-4 mt-0.5 shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="outline" className="text-[12px] uppercase tracking-[0.22em] font-bold border-[#222222] text-[#FFFFFF] bg-[#141414]">
              {finding.severity || "Low"}
            </Badge>
            {finding.where && <span className="text-xs font-mono text-[#FFFFFF]">{finding.where}</span>}
          </div>
          <div className="text-sm font-medium text-[#FFFFFF]">{finding.problem}</div>
          {finding.fix && (
            <div className="mt-1.5 text-xs text-[#FFFFFF] flex items-start gap-1.5">
              <CheckCircle2 className="h-3 w-3 mt-0.5 text-[#79D7A8] shrink-0" />
              <span>{typeof finding.fix === "string" ? finding.fix : (finding.fix?.summary || finding.fix?.how_to_fix || "")}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function countBySeverity(findings: Finding[]) {
  const out = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const f of findings) {
    const s = (f.severity || "low").toLowerCase();
    if (s in out) out[s as keyof typeof out] += 1;
    else out.low += 1;
  }
  return out;
}

// =====================================================================
// GENERIC fallback
// =====================================================================

function GenericResults({ payloads }: { payloads: Record<string, Record<string, unknown>> }) {
  const entries = Object.entries(payloads);
  if (entries.length === 0) return <EmptyState label="No outputs yet" />;
  return (
    <div className="space-y-3">
      {entries.map(([node, p]) => (
        <ArtifactPanel key={node} title={node} stats={[]}
          downloads={[{ filename: `${node}.json`, content: JSON.stringify(p, null, 2), mime: "application/json" }]} meta={p}>
          <CodeBlock language="JSON" body={JSON.stringify(p, null, 2)} label="payload" defaultOpen />
        </ArtifactPanel>
      ))}
    </div>
  );
}

// =====================================================================
// Shared primitives
// =====================================================================

interface DownloadSpec { filename: string; content: string; mime: string }

function ArtifactPanel({
  title,
  stats,
  downloads,
  meta,
  children,
}: {
  title: string;
  stats: { label: string; value: string }[];
  downloads: DownloadSpec[];
  meta: Record<string, unknown>;
  children: React.ReactNode;
}) {
  const usage = meta.usage as { total_tokens?: number } | undefined;
  const latency = typeof meta.latency_ms === "number" ? (meta.latency_ms as number) : undefined;
  const model = typeof meta.model === "string" ? (meta.model as string) : undefined;

  return (
    <div className="rounded-md border border-[#222222] bg-[#1A1A1A] overflow-hidden">
      <div className="px-4 py-3 border-b border-[#222222] flex items-center justify-between gap-3 flex-wrap bg-[#141414]">
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="h-4 w-4 text-[#FFFFFF] shrink-0" />
          <span className="font-mono text-sm font-semibold text-[#FFFFFF] truncate">{title}</span>
        </div>
        <div className="flex items-center gap-1.5 flex-wrap">
          {downloads.map((d) => (
            <Button
              key={d.filename}
              variant="outline"
              size="sm"
              onClick={() => downloadBlob(d.filename, d.content, d.mime)}
              className="h-8 gap-1.5 text-xs rounded-sm bg-[#141414] border-[#222222] text-[#FFFFFF] hover:bg-[#1A1A1A] hover:border-[#333333] hover:text-[#FFFFFF]"
            >
              <Download className="h-3 w-3 text-[#FFFFFF]" />
              <span className="font-mono">{d.filename}</span>
              <span className="text-[12px] text-[#FFFFFF] ml-1">{formatBytes(d.content.length)}</span>
            </Button>
          ))}
        </div>
      </div>

      {(stats.length > 0 || model || latency || usage) && (
        <div className="px-4 py-2.5 border-b border-[#222222] bg-[#141414] flex items-center gap-x-5 gap-y-1.5 flex-wrap text-[13px]">
          {stats.map((s) => (
            <div key={s.label} className="flex items-baseline gap-1.5">
              <span className="uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">{s.label}</span>
              <span className="font-mono text-[#FFFFFF] font-medium">{s.value}</span>
            </div>
          ))}
          {model && (
            <div className="flex items-baseline gap-1.5">
              <span className="uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">Model</span>
              <span className="font-mono text-[#FFFFFF]">{model}</span>
            </div>
          )}
          {usage?.total_tokens != null && (
            <div className="flex items-baseline gap-1.5">
              <span className="uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">Tokens</span>
              <span className="font-mono text-[#FFFFFF] tabular-nums">{usage.total_tokens.toLocaleString()}</span>
            </div>
          )}
          {latency != null && (
            <div className="flex items-baseline gap-1.5">
              <span className="uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">Latency</span>
              <span className="font-mono text-[#FFFFFF] tabular-nums">{(latency / 1000).toFixed(1)}s</span>
            </div>
          )}
        </div>
      )}

      <div className="p-4">{children}</div>
    </div>
  );
}

function Markdown({ body }: { body: string }) {
  const cleaned = body.replace(/^\s*```(?:markdown|md)?\s*\n/, "").replace(/\n```\s*$/, "");
  return (
    <div className="prose prose-sm max-w-none
      prose-headings:font-bold prose-headings:tracking-tight prose-headings:text-[#FFFFFF]
      prose-h1:text-xl prose-h1:mb-3 prose-h1:pb-2 prose-h1:border-b prose-h1:border-[#222222]
      prose-h2:text-base prose-h2:mt-6 prose-h2:mb-2
      prose-h3:text-sm prose-h3:uppercase prose-h3:tracking-[0.22em] prose-h3:text-[#FFFFFF]
      prose-p:text-[#FFFFFF]
      prose-code:text-[0.85em] prose-code:bg-[#1A1A1A] prose-code:text-[#FFFFFF] prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-code:before:hidden prose-code:after:hidden prose-code:font-mono
      prose-pre:bg-[#1A1A1A] prose-pre:border prose-pre:border-[#222222] prose-pre:text-[#FFFFFF] prose-pre:text-xs prose-pre:rounded-sm
      prose-table:text-xs prose-table:my-3
      prose-th:bg-[#1A1A1A] prose-th:font-semibold prose-th:text-[#FFFFFF] prose-th:border prose-th:border-[#222222] prose-th:px-3 prose-th:py-1.5
      prose-td:border prose-td:border-[#222222] prose-td:px-3 prose-td:py-1.5 prose-td:text-[#FFFFFF]
      prose-a:text-[#FFFFFF] prose-a:no-underline hover:prose-a:underline
      prose-strong:text-[#FFFFFF]
      prose-ul:my-2 prose-li:my-0.5 prose-li:text-[#FFFFFF]
      prose-blockquote:border-l-[#E0B47C] prose-blockquote:not-italic prose-blockquote:text-[#FFFFFF]
    ">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{cleaned}</ReactMarkdown>
    </div>
  );
}

function CodeBlock({
  body,
  language,
  label,
  defaultOpen = false,
}: {
  body: string;
  language: string;
  label: string;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="rounded-sm border border-[#222222] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full px-3 py-2 bg-[#141414] hover:bg-[#1A1A1A] border-b border-[#222222] text-left flex items-center justify-between gap-2 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Code2 className="h-3.5 w-3.5 text-[#FFFFFF]" />
          <span className="text-xs font-semibold text-[#FFFFFF]">{label}</span>
          <Badge variant="outline" className="text-[12px] font-mono border-[#222222] text-[#FFFFFF] bg-[#141414]">{language}</Badge>
          <span className="text-[12px] text-[#FFFFFF] tabular-nums">{formatBytes(body.length)}</span>
        </div>
        <span className="text-[13px] text-[#FFFFFF]">{open ? "Hide" : "Show"}</span>
      </button>
      {open && (
        <pre className="bg-[#1A1A1A] text-[#FFFFFF] text-[13px] p-3 overflow-x-auto max-h-96 leading-relaxed font-mono">
          <code>{body}</code>
        </pre>
      )}
    </div>
  );
}

function CsvPreview({ name, body }: { name: string; body: string }) {
  const lines = body.split(/\r?\n/).filter((l) => l.length > 0);
  const rows = lines.slice(0, 11).map((l) => l.split(","));
  const [header, ...data] = rows;
  if (!header) return null;
  return (
    <div className="rounded-sm border border-[#222222] overflow-hidden">
      <div className="px-3 py-2 bg-[#141414] border-b border-[#222222] flex items-center gap-2">
        <TableIcon className="h-3.5 w-3.5 text-[#FFFFFF]" />
        <span className="text-xs font-mono font-semibold text-[#FFFFFF]">{name}</span>
        <span className="text-[12px] text-[#FFFFFF]">· {lines.length - 1} rows</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr>
              {header.map((h, i) => (
                <th key={i} className="px-3 py-1.5 text-left bg-[#141414] font-semibold text-[#FFFFFF] border-b border-[#222222]">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.map((row, ri) => (
              <tr key={ri} className="border-b border-[#222222] last:border-0">
                {row.map((c, ci) => (
                  <td key={ci} className="px-3 py-1.5 font-mono text-[#FFFFFF]">{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lines.length > 11 && (
        <div className="px-3 py-1.5 text-[12px] text-[#FFFFFF] bg-[#141414] border-t border-[#222222]">
          showing first 10 of {lines.length - 1} rows — download for full file
        </div>
      )}
    </div>
  );
}

function MethodBadge({ method }: { method: string }) {
  const m = method.toUpperCase();
  const map: Record<string, string> = {
    GET:    "bg-[#2A2A2A] text-[#FFFFFF] border border-[#444444]",
    POST:   "bg-[#43B17F]/12 text-[#79D7A8] border border-[#43B17F]/30",
    PUT:    "bg-amber-500/10 text-amber-300 border border-amber-500/30",
    PATCH:  "bg-purple-500/10 text-purple-300 border border-purple-500/30",
    DELETE: "bg-red-500/10 text-red-300 border border-red-500/30",
  };
  return <span className={`inline-block px-2 py-0.5 rounded-sm text-[12px] font-bold font-mono ${map[m] ?? "bg-[#1A1A1A] text-[#FFFFFF] border border-[#222222]"}`}>{m}</span>;
}

function EmptyState({ label }: { label: string }) {
  return (
    <div className="rounded-md border border-dashed border-[#222222] p-8 text-center text-sm text-[#FFFFFF] bg-[#141414]">
      {label}
    </div>
  );
}

function downloadBlob(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}
