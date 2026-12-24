import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api, auth, signOut } from "./api.js";
import { can, fmtWhen, Logos, Modal, RightLogos, ROLE, setPermissions, usePoll } from "./ui.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Requests from "./pages/Requests.jsx";
import RequestDetail from "./pages/RequestDetail.jsx";
import Alerts from "./pages/Alerts.jsx";
import Queries from "./pages/Queries.jsx";
import { CampaignDetail, Campaigns } from "./pages/Campaigns.jsx";
import { Documents } from "./pages/Documents.jsx";
import { PartnerDetail, Partners } from "./pages/Partners.jsx";
import { HouseholdDetail, Households } from "./pages/Households.jsx";
import Questionnaires from "./pages/Questionnaires.jsx";
import SetEditor from "./pages/SetEditor.jsx";
import { WhatsAppPage } from "./pages/Demo.jsx";
import LocationPicker from "./pages/LocationPicker.jsx";
import LiveMap from "./pages/LiveMap.jsx";
import Activity from "./pages/Activity.jsx";
// Reports carries the chart library, so it loads only when opened.
const Reports = lazy(() => import("./pages/Reports.jsx"));
import Settings from "./pages/Settings.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const out = () => setUser(null);
    window.addEventListener("pride:logout", out);
    if (auth.token) api("/me").then(setUser).catch(() => {}).finally(() => setChecked(true));
    else setChecked(true);
    return () => window.removeEventListener("pride:logout", out);
  }, []);

  if (!checked) return null;
  return (
    <Routes>
      {/* Phone simulators work without signing in, so they can be opened on a phone during a demo. */}
      <Route path="/whatsapp" element={<WhatsAppPage />} />
      <Route path="/location/:token" element={<LocationPicker />} />
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login onLogin={setUser} />} />
      <Route path="/*" element={user ? <Shell user={user} onLogout={() => { signOut(); setUser(null); }} /> : <Navigate to="/login" replace />} />
    </Routes>
  );
}

function Shell({ user, onLogout }) {
  const nav = useNavigate();
  const loc = useLocation();
  const [account, setAccount] = useState(false);
  const web = ["superadmin", "power"].includes(user.role);
  setPermissions(user);
  const [stats] = usePoll(() => (web && can("dashboard") ? api("/stats?days=30") : Promise.resolve(null)), 15000, [loc.pathname]);
  // Pick up permission changes made by the super admin without signing in again.
  const [fresh] = usePoll(() => (web ? api("/me") : Promise.resolve(null)), 60000);
  if (fresh?.permissions) setPermissions(fresh);

  if (!web) {
    return (
      <div className="login">
        <div className="card"><div className="card-body stack">
          <h3>This is the web MIS</h3>
          <p>Agencies and waste collectors use the PRIDE mobile app on Android. Sign in there with the same user name.</p>
          <button className="btn" onClick={onLogout}>Sign out</button>
        </div></div>
      </div>
    );
  }
  const onTheWay = (stats?.stages?.on_the_way || 0) + (stats?.stages?.arrived || 0);
  // Each page belongs to a module. A power user sees only what the super admin has allowed.
  const SETTINGS = ["masters", "users", "roles", "settings", "whatsapp"];
  const open = (m) => m === null || [].concat(m).some((x) => can(x));
  const page = (to, label, m, n, todo) => ({ to, label, m, n: n || 0, todo: todo ? n || 0 : 0 });
  // The menu: five entries on the left. A group's count adds up the work waiting inside it.
  const menu = [
    page("/", "Dashboard", "dashboard"),
    { label: "Operations", items: [
      page("/requests", "Requests", "requests", stats?.new, true),
      page("/live", "Live map", "map", onTheWay),
      page("/queries", "Queries", "households", stats?.queries_open, true),
    ] },
    { label: "Directory", items: [
      page("/households", "Households", "households"),
      page("/partners", "Agencies", null),
    ] },
    { label: "Engagement", items: [
      page("/questionnaires", "Questionnaires", "questions"),
      page("/campaigns", "Campaigns", "questions"),
      page("/documents", "Documents", "documents"),
    ] },
    page("/reports", "Reports", "reports"),
  ].map((e) => (e.items ? { ...e, items: e.items.filter((i) => open(i.m)) } : e))
    .filter((e) => (e.items ? e.items.length : open(e.m)))
    .map((e) => (e.items?.length === 1 ? e.items[0] : e)); // a group with one page left is just that page
  const admin = [page("/settings", "Settings", SETTINGS), page("/activity", "Activity log", "activity")].filter((i) => open(i.m));
  const home = (menu[0]?.items ? menu[0].items[0].to : menu[0]?.to) || "/partners";
  const guard = (m, el) => (open(m) ? el : <Navigate to={home} replace />);
  const at = (to) => (to === "/" ? loc.pathname === "/" : loc.pathname === to || loc.pathname.startsWith(`${to}/`));
  const item = (i, close) => (
    <NavLink key={i.to} to={i.to} end={i.to === "/"} role="menuitem" onClick={close}>
      {i.label}{i.n ? <span className="count">{i.n}</span> : null}
    </NavLink>
  );
  return (
    <>
      <header className="topbar">
        <div className="brand-row">
          <div className="logos"><Logos /></div>
          <div className="title-block">
            <h1>PRIDE</h1>
            <p>Central MIS · Waste collection service, Bengaluru</p>
          </div>
          <div className="logos right"><RightLogos /></div>
        </div>
        <div className="navwrap">
          <nav className="navbar" aria-label="Main menu">
            <ul>
              {menu.map((e) => (
                <li key={e.label}>
                  {e.items ? (
                    <Dropdown id={`menu-${e.label.toLowerCase()}`} active={e.items.some((i) => at(i.to))}
                      label={<>{e.label}{e.items.reduce((t, i) => t + i.todo, 0) ? <span className="count">{e.items.reduce((t, i) => t + i.todo, 0)}</span> : null}</>}>
                      {(close) => e.items.map((i) => item(i, close))}
                    </Dropdown>
                  ) : (
                    <NavLink to={e.to} end={e.to === "/"}>{e.label}{e.n ? <span className="count">{e.n}</span> : null}</NavLink>
                  )}
                </li>
              ))}
            </ul>
            <div className="user">
              {open("alerts") && (
                <NavLink to="/alerts" id="menu-alerts" className="bell" title="Alerts" aria-label={`Alerts${stats?.alerts ? `, ${stats.alerts} open` : ""}`}>
                  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
                  </svg>
                  <span className="bell-label">Alerts</span>
                  {stats?.alerts ? <span className="count">{stats.alerts}</span> : null}
                </NavLink>
              )}
              <Dropdown id="account-menu" right active={admin.some((i) => at(i.to))} title={`${user.name} · ${ROLE[user.role]}`}
                label={<><span className="who">{user.name}</span><span className="role">· {ROLE[user.role]}</span></>}>
                {(close) => (
                  <>
                    <div className="menu-head"><b>{user.name}</b><span>{user.username} · {ROLE[user.role]}</span></div>
                    <button id="my-account" role="menuitem" onClick={() => { close(); setAccount(true); }}>My account</button>
                    {admin.map((i) => item(i, close))}
                    <hr />
                    <button id="sign-out" role="menuitem" onClick={() => { onLogout(); nav("/login"); }}>Sign out</button>
                  </>
                )}
              </Dropdown>
            </div>
          </nav>
        </div>
      </header>
      <Routes>
        <Route path="/" element={guard("dashboard", <Dashboard />)} />
        <Route path="/live" element={guard("map", <LiveMap />)} />
        <Route path="/requests" element={guard("requests", <Requests />)} />
        <Route path="/requests/:id" element={guard("requests", <RequestDetail />)} />
        <Route path="/alerts" element={guard("alerts", <Alerts />)} />
        <Route path="/queries" element={guard("households", <Queries />)} />
        <Route path="/partners" element={<Partners />} />
        <Route path="/partners/:id" element={<PartnerDetail />} />
        <Route path="/households" element={guard("households", <Households />)} />
        <Route path="/households/:id" element={guard("households", <HouseholdDetail />)} />
        <Route path="/questionnaires" element={guard("questions", <Questionnaires />)} />
        <Route path="/questionnaires/sets/:id" element={guard("questions", <SetEditor />)} />
        <Route path="/campaigns" element={guard("questions", <Campaigns />)} />
        <Route path="/campaigns/:id" element={guard("questions", <CampaignDetail />)} />
        <Route path="/documents" element={guard("documents", <Documents />)} />
        <Route path="/reports" element={guard("reports", <Suspense fallback={<main className="page"><div className="empty">Loading…</div></main>}><Reports /></Suspense>)} />
        <Route path="/activity" element={guard("activity", <Activity />)} />
        <Route path="/settings" element={guard(SETTINGS, <Settings user={user} />)} />
        <Route path="/settings/:tab" element={guard(SETTINGS, <Settings user={user} />)} />
        <Route path="*" element={<Navigate to={home} replace />} />
      </Routes>
      {account && <Account user={user} onClose={() => setAccount(false)} />}
    </>
  );
}

/** A menu that opens on click (or Enter), and closes on a choice, a click elsewhere, Escape or a change of page. */
function Dropdown({ id, label, title, active, right, children }) {
  const [shown, setShown] = useState(false);
  const box = useRef(null);
  const loc = useLocation();
  useEffect(() => setShown(false), [loc.pathname]);
  // Only one menu is open at a time, however it was opened.
  useEffect(() => {
    const other = (e) => { if (e.detail !== id) setShown(false); };
    window.addEventListener("pride:menu", other);
    return () => window.removeEventListener("pride:menu", other);
  }, [id]);
  const toggle = () => { if (!shown) window.dispatchEvent(new CustomEvent("pride:menu", { detail: id })); setShown(!shown); };
  useEffect(() => {
    if (!shown) return undefined;
    const away = (e) => { if (!box.current?.contains(e.target)) setShown(false); };
    const esc = (e) => { if (e.key === "Escape") { setShown(false); box.current?.querySelector("button")?.focus(); } };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [shown]);
  return (
    <div className={`dropdown${right ? " right" : ""}`} ref={box}>
      <button id={id} className={`trigger${active ? " active" : ""}${shown ? " open" : ""}`} title={title} aria-haspopup="menu" aria-expanded={shown} onClick={toggle}>
        {label}
        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
      </button>
      {shown && <div className="menu" role="menu">{children(() => setShown(false))}</div>}
    </div>
  );
}

/** My account: change my password, and see where I'm signed in. */
function Account({ user, onClose }) {
  const [sessions, reload] = usePoll(() => api("/auth/sessions"), 0);
  const [f, setF] = useState({ current: "", next: "", again: "" });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function change(e) {
    e.preventDefault();
    setError(""); setMsg("");
    if (f.next !== f.again) return setError("The two new passwords don't match.");
    setBusy(true);
    try {
      await api("/me/password", { method: "POST", body: { current: f.current, new: f.next } });
      setF({ current: "", next: "", again: "" });
      setMsg("Password changed. You're still signed in here; other devices have been signed out.");
      reload();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <Modal title="My account" onClose={onClose}>
      <dl className="facts"><dt>Name</dt><dd>{user.name}</dd><dt>User name</dt><dd>{user.username}</dd><dt>Role</dt><dd>{ROLE[user.role]}</dd></dl>
      <form className="stack" onSubmit={change}>
        <b>Change password</b>
        <input id="pw-current" type="password" placeholder="Current password" autoComplete="current-password" value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} />
        <input id="pw-new" type="password" placeholder="New password (at least 6 characters)" autoComplete="new-password" value={f.next} onChange={(e) => setF({ ...f, next: e.target.value })} />
        <input id="pw-again" type="password" placeholder="New password again" autoComplete="new-password" value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} />
        {error && <div className="error">{error}</div>}
        {msg && <div className="notice">{msg}</div>}
        <div><button className="btn primary" disabled={busy || !f.current || !f.next}>Change password</button></div>
      </form>
      <b>Where I'm signed in</b>
      {sessions?.map((s) => (
        <div key={s.jti} className="row between small">
          <span>{s.client === "mis" ? "Web MIS" : "Mobile app"} · {s.device || "Unknown device"}{s.current && <b> (this one)</b>}</span>
          <span className="muted">since {fmtWhen(s.issued_at)}</span>
        </div>
      ))}
    </Modal>
  );
}
