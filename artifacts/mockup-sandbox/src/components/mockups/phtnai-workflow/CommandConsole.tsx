import React, { useState } from "react";
import {
  Workflow,
  History,
  Eye,
  FileText,
  GitBranch,
  Activity,
  Network,
  Cpu,
  LogOut,
  Play,
  CheckCircle2,
  Loader2,
  Sparkles,
  Download,
  ChevronRight,
  Search,
  Command,
  Settings,
  MoreVertical,
  Check,
  Github,
  Tag,
  Circle,
  FileCode,
  Box,
} from "lucide-react";

export default function CommandConsole() {
  const [activeTab, setActiveTab] = useState<"input" | "output" | "logs">("output");

  return (
    <div className="font-sans antialiased bg-[#FAF9F7] text-neutral-900 min-h-screen flex w-[1280px] h-[900px] overflow-hidden relative">
      <style dangerouslySetInnerHTML={{ __html: `
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Inter:wght@400;500;600;700&display=swap');
        .font-mono { font-family: 'JetBrains Mono', monospace; }
        .font-sans { font-family: 'Inter', sans-serif; }
        
        .kbd {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          border-radius: 4px;
          border: 1px solid #e5e5e5;
          background: #ffffff;
          box-shadow: 0 1px 1px rgba(0,0,0,0.05), inset 0 -1px 0 rgba(0,0,0,0.05);
          color: #737373;
          font-family: 'Inter', sans-serif;
          font-size: 11px;
          font-weight: 500;
          padding: 0 4px;
          height: 20px;
          min-width: 20px;
        }

        .scroll-hide::-webkit-scrollbar {
          display: none;
        }
        
        .pulse-border {
          box-shadow: 0 0 0 0 rgba(79, 70, 229, 0.4);
          animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
          0% { box-shadow: 0 0 0 0 rgba(79, 70, 229, 0.4); }
          70% { box-shadow: 0 0 0 6px rgba(79, 70, 229, 0); }
          100% { box-shadow: 0 0 0 0 rgba(79, 70, 229, 0); }
        }
      `}} />

      {/* Slim Sidebar */}
      <aside className="w-[56px] border-r border-neutral-200 bg-[#F5F4F1] flex flex-col items-center py-4 z-20 shrink-0">
        <div className="w-8 h-8 bg-neutral-900 rounded-[6px] flex items-center justify-center text-white font-mono font-bold text-sm mb-8 shadow-sm">
          P
        </div>

        <nav className="flex-1 w-full flex flex-col items-center gap-6">
          <div className="w-full flex flex-col items-center gap-1 relative">
            <NavItem icon={<Workflow size={18} />} tooltip="Workflow" />
            <NavItem icon={<History size={18} />} tooltip="Run History" />
          </div>

          <div className="w-8 h-px bg-neutral-200" />

          <div className="w-full flex flex-col items-center gap-1">
            <NavItem icon={<Eye size={18} />} tooltip="Accessibility" />
            <NavItem icon={<FileText size={18} />} active tooltip="Req → Design → Test" />
            <NavItem icon={<GitBranch size={18} />} tooltip="PR Regression" />
          </div>

          <div className="w-8 h-px bg-neutral-200" />

          <div className="w-full flex flex-col items-center gap-1">
            <NavItem icon={<Activity size={18} />} tooltip="Live Activity" />
            <NavItem icon={<Network size={18} />} tooltip="Agent Catalog" />
            <NavItem icon={<Cpu size={18} />} tooltip="Models & Cost" />
          </div>
        </nav>

        <div className="mt-auto w-full flex flex-col items-center gap-4">
          <div className="relative group cursor-pointer">
            <div className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center text-xs font-semibold ring-1 ring-indigo-200">
              A
            </div>
            <div className="absolute left-full ml-3 px-2 py-1 bg-neutral-900 text-white text-[11px] rounded opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50">
              admin@phtn.ai
            </div>
          </div>
          <div className="w-2 h-2 rounded-full bg-emerald-500 ring-4 ring-emerald-500/20" title="Live: v1.0.0 SCHEMA v20" />
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col relative h-full overflow-hidden">
        {/* Floating Command Bar */}
        <div className="absolute top-4 left-1/2 -translate-x-1/2 w-[600px] z-30">
          <div className="bg-white/80 backdrop-blur-md border border-neutral-200 rounded-xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] flex items-center px-4 py-2.5 gap-3 transition-all hover:bg-white hover:shadow-[0_8px_30px_rgb(0,0,0,0.08)] cursor-text">
            <Command size={16} className="text-neutral-400" />
            <span className="text-sm text-neutral-400 flex-1 font-medium">Run agent, jump to run, find feature…</span>
            <div className="flex items-center gap-1">
              <span className="kbd">⌘</span>
              <span className="kbd">K</span>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto scroll-hide px-10 pt-24 pb-20 max-w-[1000px] mx-auto w-full">
          {/* Header */}
          <header className="mb-10">
            <div className="flex items-center gap-3 mb-3 text-indigo-600">
              <FileText size={20} className="stroke-[1.5px]" />
              <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">Requirements → Design → Tests</h1>
              <div className="ml-2 px-2 py-0.5 rounded-full bg-indigo-50 border border-indigo-100 text-indigo-600 text-[11px] font-semibold tracking-wide flex items-center gap-1 font-mono">
                <Box size={10} /> 4 AGENTS
              </div>
            </div>
            <p className="text-[14px] text-neutral-500 max-w-2xl leading-relaxed">
              Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests, and a JMeter plan.
            </p>
          </header>

          {/* Configuration */}
          <section className="mb-10">
            <div className="bg-white rounded-xl border border-neutral-200 shadow-sm overflow-hidden">
              <div className="px-5 py-4 border-b border-neutral-100 bg-[#FCFCFA] flex items-center justify-between">
                <h2 className="text-[13px] font-semibold text-neutral-800 flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-neutral-300" /> Configuration
                </h2>
                <div className="flex items-center gap-1 text-[11px] text-neutral-400 font-mono">
                  <span className="kbd">⌥</span>
                  <span className="kbd">C</span>
                </div>
              </div>

              <div className="p-5 space-y-6">
                <div className="flex items-center gap-2 flex-wrap mb-2">
                  <span className="text-xs text-neutral-500 font-medium mr-1">Presets:</span>
                  <PresetChip label="Reward Redemption" active />
                  <PresetChip label="Two-Factor Enrollment" />
                  <PresetChip label="Statement PDF Export" />
                </div>

                <div className="grid grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label className="text-[11px] font-semibold text-neutral-500 uppercase tracking-wider flex items-center gap-1.5">
                      <Tag size={12} /> Feature Name
                    </label>
                    <input 
                      type="text" 
                      defaultValue="redeem-reward" 
                      className="w-full bg-[#F5F4F1] border-none rounded-md px-3 py-2 text-[13px] font-mono text-neutral-800 focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all outline-none"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-[11px] font-semibold text-neutral-500 uppercase tracking-wider flex items-center gap-1.5">
                      <Github size={12} /> Repo URL <span className="text-neutral-400 font-normal lowercase tracking-normal ml-1">(Optional)</span>
                    </label>
                    <input 
                      type="text" 
                      placeholder="https://github.com/org/repo"
                      className="w-full bg-[#F5F4F1] border-none rounded-md px-3 py-2 text-[13px] font-mono text-neutral-800 focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all outline-none"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <label className="text-[11px] font-semibold text-neutral-500 uppercase tracking-wider flex items-center gap-1.5">
                      <Sparkles size={12} /> Feature Brief
                    </label>
                    <span className="text-[10px] text-neutral-400 font-mono">312 chars</span>
                  </div>
                  <textarea 
                    rows={4}
                    defaultValue="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
                    className="w-full bg-[#F5F4F1] border-none rounded-md px-3 py-2.5 text-[13px] text-neutral-800 focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all outline-none resize-none leading-relaxed"
                  />
                </div>

                <div className="pt-2 flex justify-end">
                  <button className="bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 shadow-sm transition-all focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 focus:ring-offset-white">
                    <Play size={14} className="fill-current" />
                    Run Pipeline
                    <div className="flex items-center gap-0.5 ml-2 opacity-80">
                      <span className="kbd bg-indigo-700/50 border-transparent text-white shadow-none">⌘</span>
                      <span className="kbd bg-indigo-700/50 border-transparent text-white shadow-none">⏎</span>
                    </div>
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* Orchestration Diagram */}
          <section className="mb-10">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[13px] font-semibold text-neutral-800 uppercase tracking-wider flex items-center gap-2">
                <Network size={14} className="text-neutral-400" />
                Orchestration <span className="text-neutral-400 font-normal">/ Running</span>
              </h2>
              <div className="text-[11px] text-neutral-500 font-mono">00:14.2s</div>
            </div>

            <div className="flex items-center justify-between relative">
              {/* Connecting line */}
              <div className="absolute top-1/2 left-0 right-0 h-px bg-neutral-200 -translate-y-1/2 z-0" />
              
              {/* Nodes */}
              <AgentNode 
                id="req-gen"
                name="Requirements Generator" 
                model="gpt-4o-mini" 
                status="done" 
              />
              <AgentNode 
                id="dsgn-gen"
                name="Design Generator" 
                model="gpt-4o-mini" 
                status="running" 
              />
              <AgentNode 
                id="test-gen"
                name="Test Case Generator" 
                model="gpt-4o-mini" 
                status="idle" 
              />
              <AgentNode 
                id="auto-gen"
                name="Automation Generator" 
                model="gpt-4o-mini" 
                status="idle" 
              />
            </div>
          </section>

          {/* Step Details & Results Split */}
          <div className="grid grid-cols-[1fr_300px] gap-6">
            
            {/* Step Details Panel */}
            <div className="bg-white rounded-xl border border-neutral-200 shadow-sm flex flex-col h-[400px]">
              <div className="flex items-center border-b border-neutral-100 px-2 bg-[#FCFCFA] rounded-t-xl">
                <div className="flex items-center gap-2 px-3 py-2.5 text-[12px] font-mono text-neutral-500 border-r border-neutral-100">
                  <Loader2 size={12} className="animate-spin text-indigo-600" /> dsgn-gen
                </div>
                <div className="flex gap-1 px-2">
                  <TabButton active={activeTab === 'input'} onClick={() => setActiveTab('input')}>Input</TabButton>
                  <TabButton active={activeTab === 'output'} onClick={() => setActiveTab('output')}>Output</TabButton>
                  <TabButton active={activeTab === 'logs'} onClick={() => setActiveTab('logs')}>Logs</TabButton>
                </div>
                <div className="ml-auto flex items-center gap-1 pr-2 text-neutral-400">
                  <span className="kbd">1</span>
                  <span className="kbd">2</span>
                  <span className="kbd">3</span>
                </div>
              </div>
              
              <div className="flex-1 bg-[#FAFAFA] p-4 font-mono text-[12px] leading-relaxed text-neutral-600 overflow-y-auto rounded-b-xl scroll-hide">
                <div className="animate-pulse opacity-50 mb-4 inline-block w-2 h-4 bg-indigo-500 align-middle" />
                <div className="text-neutral-400 select-none">## Architecture Design: Reward Redemption</div>
                <div className="mt-2 text-neutral-800">### 1. API Endpoints</div>
                <div className="mt-2 text-[#b03d52]">POST /rewards/&#123;id&#125;/redeem</div>
                <div className="mt-1 pl-4 border-l-2 border-neutral-200 text-neutral-500">
                  headers:<br/>
                  &nbsp;&nbsp;Authorization: Bearer &lt;token&gt;<br/>
                  &nbsp;&nbsp;Idempotency-Key: &lt;uuid&gt; (required)
                </div>
                <div className="mt-4 text-neutral-800">### 2. Error Handling</div>
                <div className="mt-1 flex flex-col gap-1 pl-4">
                  <div><span className="text-[#0550ae]">409 Conflict</span>: Target reward already redeemed</div>
                  <div><span className="text-[#0550ae]">410 Gone</span>: Reward offer has expired</div>
                  <div><span className="text-[#0550ae]">404 Not Found</span>: Reward ID does not exist</div>
                </div>
                <div className="mt-4 text-neutral-800">### 3. Events</div>
                <div className="mt-1 pl-4 border-l-2 border-neutral-200">
                  Topic: <span className="text-[#116644]">user.rewards</span><br/>
                  Event: <span className="text-[#116644]">reward.redeemed</span>
                </div>
              </div>
            </div>

            {/* Results Sidebar */}
            <div className="flex flex-col gap-3">
              <h3 className="text-[11px] font-semibold text-neutral-500 uppercase tracking-wider mb-1">Generated Artifacts</h3>
              
              <div className="flex flex-col gap-2">
                <ResultCard icon={<FileText size={14} />} name="requirements.md" size="4.2 KB" status="done" />
                <ResultCard icon={<FileCode size={14} />} name="design.md" size="-" status="generating" />
                <ResultCard icon={<Box size={14} />} name="openapi.yaml" size="-" status="pending" />
                <ResultCard icon={<FileCode size={14} />} name="tests.feature" size="-" status="pending" />
                <ResultCard icon={<FileCode size={14} />} name="plan.jmx" size="-" status="pending" />
              </div>
            </div>

          </div>
        </div>
      </main>
    </div>
  );
}

// Components

function NavItem({ icon, active, tooltip }: { icon: React.ReactNode, active?: boolean, tooltip: string }) {
  return (
    <div className="relative group w-full flex justify-center">
      <div className={`w-10 h-10 rounded-[8px] flex items-center justify-center cursor-pointer transition-all ${
        active 
          ? "bg-white text-indigo-600 shadow-sm ring-1 ring-neutral-200/50" 
          : "text-neutral-500 hover:text-neutral-900 hover:bg-neutral-200/50"
      }`}>
        {icon}
      </div>
      <div className="absolute left-full ml-3 px-2 py-1 bg-neutral-900 text-white text-[11px] rounded opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50 flex items-center gap-2">
        {tooltip}
        {active && <span className="text-neutral-400 font-mono">↵</span>}
      </div>
    </div>
  );
}

function PresetChip({ label, active }: { label: string, active?: boolean }) {
  return (
    <button className={`px-2.5 py-1 rounded-[6px] text-[11px] font-medium transition-all ${
      active 
        ? "bg-neutral-800 text-white" 
        : "bg-white text-neutral-600 border border-neutral-200 hover:bg-neutral-50"
    }`}>
      {label}
    </button>
  );
}

function AgentNode({ id, name, model, status }: { id: string, name: string, model: string, status: "idle" | "running" | "done" }) {
  const isRunning = status === "running";
  const isDone = status === "done";
  
  return (
    <div className={`relative z-10 w-[210px] bg-white rounded-lg border transition-all ${
      isRunning ? "border-indigo-500 ring-1 ring-indigo-500 shadow-md pulse-border" : 
      isDone ? "border-neutral-200 shadow-sm" : "border-neutral-200 border-dashed opacity-60"
    }`}>
      <div className="p-3">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[10px] font-mono text-neutral-400">{id}</span>
          {isRunning ? (
            <Loader2 size={12} className="text-indigo-600 animate-spin" />
          ) : isDone ? (
            <CheckCircle2 size={12} className="text-emerald-500" />
          ) : (
            <Circle size={12} className="text-neutral-300" />
          )}
        </div>
        <div className={`text-[13px] font-medium mb-1 truncate ${isRunning ? "text-indigo-900" : "text-neutral-800"}`}>
          {name}
        </div>
        <div className="text-[10px] text-neutral-400 flex items-center gap-1 font-mono">
          <Cpu size={10} /> {model}
        </div>
      </div>
    </div>
  );
}

function TabButton({ active, children, onClick }: { active: boolean, children: React.ReactNode, onClick: () => void }) {
  return (
    <button 
      onClick={onClick}
      className={`px-3 py-1.5 text-[11px] font-medium rounded-[6px] transition-colors ${
        active 
          ? "bg-white text-neutral-900 shadow-sm border border-neutral-200/60" 
          : "text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100"
      }`}
    >
      {children}
    </button>
  );
}

function ResultCard({ icon, name, size, status }: { icon: React.ReactNode, name: string, size: string, status: "pending" | "generating" | "done" }) {
  return (
    <div className={`flex items-center justify-between p-2.5 rounded-lg border transition-all ${
      status === 'done' ? "bg-white border-neutral-200 shadow-sm hover:border-indigo-300 group cursor-pointer" :
      status === 'generating' ? "bg-indigo-50/50 border-indigo-100" :
      "bg-transparent border-transparent opacity-50"
    }`}>
      <div className="flex items-center gap-2.5">
        <div className={status === 'done' ? "text-indigo-600" : status === 'generating' ? "text-indigo-400" : "text-neutral-400"}>
          {icon}
        </div>
        <span className={`text-[12px] font-mono ${status === 'done' ? "text-neutral-800 group-hover:text-indigo-700" : "text-neutral-500"}`}>
          {name}
        </span>
      </div>
      
      {status === 'done' ? (
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-neutral-400">{size}</span>
          <Download size={12} className="text-neutral-400 group-hover:text-indigo-600 transition-colors opacity-0 group-hover:opacity-100" />
        </div>
      ) : status === 'generating' ? (
        <Loader2 size={12} className="text-indigo-400 animate-spin" />
      ) : null}
    </div>
  );
}
