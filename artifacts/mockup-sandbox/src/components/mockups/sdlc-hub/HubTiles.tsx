export function HubTiles() {
  const GOLD = "#E0B47C";
  const GOLD_LIGHT = "#EBC99A";
  const BG = "#0A0A0A";
  const CARD_BG = "#141414";
  const CARD_BORDER = "#222222";

  const products = [
    {
      id: "accessibility",
      name: "Accessibility",
      tagline: "WCAG audit in one click",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="10"/><path d="M12 8v4l3 3"/>
        </svg>
      ),
      description: "Headless browser captures the full ARIA tree, runs 11 WCAG 2.2 checks, returns a severity-ranked markdown report.",
    },
    {
      id: "reqdsgn",
      name: "Req → Design → Test",
      tagline: "Spec packs from a one-liner",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
        </svg>
      ),
      description: "4-stage LLM pipeline: requirements → design → test cases → JMeter automation. Each stage feeds the next.",
    },
    {
      id: "prregression",
      name: "PR Regression",
      tagline: "Blast-radius scoring for every PR",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><line x1="6" y1="9" x2="6" y2="21"/>
        </svg>
      ),
      description: "Builds code + feature graphs, scores each PR for regression risk, highlights which features need smoke testing.",
    },
    {
      id: "frontend-testing",
      name: "Frontend Testing Agent",
      tagline: "Jira → Playwright → Report",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>
        </svg>
      ),
      description: "Fetches Jira stories, generates Playwright tests, captures video evidence, creates bugs, syncs to Jira.",
    },
    {
      id: "backend-testing",
      name: "Backend Testing Agent",
      tagline: "Jira → BDD → API report",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>
        </svg>
      ),
      description: "Generates Behave BDD scenarios, runs API tests, shows live logs, creates bugs, retests after fixes.",
    },
    {
      id: "ba-agent",
      name: "BA Agent",
      tagline: "Raw brief → Jira backlog",
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
        </svg>
      ),
      description: "Converts raw business input into PRD, epics, user stories, acceptance criteria, and publishes to Jira.",
    },
  ];

  return (
    <div
      className="min-h-screen"
      style={{
        background: BG,
        fontFamily: "'Inter', 'DM Sans', ui-sans-serif, system-ui, sans-serif",
      }}
    >
      {/* TOP NAV */}
      <header
        style={{
          background: "#0D0D0D",
          borderBottom: "1px solid #1e1e1e",
          height: "52px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 32px",
          position: "sticky",
          top: 0,
          zIndex: 40,
        }}
      >
        {/* Logo */}
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          {/* Photon hexagonal "P" mark */}
          <svg width="28" height="28" viewBox="0 0 100 100" fill="none" strokeLinejoin="round" strokeLinecap="round">
            <path
              d="M50 7 L87 28.5 L87 71.5 L50 93 L13 71.5 L13 28.5 Z"
              stroke={GOLD}
              strokeWidth="7"
              fill="none"
            />
            <path
              d="M54 28 L76 41 L76 59 L54 72 L38 59 L38 41 Z"
              stroke={GOLD}
              strokeWidth="7"
              fill="none"
            />
          </svg>
          <span
            style={{
              color: "#fff",
              fontWeight: 700,
              fontSize: "15px",
              letterSpacing: "0.02em",
            }}
          >
            PHOTON
          </span>
          <span
            style={{
              color: "#444",
              fontWeight: 400,
              fontSize: "15px",
              margin: "0 4px",
            }}
          >
            /
          </span>
          <span
            style={{
              color: "#888",
              fontWeight: 500,
              fontSize: "13px",
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            SDLC Platform
          </span>
        </div>

        {/* Right side */}
        <div style={{ display: "flex", alignItems: "center", gap: "20px" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              fontSize: "11px",
              color: "#555",
              textTransform: "uppercase",
              letterSpacing: "0.1em",
            }}
          >
            <span
              style={{
                width: "6px",
                height: "6px",
                borderRadius: "50%",
                background: "#4ade80",
                display: "inline-block",
              }}
            />
            6 Agents Online
          </div>
          <div
            style={{
              width: "30px",
              height: "30px",
              borderRadius: "50%",
              background: GOLD,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "11px",
              fontWeight: 700,
              color: "#000",
            }}
          >
            AD
          </div>
        </div>
      </header>

      {/* HERO */}
      <div
        style={{
          padding: "52px 64px 40px",
          borderBottom: "1px solid #1a1a1a",
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Subtle grid */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            opacity: 0.03,
            backgroundImage:
              "linear-gradient(rgba(196,146,42,0.8) 1px, transparent 1px), linear-gradient(90deg, rgba(196,146,42,0.8) 1px, transparent 1px)",
            backgroundSize: "60px 60px",
          }}
        />
        <div style={{ position: "relative" }}>
          <div
            style={{
              height: "3px",
              width: "40px",
              background: GOLD,
              marginBottom: "20px",
              borderRadius: "2px",
            }}
          />
          <h1
            style={{
              fontSize: "36px",
              fontWeight: 700,
              color: "#fff",
              margin: 0,
              letterSpacing: "-0.02em",
              lineHeight: 1.15,
            }}
          >
            SDLC Platform
          </h1>
          <p
            style={{
              fontSize: "14px",
              color: "#666",
              marginTop: "10px",
              maxWidth: "520px",
              lineHeight: 1.6,
            }}
          >
            End-to-end delivery intelligence — from requirements to regression, accessibility to release. Click any agent to launch it in-context.
          </p>
        </div>
      </div>

      {/* TILES GRID */}
      <div
        style={{
          padding: "40px 64px 60px",
        }}
      >
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: "20px",
          }}
        >
          {products.map((p) => (
            <div
              key={p.id}
              style={{
                background: CARD_BG,
                border: `1px solid ${CARD_BORDER}`,
                borderRadius: "10px",
                padding: "24px",
                cursor: "pointer",
                transition: "border-color 0.2s, box-shadow 0.2s",
                position: "relative",
                overflow: "hidden",
                display: "flex",
                flexDirection: "column",
                height: "100%",
              }}
              onMouseEnter={(e) => {
                (e.currentTarget as HTMLElement).style.borderColor = GOLD;
                (e.currentTarget as HTMLElement).style.boxShadow = `0 0 0 1px ${GOLD}30, 0 8px 32px rgba(196,146,42,0.12)`;
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLElement).style.borderColor = CARD_BORDER;
                (e.currentTarget as HTMLElement).style.boxShadow = "none";
              }}
            >
              {/* Top row: icon */}
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  justifyContent: "space-between",
                  marginBottom: "18px",
                }}
              >
                {/* Icon box */}
                <div
                  style={{
                    width: "44px",
                    height: "44px",
                    borderRadius: "8px",
                    background: `${GOLD}18`,
                    border: `1px solid ${GOLD}30`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    color: GOLD_LIGHT,
                  }}
                >
                  {p.icon}
                </div>
              </div>

              {/* Name + tagline */}
              <div style={{ marginBottom: "12px" }}>
                <div
                  style={{
                    fontSize: "15px",
                    fontWeight: 600,
                    color: "#f0f0f0",
                    marginBottom: "4px",
                  }}
                >
                  {p.name}
                </div>
                <div
                  style={{
                    fontSize: "12px",
                    color: GOLD,
                    fontWeight: 500,
                    letterSpacing: "0.01em",
                  }}
                >
                  {p.tagline}
                </div>
              </div>

              {/* Description */}
              <p
                style={{
                  fontSize: "12px",
                  color: "#555",
                  lineHeight: 1.6,
                  margin: "0 0 20px",
                }}
              >
                {p.description}
              </p>

              {/* Launch CTA */}
              <button
                style={{
                  width: "100%",
                  background: GOLD,
                  border: "none",
                  borderRadius: "7px",
                  color: "#000",
                  fontSize: "12px",
                  fontWeight: 700,
                  padding: "10px 0",
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "6px",
                  letterSpacing: "0.03em",
                  marginTop: "auto",
                }}
              >
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="5 3 19 12 5 21 5 3"/>
                </svg>
                Launch
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* FOOTER */}
      <div
        style={{
          borderTop: "1px solid #141414",
          padding: "14px 64px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <span style={{ fontSize: "11px", color: "#333", letterSpacing: "0.06em", textTransform: "uppercase" }}>
          © 2026 Photon Interactive
        </span>
        <span style={{ fontSize: "10px", color: "#333", fontFamily: "monospace" }}>
          SDLC Platform · v1.0 · PHTN-SCHEMA v20
        </span>
      </div>
    </div>
  );
}
