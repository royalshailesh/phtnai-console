import { useLocation } from "wouter";
import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { api } from "@/lib/api";

const GOLD = "#E0B47C";

function PhotonMark({ size = 18 }: { size?: number }) {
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
const GOLD_LIGHT = "#EBC99A";
const BG = "#0A0A0A";
const CARD_BG = "#141414";
const CARD_BORDER = "#222222";

type Tile = {
  id: string;
  name: string;
  tagline: string;
  description: string;
  icon: ReactNode;
  status: "live" | "soon";
  externalUrl?: string;
};

const TILES: Tile[] = [
  {
    id: "accessibility",
    name: "Accessibility",
    tagline: "WCAG audit in one click",
    status: "live",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" /><path d="M12 8v4l3 3" />
      </svg>
    ),
    description:
      "Headless browser captures the full ARIA tree, runs 11 WCAG 2.2 checks, returns a severity-ranked markdown report.",
  },
  {
    id: "reqdsgn",
    name: "Req → Design → Test",
    tagline: "Spec packs from a one-liner",
    status: "live",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" />
      </svg>
    ),
    description:
      "4-stage LLM pipeline: requirements → design → test cases → JMeter automation. Each stage feeds the next.",
  },
  {
    id: "prregression",
    name: "PR Regression",
    tagline: "Blast-radius scoring for every PR",
    status: "live",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="18" cy="18" r="3" /><circle cx="6" cy="6" r="3" /><path d="M13 6h3a2 2 0 0 1 2 2v7" /><line x1="6" y1="9" x2="6" y2="21" />
      </svg>
    ),
    description:
      "Builds code + feature graphs, scores each PR for regression risk, highlights which features need smoke testing.",
  },
  {
    id: "frontend-testing",
    name: "Frontend Testing Agent",
    tagline: "Jira → Playwright → Report",
    status: "live",
    externalUrl: "https://az-dev.phtn.ai/qa-agent-frontend",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <polyline points="16 18 22 12 16 6" /><polyline points="8 6 2 12 8 18" />
      </svg>
    ),
    description:
      "Fetches Jira stories, generates Playwright tests, captures video evidence, creates bugs, syncs to Jira.",
  },
  {
    id: "backend-testing",
    name: "Backend Testing Agent",
    tagline: "Jira → BDD → API report",
    status: "live",
    externalUrl: "https://az-qa.phtn.ai/qa-agent-frontend/frontend/",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="3" width="20" height="14" rx="2" /><line x1="8" y1="21" x2="16" y2="21" /><line x1="12" y1="17" x2="12" y2="21" />
      </svg>
    ),
    description:
      "Generates Behave BDD scenarios, runs API tests, shows live logs, creates bugs, retests after fixes.",
  },
  {
    id: "ba-agent",
    name: "BA Agent",
    tagline: "Raw brief → Jira backlog",
    status: "live",
    externalUrl: "https://ba-frontend.proudpebble-f3c88d03.centralus.azurecontainerapps.io/",
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" />
      </svg>
    ),
    description:
      "Converts raw business input into PRD, epics, user stories, acceptance criteria, and publishes to Jira.",
  },
];

export default function HubPage() {
  const [, setLoc] = useLocation();
  const [embed, setEmbed] = useState<{ url: string; name: string } | null>(null);
  const [iframeLoading, setIframeLoading] = useState(false);
  const productsQ = useQuery({ queryKey: ["products"], queryFn: api.listProducts });
  const liveProducts = new Set<string>((productsQ.data ?? []).map((p) => p.product));

  const isLaunchable = (t: Tile) =>
    !!t.externalUrl || t.status === "live";

  return (
    <div
      className="min-h-screen"
      style={{ background: BG, fontFamily: "'Inter', 'DM Sans', ui-sans-serif, system-ui, sans-serif" }}
    >
      {/* EXTERNAL APP OVERLAY */}
      {embed && (
        <div
          style={{
            position: "fixed", inset: 0, zIndex: 100,
            background: "#0A0A0A",
            display: "flex", flexDirection: "column",
          }}
        >
          {/* overlay top bar */}
          <div
            style={{
              height: "44px", flexShrink: 0,
              background: "#0D0D0D",
              borderBottom: "1px solid #1e1e1e",
              display: "flex", alignItems: "center", gap: "12px",
              padding: "0 20px",
            }}
          >
            <button
              type="button"
              onClick={() => setEmbed(null)}
              style={{
                display: "flex", alignItems: "center", gap: "6px",
                background: "none", border: "none", cursor: "pointer",
                fontSize: "12px", color: "#888", letterSpacing: "0.03em",
                padding: "4px 8px", borderRadius: "6px",
              }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.color = "#fff"; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.color = "#888"; }}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="15 18 9 12 15 6" />
              </svg>
              Hub
            </button>
            <div style={{ width: "1px", height: "16px", background: "#222" }} />
            <span style={{ fontSize: "13px", fontWeight: 500, color: "#f0f0f0" }}>{embed.name}</span>
            {/* open-in-new-tab fallback — always visible for sites that block embedding */}
            <a
              href={embed.url}
              target="_blank"
              rel="noopener noreferrer"
              title="Use this once to sign in to Jira — Atlassian's login can't load inside the console"
              style={{
                marginLeft: "auto",
                display: "flex", alignItems: "center", gap: "5px",
                fontSize: "11px", color: "#666",
                textDecoration: "none",
                padding: "4px 10px", borderRadius: "6px",
                border: "1px solid #2a2a2a",
                transition: "color 0.15s, border-color 0.15s",
              }}
              onMouseEnter={(e) => {
                const el = e.currentTarget as HTMLAnchorElement;
                el.style.color = GOLD; el.style.borderColor = GOLD + "66";
              }}
              onMouseLeave={(e) => {
                const el = e.currentTarget as HTMLAnchorElement;
                el.style.color = "#666"; el.style.borderColor = "#2a2a2a";
              }}
            >
              <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                <polyline points="15 3 21 3 21 9" /><line x1="10" y1="14" x2="21" y2="3" />
              </svg>
              Open in new tab
            </a>
          </div>
          {/* spinner while iframe loads */}
          {iframeLoading && (
            <div style={{
              position: "absolute", top: "44px", left: 0, right: 0, bottom: 0,
              display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
              background: "#0A0A0A", zIndex: 1, gap: "16px",
            }}>
              <div style={{
                width: "32px", height: "32px", borderRadius: "50%",
                border: `2px solid #222`, borderTopColor: GOLD,
                animation: "spin 0.75s linear infinite",
              }} />
              <span style={{ fontSize: "12px", color: "#AAAAAA" }}>Loading {embed.name}…</span>
            </div>
          )}
          {/* spinning keyframes */}
          <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
          {/* embedded app */}
          <iframe
            key={embed.url}
            src={embed.url}
            style={{ flex: 1, border: "none", width: "100%", height: "100%" }}
            title={embed.name}
            allow="fullscreen"
            onLoad={() => setIframeLoading(false)}
          />
        </div>
      )}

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
        <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "7px" }}>
            <PhotonMark size={20} />
            <span style={{ fontSize: "12px", fontWeight: 700, color: GOLD, letterSpacing: "0.08em" }}>PHTN.AI</span>
          </div>
          <span style={{ color: "#3a3a3a", fontWeight: 400, fontSize: "16px" }}>/</span>
          <span style={{ color: "#888", fontWeight: 500, fontSize: "13px", letterSpacing: "0.08em", textTransform: "uppercase" }}>
            SDLC Platform
          </span>
        </div>

      </header>

      {/* HERO */}
      <div style={{ padding: "52px 64px 40px", borderBottom: "1px solid #1a1a1a", position: "relative", overflow: "hidden" }}>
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
          <div style={{ height: "3px", width: "40px", background: GOLD, marginBottom: "20px", borderRadius: "2px" }} />
          <h1 style={{ fontSize: "36px", fontWeight: 700, color: "#fff", margin: 0, letterSpacing: "-0.02em", lineHeight: 1.15 }}>
            SDLC Platform
          </h1>
          <p style={{ fontSize: "14px", color: "#C0C0C0", marginTop: "10px", maxWidth: "520px", lineHeight: 1.6 }}>
            End-to-end delivery intelligence — from requirements to regression, accessibility to release. Click any agent to
            launch it in-context.
          </p>
        </div>
      </div>

      {/* TILES GRID */}
      <div style={{ padding: "40px 64px 60px" }}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "20px" }}>
          {TILES.map((t) => {
            const launchable = isLaunchable(t);
            const soon = t.status === "soon";

            const cardStyle: React.CSSProperties = {
              background: CARD_BG,
              border: `1px solid ${CARD_BORDER}`,
              borderRadius: "10px",
              padding: "24px",
              transition: "border-color 0.2s, box-shadow 0.2s",
              position: "relative",
              overflow: "hidden",
              display: "flex",
              flexDirection: "column",
              height: "100%",
              textAlign: "left",
              font: "inherit",
              opacity: soon ? 0.55 : 1,
              cursor: launchable ? "pointer" : "default",
            };

            const body = (
              <>
                {/* Top row: icon */}
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: "18px" }}>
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
                    {t.icon}
                  </div>
                  {soon && (
                    <span
                      style={{
                        fontSize: "9.5px",
                        fontWeight: 700,
                        letterSpacing: "0.12em",
                        textTransform: "uppercase",
                        color: "#777",
                        border: "1px solid #333",
                        borderRadius: "999px",
                        padding: "3px 8px",
                      }}
                    >
                      Coming soon
                    </span>
                  )}
                </div>

                {/* Name + tagline */}
                <div style={{ marginBottom: "12px" }}>
                  <div style={{ fontSize: "15px", fontWeight: 600, color: "#f0f0f0", marginBottom: "4px" }}>{t.name}</div>
                  <div style={{ fontSize: "12px", color: GOLD, fontWeight: 500, letterSpacing: "0.01em" }}>{t.tagline}</div>
                </div>

                {/* Description */}
                <p style={{ fontSize: "12px", color: "#C0C0C0", lineHeight: 1.6, margin: "0 0 20px" }}>{t.description}</p>

                {/* CTA — purely presentational; the whole card is the control */}
                {soon ? (
                  <span
                    style={{
                      width: "100%",
                      background: "transparent",
                      border: "1px solid #2a2a2a",
                      borderRadius: "7px",
                      color: "#666",
                      fontSize: "12px",
                      fontWeight: 700,
                      padding: "10px 0",
                      letterSpacing: "0.03em",
                      marginTop: "auto",
                      textAlign: "center",
                    }}
                  >
                    Coming soon
                  </span>
                ) : (
                  <span
                    style={{
                      width: "100%",
                      background: GOLD,
                      borderRadius: "7px",
                      color: "#000",
                      fontSize: "12px",
                      fontWeight: 700,
                      padding: "10px 0",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      gap: "6px",
                      letterSpacing: "0.03em",
                      marginTop: "auto",
                    }}
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <polygon points="5 3 19 12 5 21 5 3" />
                    </svg>
                    Launch
                  </span>
                )}
              </>
            );

            if (!launchable) {
              return (
                <div key={t.id} style={cardStyle} aria-disabled={soon ? true : undefined}>
                  {body}
                </div>
              );
            }

            const onEnter = (e: React.SyntheticEvent) => {
              (e.currentTarget as HTMLElement).style.borderColor = GOLD;
              (e.currentTarget as HTMLElement).style.boxShadow = `0 0 0 1px ${GOLD}30, 0 8px 32px rgba(196,146,42,0.12)`;
            };
            const onLeave = (e: React.SyntheticEvent) => {
              (e.currentTarget as HTMLElement).style.borderColor = CARD_BORDER;
              (e.currentTarget as HTMLElement).style.boxShadow = "none";
            };
            const onFocusRing = (e: React.SyntheticEvent) => {
              (e.currentTarget as HTMLElement).style.borderColor = GOLD;
              (e.currentTarget as HTMLElement).style.boxShadow = `0 0 0 2px ${GOLD}55`;
            };

            if (t.externalUrl) {
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => { window.open(t.externalUrl!, "_blank", "noopener,noreferrer"); }}
                  aria-label={`Launch ${t.name}`}
                  style={cardStyle}
                  onMouseEnter={onEnter}
                  onMouseLeave={onLeave}
                  onFocus={onFocusRing}
                  onBlur={onLeave}
                >
                  {body}
                </button>
              );
            }

            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setLoc(`/run/${t.id}`)}
                aria-label={`Launch ${t.name}`}
                style={cardStyle}
                onMouseEnter={onEnter}
                onMouseLeave={onLeave}
                onFocus={onFocusRing}
                onBlur={onLeave}
              >
                {body}
              </button>
            );
          })}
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
        <span style={{ fontSize: "10px", color: "#333", fontFamily: "monospace" }}>SDLC Platform · v1.0 · PHTN-SCHEMA v20</span>
      </div>
    </div>
  );
}
