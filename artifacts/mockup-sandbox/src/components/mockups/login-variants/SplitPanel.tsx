import React from 'react';

export function SplitPanel() {
  return (
    <div style={{ minHeight: '100vh', display: 'flex', fontFamily: 'Inter, system-ui, sans-serif' }}>
       {/* Left Panel */}
       <div style={{ flex: 1, backgroundColor: '#0D0D0D', position: 'relative', overflow: 'hidden', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          {/* Hex Pattern Background */}
          <div style={{
            position: 'absolute',
            inset: 0,
            opacity: 0.03,
            backgroundImage: `url("data:image/svg+xml,%3Csvg width='40' height='69.28203230275509' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M40 17.32050807568877L20 28.867513459481285 0 17.32050807568877V-5.773502691896257l20-11.547005383792516L40-5.773502691896257V17.32050807568877zm0 46.18802153517002L20 75.0555349946513 0 63.50852961085878V40.41451884328126l20-11.547005383792516L40 40.41451884328126V63.50852961085878zM20 51.96152422706629L0 63.50852961085878V40.41451884328126l20-11.547005383792516 20 11.547005383792516V63.50852961085878L20 51.96152422706629z' fill='none' stroke='%23E0B47C' stroke-width='1'/%3E%3C/svg%3E")`,
            backgroundSize: '40px',
          }} />
          <div style={{ position: 'relative', zIndex: 10, textAlign: 'center', maxWidth: '400px', padding: '0 2rem' }}>
             <svg width="80" height="90" viewBox="0 0 96 108" fill="none" xmlns="http://www.w3.org/2000/svg" style={{ margin: '0 auto 2rem auto' }}>
                <path fill="#E0B47C" d="M48.9,107.5c-1.2,0-2.4-0.3-3.5-0.9l-15.5-9c-2.2-1.2-3.5-3.6-3.5-6.1V69.4h-17c-3.9,0-7-3.1-7-7V32c0-2.5,1.3-4.8,3.5-6L45.4,3c2.2-1.3,4.9-1.3,7,0l39.8,23c2.2,1.2,3.5,3.6,3.5,6.1v45.6c0,2.5-1.3,4.8-3.5,6.1l-39.8,22.9C51.4,107.2,50.1,107.5,48.9,107.5z M32.4,71.4v20.1c0,0.4,0.2,0.7,0.5,0.9l15.5,9c0.3,0.2,0.7,0.2,1,0l39.8-22.9c0.3-0.2,0.5-0.5,0.5-0.9V32c0-0.4-0.2-0.7-0.5-0.9l-39.8-23c0,0,0,0,0,0c-0.3-0.2-0.7-0.2-1,0L9,31.1c-0.3,0.2-0.5,0.5-0.5,0.9v30.4c0,0.6,0.4,1,1,1h17V43.7c0-2.5,1.4-4.9,3.6-6.1l15.5-8.7c2.1-1.2,4.7-1.2,6.8,0l15.9,8.7c2.2,1.2,3.6,3.6,3.6,6.1V64c0,2.6-1.4,4.9-3.7,6.2l-15.9,8.6c-2.1,1.1-4.6,1.1-6.7,0L32.4,71.4z M32.4,64.5l16,8.9c0.3,0.2,0.7,0.2,1,0l15.9-8.6c0.3-0.2,0.5-0.5,0.5-0.9V43.7c0-0.4-0.2-0.7-0.5-0.9l-15.9-8.7c-0.3-0.2-0.7-0.2-1,0L33,42.8c-0.3,0.2-0.5,0.5-0.5,0.9V64.5z" />
             </svg>
             <h1 style={{ color: '#E0B47C', fontSize: '2.5rem', fontWeight: 600, letterSpacing: '0.05em', marginBottom: '0.5rem', margin: 0 }}>PHTN.AI</h1>
             <h2 style={{ color: '#888', fontSize: '1rem', fontWeight: 400, textTransform: 'uppercase', letterSpacing: '0.15em', margin: '0.5rem 0 2rem 0' }}>SDLC Platform</h2>
             <p style={{ color: '#666', fontSize: '1.125rem', lineHeight: 1.6, margin: 0 }}>
               Unified AI for your entire software lifecycle.
             </p>
          </div>
       </div>

       {/* Right Panel */}
       <div style={{ flex: 1, backgroundColor: '#0A0A0A', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <div style={{ width: '100%', maxWidth: '320px', padding: '2rem' }}>
            <h2 style={{ color: '#FFF', fontSize: '1.5rem', fontWeight: 500, marginBottom: '2.5rem', marginTop: 0 }}>Sign In</h2>
            
            <form style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }} onSubmit={e => e.preventDefault()}>
              <div>
                <label style={{ display: 'block', color: '#b89d79', fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>
                  Email Address
                </label>
                <input 
                  type="email" 
                  style={{
                    width: '100%',
                    backgroundColor: 'transparent',
                    border: '1px solid #222',
                    color: '#FFF',
                    padding: '0.75rem 1rem',
                    fontSize: '1rem',
                    outline: 'none',
                    boxSizing: 'border-box',
                    transition: 'border-color 0.2s, box-shadow 0.2s',
                    borderRadius: '4px'
                  }}
                  onFocus={(e) => {
                    e.target.style.borderColor = '#E0B47C';
                    e.target.style.boxShadow = '0 0 0 1px rgba(224, 180, 124, 0.2)';
                  }}
                  onBlur={(e) => {
                    e.target.style.borderColor = '#222';
                    e.target.style.boxShadow = 'none';
                  }}
                  placeholder="name@company.com"
                />
              </div>

              <div>
                <label style={{ display: 'block', color: '#b89d79', fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>
                  Password
                </label>
                <input 
                  type="password" 
                  style={{
                    width: '100%',
                    backgroundColor: 'transparent',
                    border: '1px solid #222',
                    color: '#FFF',
                    padding: '0.75rem 1rem',
                    fontSize: '1rem',
                    outline: 'none',
                    boxSizing: 'border-box',
                    transition: 'border-color 0.2s, box-shadow 0.2s',
                    borderRadius: '4px'
                  }}
                  onFocus={(e) => {
                    e.target.style.borderColor = '#E0B47C';
                    e.target.style.boxShadow = '0 0 0 1px rgba(224, 180, 124, 0.2)';
                  }}
                  onBlur={(e) => {
                    e.target.style.borderColor = '#222';
                    e.target.style.boxShadow = 'none';
                  }}
                  placeholder="••••••••"
                />
              </div>

              <button style={{
                width: '100%',
                backgroundColor: '#E0B47C',
                color: '#0A0A0A',
                border: 'none',
                borderRadius: '4px',
                padding: '0.875rem',
                fontSize: '0.875rem',
                fontWeight: 600,
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                cursor: 'pointer',
                marginTop: '1rem',
                transition: 'background-color 0.2s'
              }}
              onMouseOver={(e) => e.target.style.backgroundColor = '#D0A36B'}
              onMouseOut={(e) => e.target.style.backgroundColor = '#E0B47C'}>
                Sign In
              </button>

              <div style={{ textAlign: 'center', marginTop: '1.5rem' }}>
                <a href="#" style={{ color: '#666', fontSize: '0.875rem', textDecoration: 'none', transition: 'color 0.2s' }}
                   onMouseOver={(e) => e.target.style.color = '#E0B47C'}
                   onMouseOut={(e) => e.target.style.color = '#666'}>
                  Create admin account
                </a>
              </div>
            </form>
          </div>
       </div>
    </div>
  );
}
