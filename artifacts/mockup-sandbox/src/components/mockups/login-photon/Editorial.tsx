import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DEMO_EMAIL = "admin@phtn.ai";
const DEMO_PASSWORD = "phtnai-admin-2026";

export default function Editorial() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
  };

  const handleDemo = () => {
    setEmail(DEMO_EMAIL);
    setPassword(DEMO_PASSWORD);
  };

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-white text-black font-sans">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400..900;1,400..900&family=Inter:wght@400;500;600&display=swap');
      `}</style>
      
      {/* Left Column (Editorial) */}
      <div className="w-full md:w-[60%] flex flex-col justify-between p-12 lg:p-24 border-b md:border-b-0 md:border-r border-black/10">
        <div>
          <img src="/__mockup/images/logo_photon.svg" alt="Photon" className="h-7 mb-16 md:mb-32" />
          <h1 
            className="text-[4rem] md:text-[6rem] leading-[0.95] tracking-tight font-semibold text-black"
            style={{ fontFamily: "'Playfair Display', serif" }}
          >
            Think<br />Beyond<br />The Console.
          </h1>
          <div className="h-px w-24 bg-[#EAB571] mt-12 md:mt-16" />
        </div>
        
        <div className="flex flex-wrap gap-x-4 gap-y-2 text-[10px] md:text-xs font-medium tracking-widest uppercase text-black/60 mt-16 md:mt-0">
          <span>01 Accessibility</span>
          <span className="hidden md:inline">·</span>
          <span>02 Reqs→Design</span>
          <span className="hidden md:inline">·</span>
          <span>03 PR Regression</span>
        </div>
      </div>

      {/* Right Column (Form) */}
      <div className="w-full md:w-[40%] flex flex-col justify-center px-10 py-16 md:px-16 lg:px-24">
        <div className="max-w-[340px] w-full mx-auto md:mx-0 space-y-12">
          <div className="space-y-2">
            <h2 className="text-2xl font-semibold tracking-tight text-black" style={{ fontFamily: "'Playfair Display', serif" }}>
              Sign In
            </h2>
            <p className="text-sm text-black/60 font-medium" style={{ fontFamily: "'Inter', sans-serif" }}>
              Access your enterprise console.
            </p>
          </div>

          <div className="border border-black/10 p-5 bg-[#FAFAFA]">
            <div className="flex flex-col gap-3">
              <div>
                <div className="text-[10px] font-bold uppercase tracking-widest text-black/40 mb-1" style={{ fontFamily: "'Inter', sans-serif" }}>
                  Demo Credentials
                </div>
                <div className="text-xs font-mono text-black/80">
                  {DEMO_EMAIL} / {DEMO_PASSWORD}
                </div>
              </div>
              <Button
                type="button"
                onClick={handleDemo}
                className="w-fit rounded-none bg-black text-white hover:bg-[#EAB571] hover:text-black h-8 text-xs px-4 uppercase tracking-wider font-semibold transition-colors"
                style={{ fontFamily: "'Inter', sans-serif" }}
              >
                Auto-fill
              </Button>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6" style={{ fontFamily: "'Inter', sans-serif" }}>
            <div className="space-y-2">
              <Label htmlFor="email" className="text-xs font-bold uppercase tracking-widest text-black/70">
                Email
              </Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="rounded-none border-black/20 focus-visible:ring-1 focus-visible:ring-[#EAB571] focus-visible:border-[#EAB571] h-12 text-sm bg-transparent"
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password" className="text-xs font-bold uppercase tracking-widest text-black/70">
                Password
              </Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="rounded-none border-black/20 focus-visible:ring-1 focus-visible:ring-[#EAB571] focus-visible:border-[#EAB571] h-12 text-sm bg-transparent"
                required
              />
            </div>
            
            <Button
              type="submit"
              className="w-full h-12 rounded-none bg-black text-white hover:bg-[#EAB571] hover:text-black transition-colors font-bold tracking-widest uppercase text-xs"
            >
              Sign In
            </Button>
          </form>
          
          <div className="text-[10px] uppercase tracking-widest text-black/30 text-center pt-8" style={{ fontFamily: "'Inter', sans-serif" }}>
            PHTN-SCHEMA v20 · PHTN-AGENT v10
          </div>
        </div>
      </div>
    </div>
  );
}
