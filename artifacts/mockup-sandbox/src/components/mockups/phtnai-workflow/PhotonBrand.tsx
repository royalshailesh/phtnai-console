import React from "react";
import { Search, ChevronDown, ArrowRight, Play, Github, Linkedin, Twitter, Check, Loader2 } from "lucide-react";

export default function PhotonBrand() {
  return (
    <div className="min-h-screen bg-black text-white font-['Inter',sans-serif] selection:bg-[#ECBB68] selection:text-black overflow-x-hidden">
      {/* Top Nav */}
      <nav className="sticky top-0 z-50 bg-black/95 backdrop-blur border-b border-white/10 px-8 h-16 flex items-center justify-between">
        <div className="flex items-center gap-12">
          <a href="#" className="flex-shrink-0">
            <img src="/__mockup/images/logo_photon.svg" alt="Photon Logo" className="h-[31px] w-auto" />
          </a>
          <div className="hidden lg:flex items-center gap-8">
            {["Who We Are", "Products", "Runs", "Agents", "Docs"].map((item) => (
              <a key={item} href="#" className="text-xs font-semibold tracking-wider uppercase text-gray-300 hover:text-white transition-colors relative group">
                {item}
                <span className="absolute -bottom-6 left-0 w-full h-[2px] bg-[#ECBB68] scale-x-0 group-hover:scale-x-100 transition-transform origin-left"></span>
              </a>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-6">
          <button className="text-gray-300 hover:text-white transition-colors">
            <Search className="w-5 h-5" />
          </button>
          <button className="flex items-center gap-1 text-xs font-semibold tracking-wider uppercase text-gray-300 hover:text-white transition-colors">
            English <ChevronDown className="w-4 h-4" />
          </button>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative w-full h-[520px] bg-[#0a0a0a] overflow-hidden flex flex-col justify-end pb-16 px-8">
        <div className="absolute inset-0 z-0">
          <img 
            src="/__mockup/images/photon-hero.png" 
            alt="Futuristic Data Center" 
            className="w-full h-full object-cover object-center opacity-60 mix-blend-luminosity"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-black via-black/50 to-transparent"></div>
          <div className="absolute inset-0 bg-gradient-to-r from-black/80 via-black/20 to-transparent"></div>
        </div>
        
        <div className="relative z-10 max-w-4xl">
          <h1 className="text-5xl lg:text-6xl font-bold tracking-tight mb-4 leading-tight">
            Agent Orchestration <br />
            <span className="text-gray-200">at Scale:</span>
          </h1>
          <p className="text-xl text-gray-300 font-light mb-8 max-w-2xl">
            Requirements → Design → Tests, end-to-end in minutes.
          </p>
          <button className="bg-[#ECBB68] text-black font-semibold px-8 py-3 w-[160px] h-[48px] flex items-center justify-center hover:bg-[#d6a55c] transition-colors uppercase tracking-widest text-xs">
            Run Pipeline
          </button>
        </div>

        {/* Slide Indicators */}
        <div className="absolute bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-3 z-10">
          <div className="w-2 h-2 rounded-full bg-[#ECBB68]"></div>
          <div className="w-2 h-2 rounded-full bg-white/30 hover:bg-white/50 cursor-pointer transition-colors"></div>
          <div className="w-2 h-2 rounded-full bg-white/30 hover:bg-white/50 cursor-pointer transition-colors"></div>
          <div className="w-2 h-2 rounded-full bg-white/30 hover:bg-white/50 cursor-pointer transition-colors"></div>
        </div>
      </section>

      {/* Carousel Labels */}
      <section className="bg-[#0a0a0a] py-6 px-8 border-b border-white/5">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            { name: "Requirements Generator", model: "gpt-4o-mini" },
            { name: "Design Generator", model: "gpt-4o-mini" },
            { name: "Test Case Generator", model: "gpt-4o-mini" },
            { name: "Automation Generator", model: "gpt-4o-mini" }
          ].map((agent, i) => (
            <div key={i} className="bg-black/50 border border-white/10 p-5 hover:border-white/30 transition-colors group cursor-pointer flex flex-col justify-between h-[120px]">
              <div>
                <h3 className="text-sm font-semibold text-white mb-1">{agent.name}</h3>
                <p className="text-xs text-gray-500 font-mono">{agent.model}</p>
              </div>
              <div className="flex items-center text-[11px] uppercase tracking-widest text-[#ECBB68] font-semibold group-hover:translate-x-1 transition-transform">
                <ArrowRight className="w-3 h-3 mr-1" /> Learn More
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Who We Are */}
      <section className="py-24 px-8 bg-black">
        <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
          <div>
            <div className="text-[#ECBB68] text-xs font-bold tracking-widest uppercase mb-4">Pipeline</div>
            <h2 className="text-4xl font-bold mb-6 tracking-tight leading-tight">Turn a feature brief into shippable tests</h2>
            <p className="text-gray-400 text-lg mb-8 leading-relaxed font-light">
              Don't spend weeks translating business requirements into technical specifications and quality assurance plans. Our agent orchestration engine ingests your feature descriptions and systematically generates comprehensive designs, API contracts, and automated test suites in a single seamless flow.
            </p>
            <a href="#" className="inline-flex items-center text-[#ECBB68] font-bold tracking-wider uppercase text-sm hover:text-[#d6a55c] transition-colors group">
              Start a Run <ArrowRight className="w-4 h-4 ml-2 group-hover:translate-x-1 transition-transform" />
            </a>
          </div>
          
          <div className="bg-[#0a0a0a] border border-white/10 p-8 rounded-sm relative">
            {/* Ambient glow */}
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-64 h-64 bg-[#ECBB68]/5 blur-[100px] rounded-full pointer-events-none"></div>
            
            <div className="space-y-4 relative z-10">
              <div className="flex items-center justify-between p-4 bg-black border border-white/10 rounded-sm">
                <div className="flex items-center gap-3">
                  <div className="w-6 h-6 rounded-full bg-green-500/20 flex items-center justify-center border border-green-500/30">
                    <Check className="w-3 h-3 text-green-500" />
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-white">Requirements Extracted</div>
                    <div className="text-xs text-gray-500 font-mono">1.2s • gpt-4o-mini</div>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between p-4 bg-black border border-[#ECBB68]/30 rounded-sm relative overflow-hidden">
                <div className="absolute left-0 top-0 bottom-0 w-1 bg-[#ECBB68]"></div>
                <div className="flex items-center gap-3">
                  <div className="w-6 h-6 flex items-center justify-center text-[#ECBB68]">
                    <Loader2 className="w-4 h-4 animate-spin" />
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-white">Generating OpenAPI Spec</div>
                    <div className="text-xs text-[#ECBB68]/70 font-mono">Running...</div>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between p-4 bg-black border border-white/5 opacity-50 rounded-sm">
                <div className="flex items-center gap-3">
                  <div className="w-6 h-6 rounded-full border border-gray-600 flex items-center justify-center">
                    <div className="w-2 h-2 rounded-full bg-gray-600"></div>
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-gray-400">Gherkin Test Generation</div>
                    <div className="text-xs text-gray-600 font-mono">Pending</div>
                  </div>
                </div>
              </div>
              
              <div className="flex items-center justify-between p-4 bg-black border border-white/5 opacity-50 rounded-sm">
                <div className="flex items-center gap-3">
                  <div className="w-6 h-6 rounded-full border border-gray-600 flex items-center justify-center">
                    <div className="w-2 h-2 rounded-full bg-gray-600"></div>
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-gray-400">JMeter Automation</div>
                    <div className="text-xs text-gray-600 font-mono">Pending</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Success Stories Strip */}
      <section className="bg-[#0a0a0a] py-16 px-8 border-t border-white/5">
        <div className="max-w-7xl mx-auto">
          <div className="text-[#ECBB68] text-xs font-bold tracking-widest uppercase mb-8">Success Stories</div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              { title: "Reward Redemption", time: "4m ago" },
              { title: "Two-Factor Enrollment", time: "12m ago" },
              { title: "Statement PDF Export", time: "1h ago" }
            ].map((story, i) => (
              <div key={i} className="group cursor-pointer relative overflow-hidden bg-black border border-white/10 aspect-video flex flex-col justify-end p-6 hover:border-white/30 transition-all">
                <div className="absolute inset-0 bg-gradient-to-t from-black via-black/50 to-transparent z-10"></div>
                <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-12 h-12 rounded-full bg-[#ECBB68]/90 flex items-center justify-center text-black opacity-0 group-hover:opacity-100 group-hover:scale-110 transition-all z-20 shadow-[0_0_20px_rgba(236,187,104,0.5)]">
                  <Play className="w-5 h-5 ml-1 fill-current" />
                </div>
                <div className="relative z-20 transform translate-y-2 group-hover:translate-y-0 transition-transform">
                  <div className="text-[#ECBB68] text-[10px] font-mono mb-2 uppercase">{story.time}</div>
                  <h3 className="text-lg font-semibold text-white tracking-tight">{story.title}</h3>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/10 bg-black py-8 px-8">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row justify-between items-center gap-4">
          <div className="text-xs text-gray-500 font-mono uppercase tracking-wider">
            © 2026 PHTN.AI · v1.0.0 · SCHEMA v20
          </div>
          <div className="flex items-center gap-6">
            <a href="#" className="text-gray-500 hover:text-[#ECBB68] transition-colors"><Github className="w-4 h-4" /></a>
            <a href="#" className="text-gray-500 hover:text-[#ECBB68] transition-colors"><Linkedin className="w-4 h-4" /></a>
            <a href="#" className="text-gray-500 hover:text-[#ECBB68] transition-colors"><Twitter className="w-4 h-4" /></a>
          </div>
        </div>
      </footer>
    </div>
  );
}
