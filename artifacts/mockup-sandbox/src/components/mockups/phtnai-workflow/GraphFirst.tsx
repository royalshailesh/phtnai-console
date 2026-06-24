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
  Settings,
  X,
  Code,
  FileJson,
  TerminalSquare
} from "lucide-react";

export default function GraphFirst() {
  const [configOpen, setConfigOpen] = useState(true);

  return (
    <div className="flex h-screen w-full bg-[#0a0a0c] text-slate-300 font-sans overflow-hidden relative">
      <style dangerouslySetInnerHTML={{ __html: `
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');
        
        .font-display { font-family: 'Space Grotesk', sans-serif; }
        .font-mono { font-family: 'Space Mono', monospace; }

        .glass-panel {
          background: rgba(15, 15, 20, 0.6);
          backdrop-filter: blur(16px);
          -webkit-backdrop-filter: blur(16px);
          border: 1px solid rgba(255, 255, 255, 0.05);
        }

        .bg-mesh {
          background-color: #0a0a0c;
          background-image: 
            radial-gradient(at 0% 0%, hsla(253,16%,7%,1) 0, transparent 50%), 
            radial-gradient(at 50% 0%, hsla(225,39%,30%,0.2) 0, transparent 50%), 
            radial-gradient(at 100% 0%, hsla(339,49%,30%,0.2) 0, transparent 50%);
        }

        .node-pulse {
          box-shadow: 0 0 0 0 rgba(139, 92, 246, 0.4);
          animation: pulse 2s infinite;
        }

        @keyframes pulse {
          0% { box-shadow: 0 0 0 0 rgba(139, 92, 246, 0.4); }
          70% { box-shadow: 0 0 0 10px rgba(139, 92, 246, 0); }
          100% { box-shadow: 0 0 0 0 rgba(139, 92, 246, 0); }
        }

        .text-gradient {
          background: linear-gradient(to right, #a78bfa, #22d3ee);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
        }
        
        .edge-line {
          stroke: rgba(255, 255, 255, 0.1);
          stroke-width: 2;
          fill: none;
        }
        .edge-line.active {
          stroke: url(#grad);
          stroke-width: 2;
          stroke-dasharray: 4;
          animation: dash 2s linear infinite;
        }
        @keyframes dash {
          to { stroke-dashoffset: -8; }
        }
      `}} />

      {/* Sidebar */}
      <aside className="w-64 glass-panel border-r border-white/5 flex flex-col z-20 relative">
        <div className="p-6 border-b border-white/5">
          <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-violet-500 to-cyan-500 flex items-center justify-center">
              <Workflow className="h-4 w-4 text-white" />
            </div>
            <div>
              <div className="font-display font-bold text-white tracking-wide">PHTN.AI</div>
              <div className="text-[10px] text-slate-500 font-mono tracking-widest uppercase mt-0.5">Agent Platform</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 py-6 px-4 space-y-8 overflow-y-auto">
          <div>
            <div className="text-[10px] font-mono tracking-widest uppercase text-slate-500 px-2 mb-3">Workspace</div>
            <div className="space-y-1">
              <NavItem icon={Workflow} label="Workflow" />
              <NavItem icon={History} label="Run History" />
            </div>
          </div>
          <div>
            <div className="text-[10px] font-mono tracking-widest uppercase text-slate-500 px-2 mb-3">Products</div>
            <div className="space-y-1">
              <NavItem icon={Eye} label="Accessibility" />
              <NavItem icon={FileText} label="Req → Design → Test" active />
              <NavItem icon={GitBranch} label="PR Regression" />
            </div>
          </div>
          <div>
            <div className="text-[10px] font-mono tracking-widest uppercase text-slate-500 px-2 mb-3">Platform</div>
            <div className="space-y-1">
              <NavItem icon={Activity} label="Live Activity" />
              <NavItem icon={Network} label="Agent Catalog" />
              <NavItem icon={Cpu} label="Models & Cost" />
            </div>
          </div>
        </nav>

        <div className="p-4 border-t border-white/5 bg-white/[0.02]">
          <div className="flex items-center gap-3 mb-3">
            <div className="h-8 w-8 rounded-full bg-violet-500/20 text-violet-300 flex items-center justify-center font-display font-bold text-sm">
              A
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs text-white truncate">admin@phtn.ai</div>
              <div className="text-[10px] text-slate-500 uppercase tracking-wider">admin</div>
            </div>
            <button className="text-slate-500 hover:text-white transition-colors">
              <LogOut className="h-4 w-4" />
            </button>
          </div>
          <div className="flex items-center justify-between text-[9px] font-mono text-slate-500 uppercase tracking-widest px-1">
            <span>v1.0.0 · Schema v20</span>
            <span className="flex items-center gap-1.5 text-cyan-400">
              <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 animate-pulse"></span> Live
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col relative bg-mesh overflow-hidden">
        
        {/* Header */}
        <header className="h-20 glass-panel border-b border-white/5 flex items-center justify-between px-8 z-10">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="font-display text-xl font-bold text-white">Requirements → Design → Tests</h1>
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-violet-500/10 text-violet-400 border border-violet-500/20">4 AGENTS</span>
            </div>
            <p className="text-xs text-slate-400 mt-1 max-w-2xl truncate">Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests, and a JMeter plan.</p>
          </div>
          <div className="flex items-center gap-4">
            <button 
              onClick={() => setConfigOpen(!configOpen)}
              className="h-9 px-4 rounded-lg bg-white/5 hover:bg-white/10 text-sm font-medium text-white transition-colors flex items-center gap-2 border border-white/10"
            >
              <Settings className="h-4 w-4 text-slate-400" />
              Configure
            </button>
            <button className="h-9 px-5 rounded-lg bg-gradient-to-r from-violet-600 to-cyan-600 hover:from-violet-500 hover:to-cyan-500 text-sm font-medium text-white shadow-lg transition-all flex items-center gap-2">
              <Play className="h-4 w-4 fill-current" />
              Run Pipeline
            </button>
          </div>
        </header>

        {/* Graph Area */}
        <div className="flex-1 relative">
          
          {/* SVG Canvas for Edges */}
          <svg className="absolute inset-0 w-full h-full pointer-events-none z-0">
            <defs>
              <linearGradient id="grad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#8b5cf6" />
                <stop offset="100%" stopColor="#22d3ee" />
              </linearGradient>
            </defs>
            {/* Edges */}
            <path d="M 250 180 L 450 280" className="edge-line" />
            <path d="M 450 280 L 650 180" className="edge-line active" />
            <path d="M 650 180 L 850 280" className="edge-line" />
          </svg>

          {/* Nodes */}
          <div className="absolute inset-0 p-12 z-10 overflow-auto flex items-center justify-center">
            <div className="relative w-[1000px] h-[500px]">
              
              <AgentNode 
                id="req"
                name="Requirements Generator"
                model="gpt-4o-mini"
                status="done"
                x={100} y={100}
              />
              
              <AgentNode 
                id="dsgn"
                name="Design Generator"
                model="gpt-4o-mini"
                status="running"
                x={300} y={200}
              />
              
              <AgentNode 
                id="test"
                name="Test Case Generator"
                model="gpt-4o-mini"
                status="idle"
                x={500} y={100}
              />
              
              <AgentNode 
                id="auto"
                name="Automation Generator"
                model="gpt-4o-mini"
                status="idle"
                x={700} y={200}
              />

            </div>
          </div>

          {/* Results Overlay (Bottom Left) */}
          <div className="absolute bottom-6 left-6 z-20">
            <div className="glass-panel p-4 rounded-xl shadow-2xl min-w-[300px]">
              <div className="text-[10px] font-mono tracking-widest uppercase text-slate-500 mb-3 flex items-center gap-2">
                <Download className="h-3 w-3" /> Artifacts
              </div>
              <div className="flex flex-wrap gap-2">
                <ArtifactChip name="requirements.md" active />
                <ArtifactChip name="design.md" pending />
                <ArtifactChip name="openapi.yaml" pending />
                <ArtifactChip name="tests.feature" pending />
                <ArtifactChip name="plan.jmx" pending />
              </div>
            </div>
          </div>

          {/* Step Details Overlay (Bottom Center/Right) */}
          <div className="absolute bottom-6 right-6 z-20 w-[600px] h-[300px] glass-panel rounded-xl shadow-2xl flex flex-col border border-violet-500/20">
            <div className="flex items-center justify-between px-4 py-3 border-b border-white/5 bg-white/[0.02]">
              <div className="flex items-center gap-2">
                <div className="h-2 w-2 rounded-full bg-violet-400 animate-pulse"></div>
                <span className="font-display text-sm font-semibold text-white">Design Generator</span>
                <span className="text-[10px] font-mono text-slate-500 uppercase tracking-widest ml-2">Streaming...</span>
              </div>
              <div className="flex gap-4 text-xs font-medium">
                <button className="text-slate-400 hover:text-white pb-3 border-b-2 border-transparent -mb-3">Input</button>
                <button className="text-violet-400 border-b-2 border-violet-400 pb-3 -mb-3">Output</button>
                <button className="text-slate-400 hover:text-white pb-3 border-b-2 border-transparent -mb-3">Logs</button>
              </div>
            </div>
            <div className="flex-1 p-4 overflow-auto font-mono text-xs leading-relaxed text-slate-300">
              <div className="opacity-70 text-violet-300/50 mb-2"># Generating design documentation...</div>
              <div>## 2. API Specifications</div>
              <div className="mt-2">The redemption endpoint allows clients to redeem a reward idempotently.</div>
              <div className="mt-3 text-cyan-300">POST /rewards/&#123;id&#125;/redeem</div>
              <div className="mt-2 opacity-50">Headers:</div>
              <div className="ml-4">- Idempotency-Key: string (required)</div>
              <div className="ml-4">- Authorization: Bearer token</div>
              <div className="mt-3 opacity-50">Responses:</div>
              <div className="ml-4 flex items-center gap-2"><span className="text-emerald-400">200 OK</span> <span>&#123; "status": "redeemed", "id": "..." &#125;</span></div>
              <div className="ml-4 flex items-center gap-2"><span className="text-amber-400">409 Conflict</span> <span>(Already redeemed)</span></div>
              <div className="ml-4 flex items-center gap-2"><span className="text-rose-400">410 Gone</span> <span>(Expired)</span></div>
              <div className="mt-4 flex items-center gap-2 opacity-50">
                <span className="animate-pulse">▋</span>
              </div>
            </div>
          </div>
          
        </div>
      </main>

      {/* Right Rail Drawer (Configuration) */}
      <div 
        className={`w-96 glass-panel border-l border-white/5 flex flex-col z-30 transition-transform duration-300 ease-in-out absolute top-0 right-0 h-full ${configOpen ? 'translate-x-0' : 'translate-x-full'}`}
      >
        <div className="p-5 border-b border-white/5 flex items-center justify-between bg-white/[0.02]">
          <h2 className="font-display font-semibold text-white">Pipeline Configuration</h2>
          <button onClick={() => setConfigOpen(false)} className="text-slate-500 hover:text-white p-1">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-2">Feature Name</label>
            <input 
              type="text" 
              defaultValue="redeem-reward" 
              className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-violet-500 font-mono"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="block text-xs font-medium text-slate-300">Feature Brief</label>
              <span className="text-[10px] text-slate-500 font-mono">Markdown</span>
            </div>
            <textarea 
              rows={8}
              defaultValue="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
              className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-3 text-sm text-white focus:outline-none focus:border-violet-500 resize-none font-mono text-xs leading-relaxed"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-2">Repo URL <span className="text-slate-500 font-normal">(Optional)</span></label>
            <input 
              type="text" 
              placeholder="https://github.com/org/repo" 
              className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-violet-500 font-mono placeholder:text-slate-700"
            />
          </div>

          <div className="pt-4 border-t border-white/5">
            <label className="block text-[10px] font-mono uppercase tracking-widest text-slate-500 mb-3">Sample Briefs</label>
            <div className="flex flex-wrap gap-2">
              <button className="px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/5 rounded text-xs text-slate-300 transition-colors">Reward Redemption</button>
              <button className="px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/5 rounded text-xs text-slate-300 transition-colors">Two-Factor Enrollment</button>
              <button className="px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/5 rounded text-xs text-slate-300 transition-colors">Statement PDF Export</button>
            </div>
          </div>

        </div>
        <div className="p-5 border-t border-white/5 bg-white/[0.02]">
          <button className="w-full h-10 rounded-lg bg-white hover:bg-slate-200 text-black font-semibold text-sm transition-colors flex items-center justify-center gap-2 shadow-[0_0_20px_rgba(255,255,255,0.1)]">
            <Play className="h-4 w-4 fill-current" /> Apply & Run
          </button>
        </div>
      </div>

    </div>
  );
}

function NavItem({ icon: Icon, label, active }: { icon: any, label: string, active?: boolean }) {
  return (
    <button className={`w-full flex items-center gap-3 px-2 py-2 rounded-lg text-sm transition-colors ${active ? 'bg-violet-500/10 text-violet-300 border border-violet-500/20' : 'text-slate-400 hover:text-white hover:bg-white/5'}`}>
      <Icon className={`h-4 w-4 ${active ? 'text-violet-400' : ''}`} />
      <span>{label}</span>
    </button>
  );
}

function AgentNode({ id, name, model, status, x, y }: { id: string, name: string, model: string, status: 'idle' | 'running' | 'done', x: number, y: number }) {
  
  const getStatusColor = () => {
    if (status === 'done') return 'border-emerald-500/50 bg-emerald-500/10 text-emerald-400';
    if (status === 'running') return 'border-violet-500 bg-violet-500/10 text-violet-300 node-pulse';
    return 'border-white/10 bg-white/[0.02] text-slate-400';
  };

  const getStatusIcon = () => {
    if (status === 'done') return <CheckCircle2 className="h-4 w-4 text-emerald-400" />;
    if (status === 'running') return <Loader2 className="h-4 w-4 text-violet-400 animate-spin" />;
    return <div className="h-2 w-2 rounded-full bg-slate-600" />;
  };

  return (
    <div 
      className={`absolute w-56 p-4 rounded-xl border glass-panel transition-all duration-300 hover:scale-105 cursor-pointer shadow-xl ${getStatusColor()}`}
      style={{ left: x, top: y }}
    >
      <div className="flex items-start justify-between mb-3">
        <div className="h-8 w-8 rounded-lg bg-black/40 border border-white/10 flex items-center justify-center text-white">
          {id === 'req' && <FileText className="h-4 w-4" />}
          {id === 'dsgn' && <Code className="h-4 w-4" />}
          {id === 'test' && <TerminalSquare className="h-4 w-4" />}
          {id === 'auto' && <FileJson className="h-4 w-4" />}
        </div>
        {getStatusIcon()}
      </div>
      <div className="font-display font-semibold text-sm text-white mb-1">{name}</div>
      <div className="text-[10px] font-mono tracking-widest uppercase opacity-70">{model}</div>
      
      {status === 'running' && (
        <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between">
          <div className="text-[10px] font-mono text-violet-300 uppercase">Generating</div>
          <div className="flex gap-0.5">
            <span className="h-1 w-1 bg-violet-400 rounded-full animate-bounce"></span>
            <span className="h-1 w-1 bg-violet-400 rounded-full animate-bounce delay-75"></span>
            <span className="h-1 w-1 bg-violet-400 rounded-full animate-bounce delay-150"></span>
          </div>
        </div>
      )}
    </div>
  );
}

function ArtifactChip({ name, active, pending }: { name: string, active?: boolean, pending?: boolean }) {
  if (pending) {
    return (
      <div className="px-2 py-1 rounded border border-white/5 bg-white/5 text-[10px] font-mono text-slate-500 flex items-center gap-1.5 opacity-50">
        <div className="h-1 w-1 rounded-full bg-slate-500"></div> {name}
      </div>
    );
  }
  return (
    <div className={`px-2 py-1 rounded border text-[10px] font-mono flex items-center gap-1.5 cursor-pointer hover:bg-white/10 transition-colors ${active ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300' : 'border-white/10 bg-white/5 text-slate-300'}`}>
      <FileText className="h-3 w-3" /> {name}
    </div>
  );
}
