import React from "react";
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
  Search,
  Command,
  Server,
  Zap,
  Terminal,
  Code2,
  Database,
  ShieldAlert,
  Braces
} from "lucide-react";

export default function MissionControl() {
  return (
    <div className="flex h-screen w-full bg-[#050811] text-[#8ea4c8] font-sans overflow-hidden selection:bg-cyan-500/30">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700;800&family=Inter:wght@400;500;600;700&display=swap');
        
        .font-mono { font-family: 'JetBrains Mono', monospace; }
        .font-sans { font-family: 'Inter', sans-serif; }
        
        .crt-overlay {
          pointer-events: none;
          position: absolute;
          inset: 0;
          background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.1) 50%), linear-gradient(90deg, rgba(255, 0, 0, 0.03), rgba(0, 255, 0, 0.01), rgba(0, 0, 255, 0.03));
          background-size: 100% 2px, 3px 100%;
          z-index: 50;
          opacity: 0.15;
        }

        .scroll-hidden::-webkit-scrollbar {
          display: none;
        }

        @keyframes scanline {
          0% { transform: translateY(-100%); }
          100% { transform: translateY(100vh); }
        }
        
        .animate-scanline {
          animation: scanline 8s linear infinite;
        }
        
        @keyframes pulse-fast {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.5; }
        }
        
        .animate-pulse-fast {
          animation: pulse-fast 1s cubic-bezier(0.4, 0, 0.6, 1) infinite;
        }

        .cyber-border {
          position: relative;
        }
        .cyber-border::before {
          content: "";
          position: absolute;
          top: -1px; left: -1px; right: -1px; bottom: -1px;
          background: linear-gradient(45deg, transparent 20%, #0ea5e9 20%, #0ea5e9 80%, transparent 80%);
          z-index: -1;
          opacity: 0;
          transition: opacity 0.2s;
        }
        .cyber-border:hover::before {
          opacity: 0.5;
        }
      `}</style>
      
      <div className="crt-overlay" />
      <div className="absolute inset-0 pointer-events-none overflow-hidden z-40 opacity-10">
        <div className="w-full h-8 bg-gradient-to-b from-cyan-400/20 to-transparent animate-scanline" />
      </div>

      {/* Sidebar */}
      <aside className="w-[260px] shrink-0 border-r border-[#1a233a] flex flex-col bg-[#070b16] relative z-10 relative">
        <div className="h-14 flex items-center px-4 border-b border-[#1a233a] relative overflow-hidden">
          <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-cyan-500/50 to-transparent" />
          <div className="flex items-center gap-3">
            <div className="w-6 h-6 rounded bg-[#0a1020] border border-cyan-500/30 flex items-center justify-center relative">
              <div className="absolute inset-0 bg-cyan-400/10 animate-pulse-fast" />
              <div className="w-2 h-2 bg-cyan-400" style={{ clipPath: 'polygon(50% 0%, 100% 25%, 100% 75%, 50% 100%, 0% 75%, 0% 25%)' }} />
            </div>
            <div>
              <div className="text-[#e2e8f0] font-bold text-[13px] tracking-widest leading-none">PHTN.AI</div>
              <div className="text-[#4b6386] font-mono text-[9px] uppercase tracking-wider mt-1">Agent Platform</div>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto scroll-hidden py-4 px-3 space-y-6">
          {/* Workspace */}
          <div>
            <div className="text-[10px] font-mono text-[#4b6386] uppercase tracking-widest px-2 mb-2">Workspace</div>
            <div className="space-y-1">
              <NavItem icon={Workflow} label="Workflow" />
              <NavItem icon={History} label="Run History" />
            </div>
          </div>

          {/* Products */}
          <div>
            <div className="text-[10px] font-mono text-[#4b6386] uppercase tracking-widest px-2 mb-2">Products</div>
            <div className="space-y-1">
              <NavItem icon={Eye} label="Accessibility" />
              <NavItem icon={FileText} label="Req → Design → Test" active />
              <NavItem icon={GitBranch} label="PR Regression" />
            </div>
          </div>

          {/* Platform */}
          <div>
            <div className="text-[10px] font-mono text-[#4b6386] uppercase tracking-widest px-2 mb-2">Platform</div>
            <div className="space-y-1">
              <NavItem icon={Activity} label="Live Activity" />
              <NavItem icon={Network} label="Agent Catalog" />
              <NavItem icon={Cpu} label="Models & Cost" />
            </div>
          </div>
        </div>

        <div className="p-4 border-t border-[#1a233a] bg-[#050811]">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-8 h-8 bg-[#0f172a] border border-[#1e293b] rounded flex items-center justify-center text-cyan-400 font-mono text-xs">
              AD
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs text-[#e2e8f0] truncate">admin@phtn.ai</div>
              <div className="text-[10px] text-[#4b6386] font-mono uppercase">System Admin</div>
            </div>
            <button className="text-[#4b6386] hover:text-cyan-400 transition-colors">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
          
          <div className="flex items-center justify-between font-mono text-[9px] uppercase">
            <div className="text-[#4b6386]">v1.0.0 · Schema v20</div>
            <div className="flex items-center gap-1.5 text-cyan-400">
              <div className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse-fast shadow-[0_0_8px_rgba(34,211,238,0.8)]" />
              SYS.LIVE
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0 relative z-10">
        
        {/* Top telemetry bar */}
        <div className="h-8 border-b border-[#1a233a] bg-[#050811] flex items-center px-4 justify-between font-mono text-[10px] text-[#4b6386] shrink-0">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">SYS.LOAD:</span> 
              <span className="text-[#e2e8f0]">14.2%</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">AGENTS.ONLINE:</span> 
              <span className="text-[#e2e8f0]">128</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">TOKENS/SEC:</span> 
              <span className="text-cyan-400">4,209</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">QUEUE.DEPTH:</span> 
              <span className="text-[#e2e8f0]">0</span>
            </div>
          </div>
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">P95.LATENCY:</span> 
              <span className="text-[#e2e8f0]">1.2s</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-cyan-500/50">REGION:</span> 
              <span className="text-[#e2e8f0]">US-EAST-1</span>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto scroll-hidden p-6">
          <div className="max-w-6xl mx-auto space-y-6">
            
            {/* Header */}
            <header className="flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2 text-cyan-400 font-mono text-[10px] uppercase tracking-widest mb-2">
                  <Workflow className="w-3 h-3" />
                  <span>Pipeline.Active</span>
                  <span className="text-[#1a233a]">/</span>
                  <span className="text-[#4b6386]">T-MINUS.0</span>
                </div>
                <h1 className="text-2xl font-bold text-[#e2e8f0] tracking-tight mb-2">Requirements → Design → Tests</h1>
                <p className="text-sm text-[#8ea4c8] max-w-2xl">
                  Turn a feature brief (or repo URL) into requirements, design + OpenAPI, Gherkin tests, and a JMeter plan.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-2 bg-[#0a1020] border border-[#1a233a] px-3 py-1.5 rounded font-mono text-xs">
                  <span className="text-[#4b6386]">AGENTS:</span>
                  <span className="text-cyan-400 font-bold">04</span>
                </div>
              </div>
            </header>

            {/* Grid Layout */}
            <div className="grid grid-cols-12 gap-6">
              
              {/* Left Column: Config */}
              <div className="col-span-12 xl:col-span-4 flex flex-col gap-6">
                
                {/* Configuration Panel */}
                <div className="bg-[#0a1020]/80 border border-[#1a233a] rounded-sm relative overflow-hidden flex flex-col">
                  <div className="absolute top-0 left-0 w-full h-[2px] bg-gradient-to-r from-cyan-500/20 via-cyan-500/50 to-transparent" />
                  
                  <div className="px-4 py-3 border-b border-[#1a233a] flex items-center justify-between bg-[#070b16]">
                    <div className="font-mono text-[10px] text-cyan-400 tracking-widest uppercase flex items-center gap-2">
                      <Database className="w-3 h-3" />
                      Parameter.Input
                    </div>
                  </div>

                  <div className="p-4 flex-1 flex flex-col gap-4">
                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <label className="font-mono text-[10px] text-[#4b6386] uppercase">Feature.Name</label>
                      </div>
                      <input 
                        type="text" 
                        value="redeem-reward"
                        readOnly
                        className="w-full bg-[#050811] border border-[#1a233a] rounded px-3 py-2 text-sm text-[#e2e8f0] font-mono focus:outline-none focus:border-cyan-500/50"
                      />
                    </div>

                    <div className="space-y-1 flex-1 flex flex-col">
                      <div className="flex items-center justify-between">
                        <label className="font-mono text-[10px] text-[#4b6386] uppercase">Feature.Brief</label>
                        <span className="font-mono text-[9px] text-[#4b6386]">342 CHARS</span>
                      </div>
                      <textarea 
                        value="Customer can redeem a reward via POST /rewards/{id}/redeem. Idempotent on a client-supplied Idempotency-Key header. Returns 200 with the redemption record, 409 if already redeemed, 410 if expired, 404 if unknown. Emits an audit event reward.redeemed and updates the customer profile within 2 seconds."
                        readOnly
                        className="w-full flex-1 min-h-[120px] bg-[#050811] border border-[#1a233a] rounded px-3 py-2 text-[13px] text-[#e2e8f0] leading-relaxed resize-none focus:outline-none focus:border-cyan-500/50"
                      />
                    </div>

                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <label className="font-mono text-[10px] text-[#4b6386] uppercase">Repo.URL (Optional)</label>
                      </div>
                      <input 
                        type="text" 
                        placeholder="https://github.com/..."
                        readOnly
                        className="w-full bg-[#050811] border border-[#1a233a] rounded px-3 py-2 text-sm text-[#e2e8f0] font-mono focus:outline-none focus:border-cyan-500/50"
                      />
                    </div>

                    <div className="pt-2 border-t border-[#1a233a]">
                      <div className="font-mono text-[9px] text-[#4b6386] uppercase mb-2">Preset.Load</div>
                      <div className="flex flex-wrap gap-2">
                        <button className="px-2 py-1 bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-[10px] font-mono rounded hover:bg-cyan-500/20 transition-colors">Reward Redemption</button>
                        <button className="px-2 py-1 bg-[#050811] border border-[#1a233a] text-[#8ea4c8] text-[10px] font-mono rounded hover:border-[#4b6386] transition-colors">Two-Factor Enrollment</button>
                        <button className="px-2 py-1 bg-[#050811] border border-[#1a233a] text-[#8ea4c8] text-[10px] font-mono rounded hover:border-[#4b6386] transition-colors">Statement PDF Export</button>
                      </div>
                    </div>

                    <button className="w-full bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/50 text-cyan-400 font-mono text-xs py-3 rounded flex items-center justify-center gap-2 transition-colors mt-2 group cyber-border">
                      <Play className="w-3.5 h-3.5 fill-current" />
                      EXECUTE.PIPELINE
                    </button>
                  </div>
                </div>
              </div>

              {/* Right Column: Orchestration & Details */}
              <div className="col-span-12 xl:col-span-8 flex flex-col gap-6">
                
                {/* Orchestration Pipeline */}
                <div className="bg-[#0a1020]/80 border border-[#1a233a] rounded-sm relative overflow-hidden">
                  <div className="absolute top-0 left-0 w-full h-[2px] bg-gradient-to-r from-emerald-500/20 via-cyan-500/50 to-transparent" />
                  
                  <div className="px-4 py-3 border-b border-[#1a233a] flex items-center justify-between bg-[#070b16]">
                    <div className="font-mono text-[10px] text-emerald-400 tracking-widest uppercase flex items-center gap-2">
                      <Activity className="w-3 h-3" />
                      Orchestration.Status
                    </div>
                    <div className="flex items-center gap-4 text-[9px] font-mono uppercase">
                      <div className="flex items-center gap-1.5 text-emerald-400">
                        <div className="w-1.5 h-1.5 bg-emerald-400 rounded-full" /> Complete
                      </div>
                      <div className="flex items-center gap-1.5 text-cyan-400">
                        <div className="w-1.5 h-1.5 bg-cyan-400 rounded-full animate-pulse-fast shadow-[0_0_5px_currentColor]" /> Active
                      </div>
                      <div className="flex items-center gap-1.5 text-[#4b6386]">
                        <div className="w-1.5 h-1.5 bg-[#4b6386] rounded-full" /> Pending
                      </div>
                    </div>
                  </div>

                  <div className="p-6 overflow-x-auto scroll-hidden">
                    <div className="flex items-center min-w-max">
                      {/* Node 1 */}
                      <AgentNode 
                        name="Requirements Generator"
                        model="gpt-4o-mini"
                        status="succeeded"
                        time="1.2s"
                      />
                      
                      <Connector status="active" />

                      {/* Node 2 */}
                      <AgentNode 
                        name="Design Generator"
                        model="gpt-4o-mini"
                        status="running"
                        time="2.4s..."
                      />

                      <Connector status="pending" />

                      {/* Node 3 */}
                      <AgentNode 
                        name="Test Case Generator"
                        model="gpt-4o-mini"
                        status="pending"
                      />

                      <Connector status="pending" />

                      {/* Node 4 */}
                      <AgentNode 
                        name="Automation Generator"
                        model="gpt-4o-mini"
                        status="pending"
                      />
                    </div>
                  </div>
                </div>

                {/* Details Panel */}
                <div className="bg-[#0a1020]/80 border border-[#1a233a] rounded-sm flex-1 flex flex-col min-h-[300px]">
                  <div className="flex border-b border-[#1a233a] bg-[#070b16]">
                    <div className="px-4 py-3 border-r border-[#1a233a] flex items-center gap-2">
                      <div className="w-2 h-2 rounded-sm bg-cyan-400 animate-pulse-fast shadow-[0_0_8px_rgba(34,211,238,0.6)]" />
                      <span className="font-mono text-[10px] text-cyan-400 uppercase tracking-widest">Design Generator</span>
                    </div>
                    <div className="flex">
                      <button className="px-6 py-3 font-mono text-[10px] uppercase text-[#4b6386] hover:text-[#e2e8f0] border-b-2 border-transparent transition-colors">Input.Trace</button>
                      <button className="px-6 py-3 font-mono text-[10px] uppercase text-cyan-400 border-b-2 border-cyan-400 bg-cyan-500/5 transition-colors">Output.Stream</button>
                      <button className="px-6 py-3 font-mono text-[10px] uppercase text-[#4b6386] hover:text-[#e2e8f0] border-b-2 border-transparent transition-colors">Sys.Logs</button>
                    </div>
                  </div>

                  <div className="flex-1 p-4 bg-[#050811] relative overflow-hidden font-mono text-xs">
                    <div className="absolute top-0 right-0 w-64 h-full bg-gradient-to-l from-[#050811] to-transparent pointer-events-none" />
                    
                    <div className="text-[#8ea4c8] space-y-4">
                      <div>
                        <span className="text-cyan-500/50">{"// Generating OpenAPI specification..."}</span>
                        <div className="mt-2 text-[#e2e8f0]">
                          <span className="text-pink-400">openapi:</span> <span className="text-green-400">"3.0.0"</span><br/>
                          <span className="text-pink-400">info:</span><br/>
                          &nbsp;&nbsp;<span className="text-pink-400">title:</span> <span className="text-green-400">"Reward Redemption API"</span><br/>
                          &nbsp;&nbsp;<span className="text-pink-400">version:</span> <span className="text-green-400">"1.0.0"</span><br/>
                          <span className="text-pink-400">paths:</span><br/>
                          &nbsp;&nbsp;<span className="text-pink-400">/rewards/{'{'}id{'}'}/redeem:</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">post:</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">summary:</span> <span className="text-green-400">"Redeem a reward"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">parameters:</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-yellow-400">-</span> <span className="text-pink-400">name:</span> <span className="text-green-400">"id"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">in:</span> <span className="text-green-400">"path"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">required:</span> <span className="text-purple-400">true</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">schema:</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">type:</span> <span className="text-green-400">"string"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-yellow-400">-</span> <span className="text-pink-400">name:</span> <span className="text-green-400">"Idempotency-Key"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">in:</span> <span className="text-green-400">"header"</span><br/>
                          &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<span className="text-pink-400">required:</span> <span className="text-purple-400">true</span><br/>
                          <div className="flex items-center gap-2 mt-2 text-cyan-400 animate-pulse">
                            <div className="w-1.5 h-3 bg-cyan-400" />
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Results Section */}
                <div className="bg-[#0a1020]/80 border border-[#1a233a] rounded-sm flex flex-col">
                   <div className="px-4 py-3 border-b border-[#1a233a] flex items-center justify-between bg-[#070b16]">
                    <div className="font-mono text-[10px] text-[#8ea4c8] tracking-widest uppercase flex items-center gap-2">
                      <Download className="w-3 h-3" />
                      Artifact.Output
                    </div>
                  </div>
                  <div className="p-4 flex gap-3 flex-wrap">
                    <div className="px-3 py-2 border border-emerald-500/30 bg-emerald-500/10 rounded flex items-center gap-2 text-emerald-400">
                      <FileText className="w-4 h-4" />
                      <span className="font-mono text-xs">requirements.md</span>
                      <Download className="w-3 h-3 opacity-50 ml-2" />
                    </div>
                    <div className="px-3 py-2 border border-cyan-500/30 bg-cyan-500/5 rounded flex items-center gap-2 text-cyan-400/70 border-dashed">
                      <Code2 className="w-4 h-4" />
                      <span className="font-mono text-xs">design.md</span>
                      <Loader2 className="w-3 h-3 animate-spin ml-2" />
                    </div>
                    <div className="px-3 py-2 border border-[#1a233a] bg-[#050811] rounded flex items-center gap-2 text-[#4b6386]">
                      <Braces className="w-4 h-4" />
                      <span className="font-mono text-xs">openapi.yaml</span>
                    </div>
                    <div className="px-3 py-2 border border-[#1a233a] bg-[#050811] rounded flex items-center gap-2 text-[#4b6386]">
                      <Terminal className="w-4 h-4" />
                      <span className="font-mono text-xs">tests.feature</span>
                    </div>
                    <div className="px-3 py-2 border border-[#1a233a] bg-[#050811] rounded flex items-center gap-2 text-[#4b6386]">
                      <Zap className="w-4 h-4" />
                      <span className="font-mono text-xs">plan.jmx</span>
                    </div>
                  </div>
                </div>

              </div>

            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

function NavItem({ icon: Icon, label, active = false }: { icon: any; label: string; active?: boolean }) {
  return (
    <div className={`flex items-center gap-3 px-3 py-2 rounded border cursor-pointer font-mono text-xs uppercase tracking-wide transition-all ${
      active 
        ? 'bg-cyan-500/10 border-cyan-500/30 text-cyan-400' 
        : 'border-transparent text-[#8ea4c8] hover:bg-[#0a1020] hover:text-[#e2e8f0]'
    }`}>
      <Icon className="w-4 h-4" />
      <span className="truncate">{label}</span>
      {active && <div className="ml-auto w-1 h-1 bg-cyan-400 shadow-[0_0_5px_currentColor] rounded-full" />}
    </div>
  );
}

function AgentNode({ name, model, status, time }: { name: string, model: string, status: 'pending' | 'running' | 'succeeded', time?: string }) {
  
  const bgClass = status === 'succeeded' ? 'bg-emerald-500/10 border-emerald-500/30' :
                  status === 'running' ? 'bg-cyan-500/10 border-cyan-500/50 shadow-[0_0_15px_rgba(34,211,238,0.15)]' :
                  'bg-[#050811] border-[#1a233a]';
                  
  const textClass = status === 'succeeded' ? 'text-emerald-400' :
                    status === 'running' ? 'text-cyan-400' :
                    'text-[#4b6386]';
                    
  const headerClass = status === 'succeeded' ? 'bg-emerald-500/20' :
                      status === 'running' ? 'bg-cyan-500/20' :
                      'bg-[#1a233a]/50';

  return (
    <div className={`w-[200px] rounded flex flex-col border relative shrink-0 ${bgClass}`}>
      {status === 'running' && (
        <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-cyan-400 to-transparent" />
      )}
      <div className={`px-3 py-1.5 flex items-center justify-between ${headerClass}`}>
        <span className={`font-mono text-[9px] uppercase tracking-widest ${textClass}`}>Node.{status === 'succeeded' ? 'Done' : status === 'running' ? 'Exec' : 'Wait'}</span>
        {status === 'succeeded' && <CheckCircle2 className="w-3 h-3 text-emerald-400" />}
        {status === 'running' && <Loader2 className="w-3 h-3 text-cyan-400 animate-spin" />}
      </div>
      <div className="p-3">
        <div className={`font-mono text-xs font-semibold mb-1 truncate ${status === 'pending' ? 'text-[#8ea4c8]' : 'text-[#e2e8f0]'}`}>{name}</div>
        <div className="flex items-center justify-between">
          <div className="font-mono text-[9px] text-[#4b6386] bg-[#0a1020] px-1.5 py-0.5 rounded border border-[#1a233a]">{model}</div>
          {time && <div className={`font-mono text-[9px] ${textClass}`}>{time}</div>}
        </div>
      </div>
    </div>
  );
}

function Connector({ status }: { status: 'active' | 'pending' }) {
  return (
    <div className="w-10 h-[2px] flex items-center justify-center relative shrink-0">
      {status === 'active' ? (
        <>
          <div className="absolute inset-0 bg-gradient-to-r from-emerald-500/50 to-cyan-500/50" />
          <div className="absolute inset-0 overflow-hidden">
             <div className="w-4 h-full bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,1)] animate-[translate_1s_linear_infinite]" style={{ animationName: 'flowRight' }} />
          </div>
          <style>{`
            @keyframes flowRight {
              from { transform: translateX(-10px); }
              to { transform: translateX(40px); }
            }
          `}</style>
        </>
      ) : (
        <div className="absolute inset-0 bg-[#1a233a]" />
      )}
    </div>
  );
}
