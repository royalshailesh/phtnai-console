import React from 'react';
import './_group.css';

export function CenteredCard() {
  return (
    <div className="photon-login-wrapper">
      <div className="photon-card">
        <div className="flex flex-col items-center mb-8">
          <div className="relative mb-6">
            <div className="absolute inset-0 bg-[#E0B47C] blur-[24px] opacity-30 rounded-full" />
            <svg 
              className="w-16 h-16 relative z-10" 
              viewBox="0 0 96 108" 
              fill="none" 
              xmlns="http://www.w3.org/2000/svg"
            >
              <path fill="#E0B47C" d="M48.9,107.5c-1.2,0-2.4-0.3-3.5-0.9l-15.5-9c-2.2-1.2-3.5-3.6-3.5-6.1V69.4h-17c-3.9,0-7-3.1-7-7V32c0-2.5,1.3-4.8,3.5-6L45.4,3c2.2-1.3,4.9-1.3,7,0l39.8,23c2.2,1.2,3.5,3.6,3.5,6.1v45.6c0,2.5-1.3,4.8-3.5,6.1l-39.8,22.9C51.4,107.2,50.1,107.5,48.9,107.5z M32.4,71.4v20.1c0,0.4,0.2,0.7,0.5,0.9l15.5,9c0.3,0.2,0.7,0.2,1,0l39.8-22.9c0.3-0.2,0.5-0.5,0.5-0.9V32c0-0.4-0.2-0.7-0.5-0.9l-39.8-23c0,0,0,0,0,0c-0.3-0.2-0.7-0.2-1,0L9,31.1c-0.3,0.2-0.5,0.5-0.5,0.9v30.4c0,0.6,0.4,1,1,1h17V43.7c0-2.5,1.4-4.9,3.6-6.1l15.5-8.7c2.1-1.2,4.7-1.2,6.8,0l15.9,8.7c2.2,1.2,3.6,3.6,3.6,6.1V64c0,2.6-1.4,4.9-3.7,6.2l-15.9,8.6c-2.1,1.1-4.6,1.1-6.7,0L32.4,71.4z M32.4,64.5l16,8.9c0.3,0.2,0.7,0.2,1,0l15.9-8.6c0.3-0.2,0.5-0.5,0.5-0.9V43.7c0-0.4-0.2-0.7-0.5-0.9l-15.9-8.7c-0.3-0.2-0.7-0.2-1,0L33,42.8c-0.3,0.2-0.5,0.5-0.5,0.9V64.5z" />
            </svg>
          </div>
          <h1 className="text-2xl font-bold text-white mb-1 tracking-tight">Sign in to PHTN.AI</h1>
          <p className="text-[#888888] text-sm">Enter your credentials to continue</p>
        </div>

        <form className="space-y-4" onSubmit={e => e.preventDefault()}>
          <div className="space-y-1">
            <label className="text-xs font-medium text-[#AAAAAA] ml-1">Work Email</label>
            <input 
              type="email" 
              className="photon-input" 
              placeholder="name@company.com"
              required
            />
          </div>
          
          <div className="space-y-1">
            <div className="flex justify-between items-center ml-1">
              <label className="text-xs font-medium text-[#AAAAAA]">Password</label>
              <a href="#" className="text-xs text-[#E0B47C] hover:text-white transition-colors">Forgot password?</a>
            </div>
            <input 
              type="password" 
              className="photon-input" 
              placeholder="••••••••"
              required
            />
          </div>

          <div className="pt-2">
            <button type="button" className="photon-button">
              Sign In
            </button>
          </div>
        </form>

        <div className="mt-6 pt-6 border-t border-[#2A2A2A] text-center">
          <p className="text-sm text-[#777777]">
            New to PHTN.AI?{' '}
            <a href="#" className="text-[#E0B47C] hover:text-white font-medium transition-colors">
              Create admin account
            </a>
          </p>
        </div>
      </div>
    </div>
  );
}
