import React, { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DEMO_EMAIL = "admin@phtn.ai";
const DEMO_PASSWORD = "phtnai-admin-2026";

const TERMINAL_LINES = [
  { time: "14:22:07", agent: "super-agent", action: "node_started", message: "aria_snapshot_agent", status: "running" },
  { time: "14:22:09", agent: "aria_snapshot_agent", action: "running", message: "https://example.com", status: "running" },
  { time: "14:22:14", agent: "aria_snapshot_agent", action: "snapshot_ok", message: "412 nodes, 38 violations", status: "ok" },
  { time: "14:22:15", agent: "super-agent", action: "node_started", message: "a11y_analyzer", status: "running" },
  { time: "14:22:16", agent: "a11y_analyzer", action: "evaluating", message: "WCAG 2.1 AA ruleset", status: "running" },
  { time: "14:22:21", agent: "a11y_analyzer", action: "eval_complete", message: "score: 84/100", status: "ok" },
  { time: "14:22:21", agent: "super-agent", action: "node_started", message: "requirements_generator_agent", status: "running" },
  { time: "14:22:23", agent: "requirements_generator_agent", action: "fetching", message: "JIRA EPIC-4402", status: "running" },
  { time: "14:22:28", agent: "requirements_generator_agent", action: "generated", message: "14 requirements drafted", status: "ok" },
  { time: "14:22:29", agent: "super-agent", action: "node_started", message: "design_generator_agent", status: "running" },
  { time: "14:22:31", agent: "design_generator_agent", action: "allocating", message: "context window...", status: "running" },
  { time: "14:22:38", agent: "design_generator_agent", action: "design_ok", message: "system architecture proposed", status: "ok" },
  { time: "14:22:40", agent: "super-agent", action: "node_started", message: "pr_diff_analyzer_agent", status: "running" },
  { time: "14:22:42", agent: "pr_diff_analyzer_agent", action: "cloning", message: "repo: phtnai/core-api", status: "running" },
  { time: "14:22:45", agent: "pr_diff_analyzer_agent", action: "analyzing", message: "diff +412 -89", status: "running" },
  { time: "14:22:49", agent: "pr_diff_analyzer_agent", action: "impact_score", message: "HIGH REGRESSION RISK (0.88)", status: "error" },
  { time: "14:22:50", agent: "super-agent", action: "alert_dispatched", message: "operator intervention required", status: "error" },
  { time: "14:22:50", agent: "super-agent", action: "awaiting_auth", message: "operator console lock", status: "running" }
];

export function OperatorConsole() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [visibleLines, setVisibleLines] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setVisibleLines((prev) => (prev < TERMINAL_LINES.length ? prev + 1 : prev));
    }, 150);
    return () => clearInterval(timer);
  }, []);

  const handleLogin = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setBusy(true);
    setTimeout(() => setBusy(false), 800);
  };

  const handleDemo = () => {
    setEmail(DEMO_EMAIL);
    setPassword(DEMO_PASSWORD);
    handleLogin();
  };

  return (
    <div className="flex h-screen w-full bg-white font-sans overflow-hidden">
      {/* LEFT: Terminal Control Plane (60%) */}
      <div className="hidden lg:flex w-[60%] bg-black flex-col relative">
        <style dangerouslySetInnerHTML={{ __html: `
          @keyframes scanline {
            0% { transform: translateY(-100%); }
            100% { transform: translateY(100vh); }
          }
          .scanline-effect::after {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0; height: 10px;
            background: linear-gradient(to bottom, transparent, rgba(234, 181, 113, 0.1), transparent);
            animation: scanline 8s linear infinite;
            pointer-events: none;
          }
        ` }} />
        
        {/* Status Header */}
        <div className="h-12 border-b border-white/10 flex items-center px-6 justify-between text-xs font-mono select-none">
          <div className="flex items-center gap-6 text-white/50 tracking-wider">
            <span>PHTN-SCHEMA v20</span>
            <div className="flex gap-4">
              <span className="flex items-center gap-1.5"><div className="w-1.5 h-1.5 rounded-full bg-[#EAB571]"></div> 3 products</span>
              <span className="flex items-center gap-1.5"><div className="w-1.5 h-1.5 rounded-full bg-[#EAB571]"></div> 13 sub-agents online</span>
            </div>
          </div>
          <div className="text-white/30 uppercase">Live Feed</div>
        </div>

        {/* Terminal Output */}
        <div className="flex-1 p-6 font-mono text-[13px] leading-relaxed overflow-y-auto scanline-effect relative">
          <div className="max-w-4xl mx-auto space-y-1">
            {TERMINAL_LINES.slice(0, visibleLines).map((line, idx) => (
              <div key={idx} className="flex gap-4 group hover:bg-white/[0.02] px-2 py-0.5 -mx-2 rounded transition-colors">
                <span className="text-white/40 shrink-0">[{line.time}]</span>
                <span className="text-[#EAB571] w-[240px] shrink-0 truncate">{line.agent}</span>
                <span className="text-white/30 shrink-0">·</span>
                <span className={`w-[160px] shrink-0 truncate ${
                  line.status === "ok" ? "text-[#EAB571]" : 
                  line.status === "error" ? "text-red-500" : 
                  "text-white"
                }`}>{line.action}</span>
                <span className="text-white/60 truncate">{line.message}</span>
              </div>
            ))}
            {visibleLines === TERMINAL_LINES.length && (
              <div className="flex gap-4 px-2 py-0.5 -mx-2 mt-4 animate-pulse">
                <span className="text-[#EAB571]">_</span>
              </div>
            )}
          </div>
        </div>
        
        {/* Bottom subtle gradient */}
        <div className="absolute bottom-0 left-0 right-0 h-32 bg-gradient-to-t from-black to-transparent pointer-events-none" />
      </div>

      {/* RIGHT: Login Form (40%) */}
      <div className="w-full lg:w-[40%] flex flex-col justify-between bg-white px-8 py-10 sm:px-16">
        
        {/* Top bar */}
        <div className="flex items-center justify-between">
          <img src="/__mockup/images/logo_photon.svg" alt="Photon" className="h-5" />
          <div className="font-mono text-xs text-black/40 tracking-widest uppercase">
            phtn.ai/console
          </div>
        </div>

        {/* Main Form Area */}
        <div className="w-full max-w-sm mx-auto space-y-10">
          <div>
            <h1 className="text-2xl font-medium tracking-tight">Operator Authentication</h1>
            <p className="text-black/50 text-sm mt-2">Secure access to super-agent orchestration</p>
          </div>

          <div className="border border-[#EAB571] bg-[#FFF6E8] p-4">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-widest text-black/70">
                  Demo Credentials
                </div>
                <div className="text-xs text-black/80 mt-1.5 font-mono">
                  {DEMO_EMAIL}<br/>
                  <span className="text-black/50">{DEMO_PASSWORD}</span>
                </div>
              </div>
              <Button
                type="button"
                size="sm"
                onClick={handleDemo}
                disabled={busy}
                className="rounded-none bg-black text-[#EAB571] hover:bg-black/90 font-mono text-xs uppercase tracking-wider h-8 px-3"
              >
                Auto-fill
              </Button>
            </div>
          </div>

          <form onSubmit={handleLogin} className="space-y-6">
            <div className="space-y-2">
              <Label htmlFor="email" className="text-[11px] font-bold uppercase tracking-widest text-black/60">
                Email
              </Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="rounded-none border-black/20 focus-visible:ring-[#EAB571] h-12 text-sm bg-white"
                placeholder="operator@phtn.ai"
              />
            </div>
            
            <div className="space-y-2">
              <div className="flex justify-between">
                <Label htmlFor="password" className="text-[11px] font-bold uppercase tracking-widest text-black/60">
                  Password
                </Label>
              </div>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="rounded-none border-black/20 focus-visible:ring-[#EAB571] h-12 text-sm bg-white"
                placeholder="••••••••••••••••"
              />
            </div>

            <Button
              type="submit"
              disabled={busy}
              className="w-full h-12 rounded-none bg-[#EAB571] text-black hover:bg-[#E7AA46] font-semibold tracking-wide"
            >
              {busy ? "AUTHENTICATING..." : "SIGN IN"}
            </Button>
          </form>
        </div>

        {/* Footer */}
        <div className="font-mono text-[10px] text-black/30 tracking-widest uppercase flex justify-between">
          <span>operator access</span>
          <span>session 30d</span>
          <span>audit logged</span>
        </div>
        
      </div>
    </div>
  );
}

export default OperatorConsole;
