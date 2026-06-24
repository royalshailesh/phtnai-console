import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import "./_group.css";

export function Cinematic() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleDemoLogin = (e: React.MouseEvent) => {
    e.preventDefault();
    setEmail("admin@phtn.ai");
    setPassword("phtnai-admin-2026");
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Visual mockup only
  };

  return (
    <div className="min-h-screen w-full relative bg-black text-white overflow-hidden flex items-center justify-center font-sans">
      {/* Background Image / Effects */}
      <div 
        className="absolute inset-0 z-0 bg-cover bg-center bg-no-repeat opacity-60 mix-blend-lighten"
        style={{ backgroundImage: "url('/__mockup/images/photon_hero_cinematic.png')" }}
      />
      <div className="absolute inset-0 z-0 photon-cinematic-bg pointer-events-none mix-blend-screen" />
      
      {/* Brand Header */}
      <div className="absolute top-0 left-0 p-8 z-20 w-full">
        <div className="flex flex-col gap-4">
          <img src="/__mockup/images/logo_photon.svg" alt="Photon Logo" className="h-8 w-auto brightness-0 invert object-contain object-left" />
          <div className="w-12 h-px bg-[#EAB571]/50"></div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-white/50">
            Enterprise AI. Orchestrated.
          </div>
        </div>
      </div>

      {/* Login Card */}
      <div className="relative z-10 w-full max-w-md px-6">
        <div className="photon-cinematic-card p-10 sm:p-12 w-full flex flex-col gap-8">
          
          <div className="space-y-2">
            <h1 className="text-3xl font-medium tracking-tight text-white">Sign in</h1>
            <p className="text-sm text-white/50">
              Access the PHTN.AI Console
            </p>
          </div>

          {/* Demo Banner */}
          <div className="border border-[#EAB571]/30 bg-black/40 p-4 flex flex-col gap-3">
            <div className="flex items-center justify-between gap-4">
              <div>
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#EAB571]">Demo Credentials</div>
                <div className="text-xs font-mono text-white/70 mt-1">admin@phtn.ai</div>
                <div className="text-xs font-mono text-white/70">phtnai-admin-2026</div>
              </div>
              <Button 
                variant="outline" 
                size="sm" 
                onClick={handleDemoLogin}
                className="photon-cinematic-demo-btn h-8 px-3 text-xs"
              >
                Auto-fill
              </Button>
            </div>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="space-y-2">
              <Label htmlFor="email" className="text-xs uppercase tracking-wider text-white/60">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="photon-cinematic-input h-11"
                placeholder="Enter your email"
                required
              />
            </div>
            
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label htmlFor="password" className="text-xs uppercase tracking-wider text-white/60">Password</Label>
                <a href="#" className="text-xs text-[#EAB571] hover:text-[#E7AA46] transition-colors">Forgot?</a>
              </div>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="photon-cinematic-input h-11"
                placeholder="Enter your password"
                required
              />
            </div>

            <Button type="submit" className="photon-cinematic-btn w-full h-12 text-sm mt-2">
              Sign In
            </Button>
          </form>

        </div>
      </div>
      
      {/* Footer */}
      <div className="absolute bottom-0 left-0 p-8 z-20 w-full flex justify-between items-center text-[10px] text-white/30 uppercase tracking-widest">
        <span>© 2026 Photon AI</span>
        <span>Strictly Confidential</span>
      </div>
    </div>
  );
}

export default Cinematic;
