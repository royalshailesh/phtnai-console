import { Link, useLocation, useSearch } from "wouter";
import { type ReactNode } from "react";
import { ChevronLeft, ChevronRight, LogOut } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { useCallback } from "react";

const GOLD = "#E0B47C";

const PRODUCT_LABEL: Record<string, string> = {
  accessibility: "Accessibility",
  reqdsgn: "Req → Design",
  prregression: "PR Regression",
};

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

export function AppShell({ children }: { children: ReactNode }) {
  const [loc, navigate] = useLocation();
  const search = useSearch();
  const { logout } = useAuth();

  const handleLogout = useCallback(async () => {
    await logout();
    navigate("/");
  }, [logout, navigate]);
  const queryProduct = new URLSearchParams(search).get("product");
  const pathParts = loc.split("/").filter(Boolean);
  const pathProduct = loc.startsWith("/run/") ? pathParts[1] : null;
  const pathRunId = loc.startsWith("/run/") && pathParts.length > 2 ? pathParts[2] : null;
  const activeProduct = queryProduct || pathProduct;

  const crumbs: { label: string; href?: string }[] = [];
  if (loc.startsWith("/runs")) crumbs.push({ label: "Run History" });
  else if (loc.startsWith("/settings")) crumbs.push({ label: "Settings" });
  else if (activeProduct) {
    crumbs.push({ label: PRODUCT_LABEL[activeProduct] || activeProduct, href: `/run/${activeProduct}` });
    if (pathRunId) crumbs.push({ label: pathRunId });
  } else {
    crumbs.push({ label: "Workflow" });
  }

  return (
    <div
      className="min-h-screen bg-[#0A0A0A] text-[#FFFFFF]"
      style={{ fontFamily: "'DM Sans', ui-sans-serif, system-ui, sans-serif" }}
    >
      <header className="sticky top-0 z-30 flex h-11 items-center gap-0 border-b border-[#222222] bg-[#0A0A0A]/97 backdrop-blur px-4 sm:px-6">
        {/* Photon logo */}
        <Link href="/">
          <span className="flex items-center gap-[7px] cursor-pointer select-none mr-4" style={{ textDecoration: "none" }}>
            <PhotonMark size={17} />
            <span style={{ fontSize: "12px", fontWeight: 700, color: GOLD, letterSpacing: "0.08em" }}>PHTN.AI</span>
          </span>
        </Link>

        <div className="w-px h-4 bg-[#222222] mr-3" />

        {/* ← Hub */}
        <Link href="/">
          <span className="flex items-center gap-1 text-[14px] text-[#FFFFFF] hover:text-[#FFFFFF] cursor-pointer transition-colors select-none mr-3">
            <ChevronLeft className="h-3.5 w-3.5" />
            Hub
          </span>
        </Link>

        <div className="w-px h-4 bg-[#222222] mr-3" />

        {/* breadcrumb */}
        <nav className="flex items-center gap-1 text-[14px]">
          {crumbs.map((c, i) => {
            const last = i === crumbs.length - 1;
            return (
              <span key={i} className="flex items-center gap-1">
                {i > 0 && <ChevronRight className="h-3 w-3 text-[#FFFFFF]" />}
                {c.href && !last ? (
                  <Link href={c.href}>
                    <span className="cursor-pointer text-[#FFFFFF] hover:text-[#FFFFFF]">{c.label}</span>
                  </Link>
                ) : (
                  <span
                    className={last ? "font-medium text-[#FFFFFF]" : "text-[#FFFFFF]"}
                    title={c.label}
                  >
                    {c.label}
                  </span>
                )}
              </span>
            );
          })}
        </nav>

        {/* logout — pinned to right of header */}
        <div className="ml-auto" />
        <button
          type="button"
          onClick={handleLogout}
          className="flex items-center gap-1.5 text-[#555] hover:text-[#999] transition-colors"
          style={{
            background: "none", border: "none", cursor: "pointer",
            fontSize: "11px", letterSpacing: "0.03em",
            padding: "4px 8px", borderRadius: "6px",
          }}
          onMouseEnter={(e) => { (e.currentTarget as HTMLButtonElement).style.background = "#1a1a1a"; }}
          onMouseLeave={(e) => { (e.currentTarget as HTMLButtonElement).style.background = "none"; }}
        >
          <LogOut className="h-3 w-3" />
          Log out
        </button>
      </header>

      <main className="min-w-0 px-6 sm:px-8 lg:px-10 py-7 bg-[#0A0A0A]">{children}</main>
    </div>
  );
}
