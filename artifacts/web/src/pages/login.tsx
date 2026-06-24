import { useState, useEffect, type FormEvent } from "react";
import { useLocation } from "wouter";
import { useAuth } from "@/hooks/use-auth";

const GOLD = "#E0B47C";
const BG = "#0A0A0A";

const HEX_BG_SVG = `url("data:image/svg+xml,%3Csvg width='60' height='103.92304845413264' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M30 103.92304845413264L0 86.60254037844386L0 51.96152422706632L30 34.64101615137754L60 51.96152422706632L60 86.60254037844386Z' fill='none' stroke='rgba(255%2C255%2C255%2C0.04)' stroke-width='1'/%3E%3Cpath d='M0 51.96152422706632L-30 34.64101615137754L-30 0L0 -17.32050807568877L30 0L30 34.64101615137754Z' fill='none' stroke='rgba(255%2C255%2C255%2C0.04)' stroke-width='1'/%3E%3Cpath d='M60 51.96152422706632L30 34.64101615137754L30 0L60 -17.32050807568877L90 0L90 34.64101615137754Z' fill='none' stroke='rgba(255%2C255%2C255%2C0.04)' stroke-width='1'/%3E%3C/svg%3E")`;

function PhotonMark({ size = 64 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 96 108" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path
        fill={GOLD}
        d="M48.9,107.5c-1.2,0-2.4-0.3-3.5-0.9l-15.5-9c-2.2-1.2-3.5-3.6-3.5-6.1V69.4h-17c-3.9,0-7-3.1-7-7V32
          c0-2.5,1.3-4.8,3.5-6L45.4,3c2.2-1.3,4.9-1.3,7,0l39.8,23c2.2,1.2,3.5,3.6,3.5,6.1v45.6c0,2.5-1.3,4.8-3.5,6.1
          l-39.8,22.9C51.4,107.2,50.1,107.5,48.9,107.5z
          M32.4,71.4v20.1c0,0.4,0.2,0.7,0.5,0.9l15.5,9c0.3,0.2,0.7,0.2,1,0l39.8-22.9
          c0.3-0.2,0.5-0.5,0.5-0.9V32c0-0.4-0.2-0.7-0.5-0.9l-39.8-23c0,0,0,0,0,0c-0.3-0.2-0.7-0.2-1,0L9,31.1
          c-0.3,0.2-0.5,0.5-0.5,0.9v30.4c0,0.6,0.4,1,1,1h17V43.7c0-2.5,1.4-4.9,3.6-6.1l15.5-8.7c2.1-1.2,4.7-1.2,6.8,0
          l15.9,8.7c2.2,1.2,3.6,3.6,3.6,6.1V64c0,2.6-1.4,4.9-3.7,6.2l-15.9,8.6c-2.1,1.1-4.6,1.1-6.7,0L32.4,71.4z
          M32.4,64.5l16,8.9c0.3,0.2,0.7,0.2,1,0l15.9-8.6c0.3-0.2,0.5-0.5,0.5-0.9V43.7
          c0-0.4-0.2-0.7-0.5-0.9l-15.9-8.7c-0.3-0.2-0.7-0.2-1,0L33,42.8c-0.3,0.2-0.5,0.5-0.5,0.9V64.5z"
      />
    </svg>
  );
}

type Mode = "signin" | "register";

export default function LoginPage() {
  const { user, loading, login, register } = useAuth();
  const [, navigate] = useLocation();

  const from = (() => {
    try {
      const p = new URLSearchParams(window.location.search).get("from");
      return p && p.startsWith("/") ? p : "/";
    } catch { return "/"; }
  })();

  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && user) navigate(from);
  }, [loading, user, navigate, from]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "signin") {
        await login(email, password);
      } else {
        await register(email, password);
      }
      navigate(from);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  async function handleDemo() {
    setError(null);
    setMode("signin");
    setEmail("demo@phtn.ai");
    setPassword("demo123");
    setBusy(true);
    try {
      await login("demo@phtn.ai", "demo123");
      navigate(from);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div style={{ minHeight: "100vh", background: BG, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <div style={{
          width: "28px", height: "28px", borderRadius: "50%",
          border: "2px solid #222", borderTopColor: GOLD,
          animation: "spin 0.75s linear infinite",
        }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        background: BG,
        backgroundImage: HEX_BG_SVG,
        backgroundSize: "60px 103.92px",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "'DM Sans', ui-sans-serif, system-ui, sans-serif",
        padding: "24px 16px",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* radial gold glow */}
      <div style={{
        position: "absolute",
        top: "50%", left: "50%",
        transform: "translate(-50%, -50%)",
        width: "600px", height: "600px",
        background: "radial-gradient(circle, rgba(224,180,124,0.08) 0%, transparent 60%)",
        pointerEvents: "none",
        zIndex: 0,
      }} />

      {/* card */}
      <div
        style={{
          position: "relative",
          zIndex: 1,
          width: "100%",
          maxWidth: "380px",
          padding: "40px 36px",
          background: "#121212",
          borderRadius: "16px",
          boxShadow: `
            0 25px 50px -12px rgba(0,0,0,0.8),
            0 0 0 1px rgba(255,255,255,0.05),
            0 0 20px 0 rgba(224,180,124,0.05)
          `,
        }}
      >
        {/* gradient top border */}
        <div style={{
          position: "absolute",
          inset: "-1px",
          borderRadius: "17px",
          background: "linear-gradient(180deg, rgba(224,180,124,0.18) 0%, rgba(224,180,124,0) 50%)",
          zIndex: -1,
          pointerEvents: "none",
        }} />

        {/* logo + heading */}
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", marginBottom: "32px" }}>
          <div style={{ position: "relative", marginBottom: "16px" }}>
            <div style={{
              position: "absolute", inset: 0,
              background: GOLD,
              filter: "blur(24px)",
              opacity: 0.28,
              borderRadius: "50%",
            }} />
            <div style={{ position: "relative", zIndex: 1 }}>
              <PhotonMark size={56} />
            </div>
          </div>
          <h1 style={{ fontSize: "20px", fontWeight: 700, color: "#FFFFFF", margin: "0 0 4px", letterSpacing: "-0.02em" }}>
            {mode === "signin" ? "Sign in to PHTN.AI" : "Create admin account"}
          </h1>
          <p style={{ fontSize: "13px", color: "#888", margin: 0 }}>
            {mode === "signin" ? "Enter your credentials to continue" : "Set up your admin account"}
          </p>
        </div>

        {/* form */}
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          <div>
            <label style={{ display: "block", fontSize: "11px", fontWeight: 500, color: "#AAAAAA", marginBottom: "6px", marginLeft: "2px" }}>
              Work Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="phtn-input"
              style={{
                width: "100%", boxSizing: "border-box",
                background: "#0A0A0A",
                border: "1px solid #2A2A2A",
                borderRadius: "8px",
                padding: "11px 14px",
                fontSize: "14px",
                color: "#FFFFFF",
                outline: "none",
                transition: "border-color 0.15s, box-shadow 0.15s",
              }}
              onFocus={(e) => {
                e.currentTarget.style.borderColor = GOLD;
                e.currentTarget.style.boxShadow = "0 0 0 2px rgba(224,180,124,0.2)";
              }}
              onBlur={(e) => {
                e.currentTarget.style.borderColor = "#2A2A2A";
                e.currentTarget.style.boxShadow = "none";
              }}
            />
          </div>

          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px", marginLeft: "2px" }}>
              <label style={{ fontSize: "11px", fontWeight: 500, color: "#AAAAAA" }}>Password</label>
            </div>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              style={{
                width: "100%", boxSizing: "border-box",
                background: "#0A0A0A",
                border: "1px solid #2A2A2A",
                borderRadius: "8px",
                padding: "11px 14px",
                fontSize: "14px",
                color: "#FFFFFF",
                outline: "none",
                transition: "border-color 0.15s, box-shadow 0.15s",
              }}
              onFocus={(e) => {
                e.currentTarget.style.borderColor = GOLD;
                e.currentTarget.style.boxShadow = "0 0 0 2px rgba(224,180,124,0.2)";
              }}
              onBlur={(e) => {
                e.currentTarget.style.borderColor = "#2A2A2A";
                e.currentTarget.style.boxShadow = "none";
              }}
            />
          </div>

          {error && (
            <div style={{
              fontSize: "12px", color: "#f87171",
              background: "rgba(248,113,113,0.07)",
              border: "1px solid rgba(248,113,113,0.25)",
              borderRadius: "7px",
              padding: "9px 12px",
            }}>
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            style={{
              marginTop: "4px",
              width: "100%",
              padding: "12px 16px",
              background: busy ? "#b0895a" : GOLD,
              color: "#0A0A0A",
              border: "none",
              borderRadius: "8px",
              fontSize: "14px",
              fontWeight: 600,
              cursor: busy ? "not-allowed" : "pointer",
              transition: "background 0.15s, transform 0.15s, box-shadow 0.15s",
              boxShadow: busy ? "none" : "0 4px 14px 0 rgba(224,180,124,0.22)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "8px",
            }}
            onMouseEnter={(e) => {
              if (!busy) {
                e.currentTarget.style.background = "#E8C18F";
                e.currentTarget.style.transform = "translateY(-1px)";
                e.currentTarget.style.boxShadow = "0 6px 20px 0 rgba(224,180,124,0.32)";
              }
            }}
            onMouseLeave={(e) => {
              if (!busy) {
                e.currentTarget.style.background = GOLD;
                e.currentTarget.style.transform = "translateY(0)";
                e.currentTarget.style.boxShadow = "0 4px 14px 0 rgba(224,180,124,0.22)";
              }
            }}
          >
            {busy && (
              <div style={{
                width: "14px", height: "14px", borderRadius: "50%",
                border: "2px solid rgba(10,10,10,0.35)",
                borderTopColor: "#0A0A0A",
                animation: "spin 0.7s linear infinite",
                flexShrink: 0,
              }} />
            )}
            {mode === "signin" ? "Sign In" : "Create Account"}
          </button>
        </form>

        {/* try demo */}
        <div style={{ marginTop: "14px", position: "relative", textAlign: "center" }}>
          <div style={{
            position: "absolute", top: "50%", left: 0, right: 0,
            height: "1px", background: "#2A2A2A",
          }} />
          <span style={{
            position: "relative", zIndex: 1,
            background: "#121212", padding: "0 10px",
            fontSize: "11px", color: "#555", letterSpacing: "0.05em",
          }}>OR</span>
        </div>
        <button
          type="button"
          onClick={handleDemo}
          disabled={busy}
          style={{
            marginTop: "12px",
            width: "100%", padding: "11px 16px",
            background: "transparent",
            border: "1px solid #2A2A2A",
            borderRadius: "8px",
            fontSize: "13px", fontWeight: 500,
            color: "#AAAAAA",
            cursor: busy ? "not-allowed" : "pointer",
            transition: "border-color 0.15s, color 0.15s",
            display: "flex", alignItems: "center", justifyContent: "center", gap: "8px",
          }}
          onMouseEnter={(e) => {
            if (!busy) {
              e.currentTarget.style.borderColor = GOLD + "66";
              e.currentTarget.style.color = GOLD;
            }
          }}
          onMouseLeave={(e) => {
            if (!busy) {
              e.currentTarget.style.borderColor = "#2A2A2A";
              e.currentTarget.style.color = "#AAAAAA";
            }
          }}
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <polygon points="5 3 19 12 5 21 5 3" />
          </svg>
          Try Demo
        </button>

        {/* divider + mode toggle */}
        <div style={{
          marginTop: "20px",
          paddingTop: "16px",
          borderTop: "1px solid #1A1A1A",
          textAlign: "center",
        }}>
          <p style={{ fontSize: "13px", color: "#777", margin: 0 }}>
            {mode === "signin" ? (
              <>
                New to PHTN.AI?{" "}
                <button
                  type="button"
                  onClick={() => { setMode("register"); setError(null); }}
                  style={{
                    background: "none", border: "none", cursor: "pointer",
                    color: GOLD, fontSize: "13px", fontWeight: 500, padding: 0,
                    transition: "color 0.15s",
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = "#F0F0F0"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = GOLD; }}
                >
                  Create admin account
                </button>
              </>
            ) : (
              <>
                Already have an account?{" "}
                <button
                  type="button"
                  onClick={() => { setMode("signin"); setError(null); }}
                  style={{
                    background: "none", border: "none", cursor: "pointer",
                    color: GOLD, fontSize: "13px", fontWeight: 500, padding: 0,
                    transition: "color 0.15s",
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = "#F0F0F0"; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = GOLD; }}
                >
                  Sign in
                </button>
              </>
            )}
          </p>
        </div>
      </div>

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&display=swap');
      `}</style>
    </div>
  );
}
