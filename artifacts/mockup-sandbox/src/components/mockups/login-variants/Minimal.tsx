import React from 'react';

export function Minimal() {
  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#0A0A0A' }} className="text-white font-sans">
      <div style={{ width: '100%', maxWidth: '320px', padding: '0 24px' }} className="flex flex-col items-center">
        {/* Logo and Brand */}
        <div className="flex flex-col items-center mb-12">
          <svg viewBox="0 0 96 108" width="32" height="32" className="mb-6">
            <path fill="#E0B47C" d="M48.9,107.5c-1.2,0-2.4-0.3-3.5-0.9l-15.5-9c-2.2-1.2-3.5-3.6-3.5-6.1V69.4h-17c-3.9,0-7-3.1-7-7V32c0-2.5,1.3-4.8,3.5-6L45.4,3c2.2-1.3,4.9-1.3,7,0l39.8,23c2.2,1.2,3.5,3.6,3.5,6.1v45.6c0,2.5-1.3,4.8-3.5,6.1l-39.8,22.9C51.4,107.2,50.1,107.5,48.9,107.5z M32.4,71.4v20.1c0,0.4,0.2,0.7,0.5,0.9l15.5,9c0.3,0.2,0.7,0.2,1,0l39.8-22.9c0.3-0.2,0.5-0.5,0.5-0.9V32c0-0.4-0.2-0.7-0.5-0.9l-39.8-23c0,0,0,0,0,0c-0.3-0.2-0.7-0.2-1,0L9,31.1c-0.3,0.2-0.5,0.5-0.5,0.9v30.4c0,0.6,0.4,1,1,1h17V43.7c0-2.5,1.4-4.9,3.6-6.1l15.5-8.7c2.1-1.2,4.7-1.2,6.8,0l15.9,8.7c2.2,1.2,3.6,3.6,3.6,6.1V64c0,2.6-1.4,4.9-3.7,6.2l-15.9,8.6c-2.1,1.1-4.6,1.1-6.7,0L32.4,71.4z M32.4,64.5l16,8.9c0.3,0.2,0.7,0.2,1,0l15.9-8.6c0.3-0.2,0.5-0.5,0.5-0.9V43.7c0-0.4-0.2-0.7-0.5-0.9l-15.9-8.7c-0.3-0.2-0.7-0.2-1,0L33,42.8c-0.3,0.2-0.5,0.5-0.5,0.9V64.5z" />
          </svg>
          <h1 className="text-[28px] font-bold tracking-tight text-[#F5F5F5]">PHTN.AI</h1>
        </div>

        {/* Separator */}
        <div className="w-full h-[1px] mb-12" style={{ backgroundColor: 'rgba(224, 180, 124, 0.2)' }} />

        {/* Form */}
        <form className="w-full flex flex-col gap-8" onSubmit={e => e.preventDefault()}>
          <input 
            type="email" 
            placeholder="Email address" 
            className="w-full bg-transparent outline-none text-[#F5F5F5] placeholder-[#666666] pb-3 text-sm transition-colors focus:border-[#E0B47C] hover:border-[#E0B47C66]"
            style={{ borderBottom: '1px solid #E0B47C44' }}
          />
          <input 
            type="password" 
            placeholder="Password" 
            className="w-full bg-transparent outline-none text-[#F5F5F5] placeholder-[#666666] pb-3 text-sm transition-colors focus:border-[#E0B47C] hover:border-[#E0B47C66]"
            style={{ borderBottom: '1px solid #E0B47C44' }}
          />

          <button 
            type="button" 
            className="w-full mt-4 py-3 text-sm font-medium transition-all duration-300 ease-in-out hover:bg-[#E0B47C] hover:text-[#0A0A0A]"
            style={{ border: '1px solid #E0B47C', color: '#E0B47C', backgroundColor: 'transparent' }}
          >
            Sign In
          </button>
        </form>

        <a href="#" className="mt-8 text-xs text-[#666666] hover:text-[#E0B47C] transition-colors">
          Create admin account
        </a>
      </div>
    </div>
  );
}
