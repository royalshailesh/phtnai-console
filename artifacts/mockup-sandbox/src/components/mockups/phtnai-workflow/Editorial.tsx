import React, { useState } from "react";
import {
  Workflow,
  History,
  Eye,
  FileText,
  GitBranch,
  Network,
  Cpu,
  LogOut,
  Activity,
  Play,
  CheckCircle2,
  Loader2,
  Sparkles,
  Download,
  ChevronRight,
  Circle,
  Dot
} from "lucide-react";

export default function Editorial() {
  const [featureName, setFeatureName] = useState("redeem-reward");
  const [featureBrief, setFeatureBrief] = useState(
    "Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
  );
  const [repoUrl, setRepoUrl] = useState("");

  return (
    <div className="flex h-[900px] w-[1280px] overflow-hidden bg-[#FCFBF9] text-[#1D1E18] font-sans selection:bg-[#2C5E43] selection:text-white">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,100..900;1,9..144,100..900&family=Inter:wght@400;500;600&display=swap');
        .font-serif { font-family: 'Fraunces', serif; }
        .font-sans { font-family: 'Inter', sans-serif; }
        .bg-cream { background-color: #FCFBF9; }
        .text-ink { color: #1D1E18; }
        .text-ink-light { color: #5B5D55; }
        .border-ink-light { border-color: #E2E1DC; }
        .bg-forest { background-color: #2C5E43; }
        .text-forest { color: #2C5E43; }
        .border-forest { border-color: #2C5E43; }
      `}</style>

      {/* Sidebar - Table of Contents style */}
      <aside className="w-[240px] shrink-0 border-r border-ink-light flex flex-col py-8 px-6 justify-between">
        <div>
          <div className="mb-12">
            <h1 className="font-serif text-xl font-bold tracking-tight text-ink flex items-center gap-2">
              <Workflow className="w-5 h-5" strokeWidth={2} />
              PHTN.AI
            </h1>
            <p className="text-[10px] uppercase tracking-widest text-ink-light mt-1 font-semibold">
              Agent Platform
            </p>
          </div>

          <nav className="space-y-8">
            <div className="space-y-4">
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light/70">
                Workspace
              </h2>
              <div className="space-y-2">
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <Workflow className="w-4 h-4" strokeWidth={1.5} />
                  Workflow
                </a>
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <History className="w-4 h-4" strokeWidth={1.5} />
                  Run History
                </a>
              </div>
            </div>

            <div className="space-y-4">
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light/70">
                Products
              </h2>
              <div className="space-y-2">
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <Eye className="w-4 h-4" strokeWidth={1.5} />
                  Accessibility
                </a>
                <a href="#" className="flex items-center gap-3 text-sm text-forest font-medium relative group">
                  <div className="absolute -left-3 top-1/2 -translate-y-1/2 w-1 h-1 bg-forest rounded-full" />
                  <FileText className="w-4 h-4" strokeWidth={2} />
                  Req → Design → Test
                </a>
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <GitBranch className="w-4 h-4" strokeWidth={1.5} />
                  PR Regression
                </a>
              </div>
            </div>

            <div className="space-y-4">
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light/70">
                Platform
              </h2>
              <div className="space-y-2">
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <Activity className="w-4 h-4" strokeWidth={1.5} />
                  Live Activity
                </a>
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <Network className="w-4 h-4" strokeWidth={1.5} />
                  Agent Catalog
                </a>
                <a href="#" className="flex items-center gap-3 text-sm text-ink-light hover:text-ink transition-colors">
                  <Cpu className="w-4 h-4" strokeWidth={1.5} />
                  Models & Cost
                </a>
              </div>
            </div>
          </nav>
        </div>

        <div className="border-t border-ink-light pt-6">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded bg-ink/5 text-ink flex items-center justify-center font-serif text-sm border border-ink/10">
              A
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium text-ink truncate">admin@phtn.ai</p>
              <p className="text-[10px] text-ink-light uppercase tracking-wider mt-0.5">Admin</p>
            </div>
            <button className="text-ink-light hover:text-ink">
              <LogOut className="w-4 h-4" strokeWidth={1.5} />
            </button>
          </div>
          <div className="mt-4 flex items-center justify-between text-[9px] text-ink-light uppercase tracking-wider">
            <span>v1.0.0 · SCHEMA v20</span>
            <span className="flex items-center gap-1.5 text-forest">
              <span className="w-1.5 h-1.5 bg-forest rounded-full" />
              Live
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col h-full overflow-y-auto">
        <div className="max-w-[800px] w-full mx-auto px-12 py-12 pb-24">
          
          {/* Header */}
          <header className="mb-12 border-b border-ink-light pb-8">
            <div className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.2em] text-forest mb-4">
              <span>Agentic Pipeline</span>
              <span className="text-ink-light/50">—</span>
              <span className="text-ink-light flex items-center gap-1.5">
                <span className="inline-block w-4 h-4 rounded-full border border-ink-light text-center leading-[14px]">4</span> 
                Agents
              </span>
            </div>
            <h1 className="font-serif text-4xl text-ink leading-tight mb-3">
              Requirements → Design → Tests
            </h1>
            <p className="text-lg text-ink-light font-serif italic max-w-[600px] leading-relaxed">
              Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests, and a JMeter plan.
            </p>
          </header>

          <div className="space-y-12">
            {/* Chapter 1: The Brief (Config) */}
            <section>
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light mb-6 flex items-center gap-3">
                <span className="text-ink font-serif text-sm italic normal-case font-normal mr-1">I.</span> 
                The Brief
                <span className="flex-1 h-[1px] bg-ink-light/30"></span>
              </h2>

              <div className="space-y-6">
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="text-ink-light py-1 pr-2">Presets:</span>
                  <button className="px-3 py-1 rounded-full bg-ink/5 border border-ink/10 text-ink hover:bg-ink/10 transition-colors">Reward Redemption</button>
                  <button className="px-3 py-1 rounded-full bg-transparent border border-ink/10 text-ink-light hover:bg-ink/5 transition-colors">Two-Factor Enrollment</button>
                  <button className="px-3 py-1 rounded-full bg-transparent border border-ink/10 text-ink-light hover:bg-ink/5 transition-colors">Statement PDF Export</button>
                </div>

                <div className="grid grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <label className="block text-[11px] font-semibold uppercase tracking-widest text-ink">Feature Name</label>
                    <input 
                      type="text" 
                      value={featureName}
                      onChange={(e) => setFeatureName(e.target.value)}
                      className="w-full bg-transparent border-b border-ink-light text-ink py-2 text-sm focus:outline-none focus:border-forest placeholder:text-ink-light/50 font-serif"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="block text-[11px] font-semibold uppercase tracking-widest text-ink">
                      Repository URL <span className="text-ink-light font-normal normal-case tracking-normal italic">(optional)</span>
                    </label>
                    <input 
                      type="text" 
                      placeholder="https://github.com/..."
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      className="w-full bg-transparent border-b border-ink-light text-ink py-2 text-sm focus:outline-none focus:border-forest placeholder:text-ink-light/50 font-sans"
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  <label className="block text-[11px] font-semibold uppercase tracking-widest text-ink">
                    Feature Brief
                  </label>
                  <div className="p-4 border border-ink-light bg-white rounded-sm">
                    <textarea 
                      rows={5}
                      value={featureBrief}
                      onChange={(e) => setFeatureBrief(e.target.value)}
                      className="w-full bg-transparent text-ink text-sm leading-relaxed focus:outline-none placeholder:text-ink-light/50 font-serif resize-none"
                    />
                  </div>
                </div>

                <div>
                  <button className="bg-forest text-white px-6 py-3 text-sm font-semibold uppercase tracking-wider flex items-center gap-2 hover:bg-forest/90 transition-colors">
                    <Play className="w-4 h-4 fill-current" />
                    Commence Pipeline
                  </button>
                </div>
              </div>
            </section>

            {/* Chapter 2: Orchestration (Vertical Timeline) */}
            <section>
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light mb-8 flex items-center gap-3">
                <span className="text-ink font-serif text-sm italic normal-case font-normal mr-1">II.</span> 
                Orchestration
                <span className="flex-1 h-[1px] bg-ink-light/30"></span>
              </h2>

              <div className="pl-[5px] relative">
                {/* Vertical Line */}
                <div className="absolute left-[11px] top-4 bottom-8 w-[1px] bg-ink-light/50"></div>

                <div className="space-y-6 relative">
                  
                  {/* Step 1: Done */}
                  <div className="flex items-start gap-5 relative">
                    <div className="bg-cream w-4 h-4 mt-1 relative z-10 flex items-center justify-center">
                      <CheckCircle2 className="w-4 h-4 text-forest" />
                    </div>
                    <div className="flex-1 border border-ink-light bg-white p-4">
                      <div className="flex justify-between items-start mb-1">
                        <h3 className="font-serif text-lg text-ink">Requirements Generator</h3>
                        <span className="text-[10px] font-mono text-ink-light border border-ink-light px-1.5 py-0.5 rounded-sm">gpt-4o-mini</span>
                      </div>
                      <p className="text-xs text-ink-light uppercase tracking-wider font-semibold">Completed</p>
                    </div>
                  </div>

                  {/* Step 2: Running */}
                  <div className="flex items-start gap-5 relative">
                    <div className="bg-cream w-4 h-4 mt-1 relative z-10 flex items-center justify-center">
                      <Loader2 className="w-4 h-4 text-forest animate-spin" />
                    </div>
                    <div className="flex-1 border border-forest bg-forest/5 p-4 shadow-[0_0_15px_rgba(44,94,67,0.1)]">
                      <div className="flex justify-between items-start mb-1">
                        <h3 className="font-serif text-lg text-ink font-semibold">Design Generator</h3>
                        <span className="text-[10px] font-mono text-ink-light border border-ink-light px-1.5 py-0.5 rounded-sm bg-white">gpt-4o-mini</span>
                      </div>
                      <p className="text-xs text-forest uppercase tracking-wider font-semibold flex items-center gap-1.5">
                        <span className="w-1.5 h-1.5 bg-forest rounded-full animate-pulse"></span>
                        Synthesizing Openapi & Architecture
                      </p>
                    </div>
                  </div>

                  {/* Step 3: Pending */}
                  <div className="flex items-start gap-5 relative">
                    <div className="bg-cream w-4 h-4 mt-1 relative z-10 flex items-center justify-center">
                      <Circle className="w-3 h-3 text-ink-light/50" />
                    </div>
                    <div className="flex-1 border border-ink-light/50 bg-white/50 p-4 opacity-60">
                      <div className="flex justify-between items-start mb-1">
                        <h3 className="font-serif text-lg text-ink">Test Case Generator</h3>
                        <span className="text-[10px] font-mono text-ink-light border border-ink-light px-1.5 py-0.5 rounded-sm">gpt-4o-mini</span>
                      </div>
                      <p className="text-xs text-ink-light uppercase tracking-wider font-semibold">Pending</p>
                    </div>
                  </div>

                  {/* Step 4: Pending */}
                  <div className="flex items-start gap-5 relative">
                    <div className="bg-cream w-4 h-4 mt-1 relative z-10 flex items-center justify-center">
                      <Circle className="w-3 h-3 text-ink-light/50" />
                    </div>
                    <div className="flex-1 border border-ink-light/50 bg-white/50 p-4 opacity-60">
                      <div className="flex justify-between items-start mb-1">
                        <h3 className="font-serif text-lg text-ink">Automation Generator</h3>
                        <span className="text-[10px] font-mono text-ink-light border border-ink-light px-1.5 py-0.5 rounded-sm">gpt-4o-mini</span>
                      </div>
                      <p className="text-xs text-ink-light uppercase tracking-wider font-semibold">Pending</p>
                    </div>
                  </div>

                </div>
              </div>
            </section>

            {/* Chapter 3: Step Details */}
            <section>
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light mb-6 flex items-center gap-3">
                <span className="text-ink font-serif text-sm italic normal-case font-normal mr-1">III.</span> 
                Active Sub-Agent Output
                <span className="flex-1 h-[1px] bg-ink-light/30"></span>
              </h2>

              <div className="border border-ink-light bg-white flex flex-col h-[300px]">
                <div className="border-b border-ink-light flex items-center px-4 bg-ink/5">
                  <button className="py-3 px-4 text-xs font-semibold uppercase tracking-wider text-ink border-b-2 border-forest">
                    Output Stream
                  </button>
                  <button className="py-3 px-4 text-xs font-semibold uppercase tracking-wider text-ink-light hover:text-ink">
                    Input
                  </button>
                  <button className="py-3 px-4 text-xs font-semibold uppercase tracking-wider text-ink-light hover:text-ink">
                    Logs
                  </button>
                </div>
                <div className="p-5 flex-1 overflow-y-auto font-mono text-xs leading-relaxed text-ink/80 bg-[#FAFAFA]">
                  <div className="text-forest/70 mb-2">## Design Document: Reward Redemption</div>
                  <div><span className="text-blue-700">###</span> <span className="font-semibold text-ink">Overview</span></div>
                  <div className="mb-4">The proposed system provides a robust API for redeeming rewards, ensuring idempotency, strict state transitions, and asynchronous auditing.</div>
                  
                  <div><span className="text-blue-700">###</span> <span className="font-semibold text-ink">OpenAPI Specification</span></div>
                  <div className="text-ink-light mb-1">```yaml</div>
                  <div className="pl-4">
                    <div className="text-purple-800">openapi:</div> 3.0.3<br/>
                    <div className="text-purple-800">info:</div><br/>
                    <div className="pl-4 text-purple-800">title:</div> Reward Redemption API<br/>
                    <div className="pl-4 text-purple-800">version:</div> 1.0.0<br/>
                    <div className="text-purple-800">paths:</div><br/>
                    <div className="pl-4 text-purple-800">/rewards/{'{id}'}/redeem:</div><br/>
                    <div className="pl-8 text-purple-800">post:</div><br/>
                    <div className="pl-12 text-purple-800">summary:</div> Redeem a specific reward<br/>
                    <div className="pl-12 text-purple-800">parameters:</div><br/>
                    <div className="pl-16">- <span className="text-purple-800">name:</span> Idempotency-Key<br/></div>
                    <div className="pl-16">  <span className="text-purple-800">in:</span> header<br/></div>
                    <div className="pl-16">  <span className="text-purple-800">required:</span> true<br/></div>
                    <span className="animate-pulse">_</span>
                  </div>
                </div>
              </div>
            </section>

            {/* Chapter 4: Artifacts */}
            <section className="opacity-80">
              <h2 className="text-[10px] uppercase tracking-[0.2em] font-bold text-ink-light mb-6 flex items-center gap-3">
                <span className="text-ink font-serif text-sm italic normal-case font-normal mr-1">IV.</span> 
                Artifacts
                <span className="flex-1 h-[1px] bg-ink-light/30"></span>
              </h2>

              <div className="flex gap-4 flex-wrap">
                <div className="flex items-center gap-3 p-3 border border-forest/30 bg-forest/5 text-sm font-sans w-64">
                  <FileText className="w-4 h-4 text-forest" />
                  <span className="flex-1 truncate">requirements.md</span>
                  <Download className="w-4 h-4 text-forest/70 hover:text-forest cursor-pointer" />
                </div>
                <div className="flex items-center gap-3 p-3 border border-ink-light bg-white/50 text-sm text-ink-light w-64 relative">
                  <FileText className="w-4 h-4" />
                  <span className="flex-1 truncate">design.md</span>
                  <div className="absolute inset-0 bg-cream/40"></div>
                </div>
                <div className="flex items-center gap-3 p-3 border border-ink-light bg-white/50 text-sm text-ink-light w-64 relative">
                  <FileText className="w-4 h-4" />
                  <span className="flex-1 truncate">openapi.yaml</span>
                  <div className="absolute inset-0 bg-cream/40"></div>
                </div>
              </div>
            </section>

          </div>
        </div>
      </main>
    </div>
  );
}
