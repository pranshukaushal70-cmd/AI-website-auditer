import { lazy, Suspense, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api, type AuthSession } from "./api";
import { Landing } from "./pages/Landing";
import { Identity, Profile } from "./pages/Identity";

const Dashboard = lazy(() => import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const NewAudit = lazy(() => import("./pages/NewAudit").then((m) => ({ default: m.NewAudit })));
const AuditDetail = lazy(() => import("./pages/AuditDetail").then((m) => ({ default: m.AuditDetail })));
const History = lazy(() => import("./pages/History").then((m) => ({ default: m.History })));
const Compare = lazy(() => import("./pages/Compare").then((m) => ({ default: m.Compare })));
const Competitors = lazy(() => import("./pages/Competitors").then((m) => ({ default: m.Competitors })));
const Analytics = lazy(() => import("./pages/Analytics").then((m) => ({ default: m.Analytics })));
const Monitoring = lazy(() => import("./pages/Monitoring").then((m) => ({ default: m.Monitoring })));
const Notifications = lazy(() => import("./pages/Notifications").then((m) => ({ default: m.Notifications })));

const LINKS = [["/dashboard", "Overview"], ["/audits/new", "New audit"], ["/history", "History"]] as const;
const WORKSPACE_LINKS = [...LINKS, ["/competitors", "Competitors"], ["/analytics", "Analytics"],
  ["/monitoring", "Monitoring"], ["/notifications", "Notifications"]] as const;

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
  const [session, setSession] = useState<AuthSession | null | undefined>(undefined);
  useEffect(() => { let live = true; api.me().then((value) => { if (live) setSession(value); }).catch(() => { if (live) setSession(null); });
    const expired = () => setSession(null); window.addEventListener("brand-auth-expired", expired);
    return () => { live = false; window.removeEventListener("brand-auth-expired", expired); }; }, []);
  const workspace = !["/", "/login", "/register"].includes(location.pathname);
  const secured = (page: React.ReactNode) => session === undefined ? <div className="page-skeleton" role="status" aria-label="Checking session"><div /><div /></div> :
    session ? page : <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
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
          {session ? <div className="account-links"><Link to="/profile">{session.user.display_name}</Link><button type="button" onClick={() => void api.logout().then(() => setSession(null))}>Sign out</button></div> : <Link className="account-link" to="/login">Sign in</Link>}
          <ThemeToggle />
        </div>
      </header>
      <div className={workspace ? "workspace-shell" : "landing-shell"}>
        {workspace && <aside className="workspace-sidebar" aria-label="Workspace navigation">
          <div className="sidebar-label">WORKSPACE</div>
          <nav aria-label="Workspace">{WORKSPACE_LINKS.map(([to, label]) => <NavLink key={to} to={to} end={to === "/dashboard"}>{label}</NavLink>)}<NavLink to="/profile">Profile</NavLink></nav>
          <div className="sidebar-bottom"><span className="status-dot" /> Local intelligence workspace</div>
        </aside>}
      <main id="main" tabIndex={-1}>
        <div className="route-motion" key={location.pathname}>
        <Suspense fallback={<div className="page-skeleton" role="status" aria-label="Loading page"><div /><div /><div /></div>}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Identity mode="login" onAuthenticated={setSession} />} />
          <Route path="/register" element={<Identity mode="register" onAuthenticated={setSession} />} />
          <Route path="/profile" element={secured(session ? <Profile user={session.user} onUser={(user) => setSession({ ...session, user })} onSignedOut={() => setSession(null)} /> : null)} />
          <Route path="/dashboard" element={secured(<Dashboard />)} />
          <Route path="/audits/new" element={secured(<NewAudit />)} />
          <Route path="/audits/:id" element={secured(<AuditDetail />)} />
          <Route path="/history" element={secured(<History />)} />
          <Route path="/compare" element={secured(<Compare />)} />
          <Route path="/competitors" element={secured(<Competitors />)} />
          <Route path="/analytics" element={secured(<Analytics />)} />
          <Route path="/monitoring" element={secured(<Monitoring />)} />
          <Route path="/notifications" element={secured(<Notifications />)} />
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
            Local-only · authenticated workspaces. Audits and exports require a signed-in owner.
          </span>
        </div>
      </footer>
    </>
  );
}
