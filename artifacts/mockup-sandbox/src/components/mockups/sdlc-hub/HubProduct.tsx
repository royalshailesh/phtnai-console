export function HubProduct() {
  const GOLD = "#E0B47C";
  const BG = "#0A0A0A";
  const CARD_BG = "#141414";

  return (
    <div
      className="min-h-screen"
      style={{
        background: BG,
        fontFamily: "'Inter', 'DM Sans', ui-sans-serif, system-ui, sans-serif",
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* TOP NAV — same shell, with back + breadcrumb */}
      <header
        style={{
          background: "#0D0D0D",
          borderBottom: "1px solid #1e1e1e",
          height: "52px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 32px",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0" }}>
          {/* Back button */}
          <button
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              background: "none",
              border: "none",
              cursor: "pointer",
              color: "#666",
              fontSize: "12px",
              padding: "4px 12px 4px 0",
              marginRight: "14px",
              borderRight: "1px solid #222",
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>
            </svg>
            Hub
          </button>

          {/* Photon hexagonal "P" mark */}
          <svg width="22" height="22" viewBox="0 0 100 100" fill="none" strokeLinejoin="round" strokeLinecap="round" style={{ marginRight: "8px" }}>
            <path d="M50 7 L87 28.5 L87 71.5 L50 93 L13 71.5 L13 28.5 Z" stroke={GOLD} strokeWidth="7" fill="none"/>
            <path d="M54 28 L76 41 L76 59 L54 72 L38 59 L38 41 Z" stroke={GOLD} strokeWidth="7" fill="none"/>
          </svg>
          <span style={{ color: "#888", fontSize: "13px", fontWeight: 500, letterSpacing: "0.08em", textTransform: "uppercase" }}>PHOTON</span>
          <span style={{ color: "#333", margin: "0 8px" }}>/</span>
          <span style={{ fontSize: "12px", color: "#666" }}>SDLC Platform</span>
          <span style={{ color: "#333", margin: "0 6px" }}>›</span>
          <span style={{ fontSize: "12px", fontWeight: 600, color: GOLD, display: "flex", alignItems: "center", gap: "6px" }}>
            <span style={{ width: "7px", height: "7px", borderRadius: "50%", background: "#4ade80", display: "inline-block" }} />
            Accessibility
          </span>
        </div>

        <div
          style={{
            width: "28px", height: "28px", borderRadius: "50%",
            background: GOLD, display: "flex", alignItems: "center",
            justifyContent: "center", fontSize: "10px", fontWeight: 700, color: "#000",
          }}
        >
          AD
        </div>
      </header>

      {/* PRODUCT HEADER */}
      <div
        style={{
          background: "#0D0D0D",
          borderBottom: `1px solid ${GOLD}22`,
          padding: "16px 40px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexShrink: 0,
        }}
      >
        <div>
          <div style={{ fontSize: "10px", textTransform: "uppercase", letterSpacing: "0.18em", color: GOLD, fontWeight: 600, marginBottom: "2px" }}>
            Accessibility · Internal
          </div>
          <h2 style={{ fontSize: "17px", fontWeight: 700, color: "#fff", margin: 0 }}>
            WCAG Accessibility Audit
          </h2>
        </div>
        <button
          style={{
            background: GOLD, border: "none", borderRadius: "7px",
            color: "#000", fontSize: "12px", fontWeight: 700,
            padding: "8px 18px", cursor: "pointer",
            display: "flex", alignItems: "center", gap: "6px",
          }}
        >
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <polygon points="5 3 19 12 5 21 5 3"/>
          </svg>
          New Run
        </button>
      </div>

      {/* EMBEDDED PRODUCT PANEL — full-width iframe placeholder */}
      <div style={{ flex: 1, padding: "28px 40px", display: "flex", flexDirection: "column", gap: "16px" }}>

        {/* Annotation callout */}
        <div
          style={{
            background: `${GOLD}0D`,
            border: `1px dashed ${GOLD}55`,
            borderRadius: "8px",
            padding: "12px 16px",
            display: "flex",
            alignItems: "flex-start",
            gap: "10px",
          }}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke={GOLD} strokeWidth="2" style={{ flexShrink: 0, marginTop: "1px" }}>
            <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
          </svg>
          <div>
            <span style={{ fontSize: "11px", fontWeight: 700, color: GOLD, textTransform: "uppercase", letterSpacing: "0.08em" }}>
              Open In-Place
            </span>
            <span style={{ fontSize: "11px", color: "#666", marginLeft: "8px", lineHeight: 1.5 }}>
              Clicking a tile on the hub mounts the product below inside the same shell — no full-page navigation. Header shows a back arrow and breadcrumb; clicking "← Hub" returns to the tiles view.
            </span>
          </div>
        </div>

        {/* Embedded product iframe placeholder */}
        <div
          style={{
            flex: 1,
            background: CARD_BG,
            border: "1px solid #222",
            borderRadius: "10px",
            overflow: "hidden",
            display: "flex",
            flexDirection: "column",
            minHeight: "500px",
          }}
        >
          {/* Fake browser chrome bar */}
          <div
            style={{
              background: "#111",
              borderBottom: "1px solid #1e1e1e",
              padding: "8px 14px",
              display: "flex",
              alignItems: "center",
              gap: "10px",
            }}
          >
            <div style={{ display: "flex", gap: "6px" }}>
              {["#ff5f57", "#febc2e", "#28c840"].map((c) => (
                <div key={c} style={{ width: "10px", height: "10px", borderRadius: "50%", background: c }} />
              ))}
            </div>
            <div
              style={{
                flex: 1,
                background: "#1a1a1a",
                borderRadius: "4px",
                padding: "4px 10px",
                fontSize: "11px",
                color: "#444",
                fontFamily: "monospace",
              }}
            >
              /products/accessibility
            </div>
          </div>

          {/* Simulated product UI inside the embedded panel */}
          <div
            style={{
              flex: 1,
              padding: "32px 40px",
              display: "flex",
              flexDirection: "column",
              gap: "20px",
            }}
          >
            {/* Input form row */}
            <div style={{ display: "flex", gap: "12px", alignItems: "flex-end" }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: "11px", color: "#555", marginBottom: "6px", fontWeight: 500 }}>Seed URL</div>
                <div style={{ background: "#0D0D0D", border: "1px solid #222", borderRadius: "6px", padding: "10px 14px", fontSize: "13px", color: "#888", fontFamily: "monospace" }}>
                  https://www.iana.org
                </div>
              </div>
              <div style={{ width: "100px" }}>
                <div style={{ fontSize: "11px", color: "#555", marginBottom: "6px", fontWeight: 500 }}>Max Pages</div>
                <div style={{ background: "#0D0D0D", border: "1px solid #222", borderRadius: "6px", padding: "10px 14px", fontSize: "13px", color: "#888" }}>5</div>
              </div>
              <button style={{ background: GOLD, border: "none", borderRadius: "6px", color: "#000", fontWeight: 700, fontSize: "13px", padding: "10px 20px", cursor: "pointer", whiteSpace: "nowrap" }}>
                Run Audit →
              </button>
            </div>

            {/* Results dashboard */}
            <div
              style={{
                background: "#0D0D0D",
                border: "1px solid #1a1a1a",
                borderRadius: "8px",
                padding: "20px 24px",
              }}
            >
              <div style={{ fontSize: "10px", textTransform: "uppercase", letterSpacing: "0.12em", color: "#444", fontWeight: 600, marginBottom: "16px" }}>
                Last Run · iana.org · 5 pages
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "16px", marginBottom: "20px" }}>
                {[
                  { label: "Avg Score", value: "86", unit: "/100" },
                  { label: "Findings", value: "13", unit: " total" },
                  { label: "WCAG A", value: "80", unit: "%" },
                  { label: "WCAG AA", value: "100", unit: "%" },
                ].map((m) => (
                  <div key={m.label} style={{ textAlign: "center" }}>
                    <div style={{ fontSize: "24px", fontWeight: 700, color: GOLD }}>{m.value}<span style={{ fontSize: "13px", fontWeight: 400, color: "#555" }}>{m.unit}</span></div>
                    <div style={{ fontSize: "11px", color: "#444", marginTop: "4px" }}>{m.label}</div>
                  </div>
                ))}
              </div>
              {/* Simple bar for pages */}
              {[
                { url: "iana.org", score: 91 },
                { url: "iana.org/domains", score: 88 },
                { url: "iana.org/numbers", score: 84 },
                { url: "iana.org/protocols", score: 82 },
                { url: "iana.org/about", score: 85 },
              ].map((p) => (
                <div key={p.url} style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "8px" }}>
                  <div style={{ fontSize: "11px", color: "#555", fontFamily: "monospace", width: "180px", flexShrink: 0 }}>{p.url}</div>
                  <div style={{ flex: 1, background: "#1a1a1a", borderRadius: "3px", height: "6px" }}>
                    <div style={{ height: "100%", width: `${p.score}%`, background: GOLD, borderRadius: "3px" }} />
                  </div>
                  <div style={{ fontSize: "11px", color: "#666", width: "36px", textAlign: "right" }}>{p.score}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
