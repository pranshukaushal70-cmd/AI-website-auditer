import { lazy, Suspense, useEffect, useState } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Landing } from "./pages/Landing";

const Dashboard = lazy(() => import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const NewAudit = lazy(() => import("./pages/NewAudit").then((m) => ({ default: m.NewAudit })));
const AuditDetail = lazy(() => import("./pages/AuditDetail").then((m) => ({ default: m.AuditDetail })));
const History = lazy(() => import("./pages/History").then((m) => ({ default: m.History })));
const Compare = lazy(() => import("./pages/Compare").then((m) => ({ default: m.Compare })));

const LINKS = [["/dashboard", "Overview"], ["/audits/new", "New audit"], ["/history", "History"]] as const;

function ThemeToggle() {
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    try { return localStorage.getItem("brand-theme") === "light" ? "light" : "dark"; } catch { return "dark"; }
  });
  useEffect(() => { document.documentElement.dataset.theme = theme; try { localStorage.setItem("brand-theme", theme); } catch { /* storage can be disabled */ } }, [theme]);
  return <button type="button" className="theme-toggle" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
    title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
    <span aria-hidden="true">{theme === "dark" ? "☼" : "◐"}</span>
  </button>;
}

export function App() {
  const location = useLocation();
  const workspace = location.pathname !== "/";
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className={`topbar ${workspace ? "topbar-workspace" : ""}`}>
        <div className="topbar-inner">
          <Link className="wordmark" to="/" aria-label="AI-Readiness Intelligence home">
            <span className="wordmark-glyph" aria-hidden="true">✦</span>
            <span className="wordmark-text">ASTRA<span className="wordmark-sub"> / INTELLIGENCE</span></span>
          </Link>
          <nav className="nav" aria-label="Primary">
            {LINKS.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
          </nav>
          <ThemeToggle />
        </div>
      </header>
      <div className={workspace ? "workspace-shell" : "landing-shell"}>
        {workspace && <aside className="workspace-sidebar" aria-label="Workspace navigation">
          <div className="sidebar-label">WORKSPACE</div>
          <nav aria-label="Workspace">{LINKS.map(([to, label]) => <NavLink key={to} to={to} end={to === "/dashboard"}>{label}</NavLink>)}</nav>
          <div className="sidebar-bottom"><span className="status-dot" /> Local intelligence workspace</div>
        </aside>}
      <main id="main" tabIndex={-1}>
        <div className="route-motion" key={location.pathname}>
        <Suspense fallback={<div className="page-skeleton" role="status" aria-label="Loading page"><div /><div /><div /></div>}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/audits/new" element={<NewAudit />} />
          <Route path="/audits/:id" element={<AuditDetail />} />
          <Route path="/history" element={<History />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="*" element={<div className="empty panel"><h1>Page not found</h1><Link to="/">Go home</Link></div>} />
        </Routes>
        </Suspense>
        </div>
      </main>
      </div>
      <footer className="footer">
        <div className="footer-inner">
          <span>ASTRA / AI-Readiness Intelligence · read-only, bounded, robots-aware audits</span>
          <span>Readiness index is an internal diagnostic — not an Adobe score.</span>
          <span className="footer-warning" role="note">
            Local-only · no authentication: any user or program on this computer can start audits and read every stored audit.
          </span>
        </div>
      </footer>
    </>
  );
}
