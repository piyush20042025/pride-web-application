import { useState } from "react";
import { NavLink, useParams } from "react-router-dom";
import { api } from "../api.js";
import { ago, can, Card, fmtWhen, Modal, Pill, ROLE, usePoll } from "../ui.jsx";
import ZoneBoundaryManager from "../components/ZoneBoundaryManager.jsx";

// Each tab belongs to a module; a user sees only the tabs their role allows.
const TABS = [
  ["zones", "Zones", "masters"], ["materials", "Waste types and rates", "masters"], ["help", "Mobile app help", "masters"],
  ["users", "Users", "users"], ["roles", "Roles and permissions", "roles"], ["system", "OTP and tracking", "settings"],
  ["messages", "Message log", "whatsapp"],
];

/** Masters, users, roles, system settings and the message log. */
export default function Settings({ user }) {
  const tabs = TABS.filter(([, , m]) => can(m));
  const { tab = tabs[0]?.[0] } = useParams();
  const isSuperAdmin = user?.role === "superadmin";
  const pages = { zones: Zones, materials: Materials, users: Users, help: Help, roles: Roles, system: System, messages: Messages };
  const Page = tabs.some(([k]) => k === tab) ? pages[tab] : null;
  return (
    <main className="page">
      <div className="page-head">
        <div><h2>Settings</h2><p>Masters (zones, waste types and rates, app help), users, roles and permissions, and the OTP and tracking settings.</p></div>
      </div>
      <div className="chips">
        {tabs.map(([k, l]) => <NavLink key={k} to={`/settings/${k}`} className={() => `chip${k === tab ? " on" : ""}`}>{l}</NavLink>)}
      </div>
      {Page ? <Page isSuperAdmin={isSuperAdmin} /> : <div className="empty">Your role can't open this page. Ask the super admin.</div>}
    </main>
  );
}

/** Save a form; shows the API's message on failure. */
function useSave(onDone) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(path, method, body) {
    setBusy(true); setError("");
    try { const r = await api(path, { method, body }); onDone?.(r); return r; }
    catch (e) { setError(e.message); return null; } finally { setBusy(false); }
  }
  return { save, error, busy, setError };
}

// ---------------------------------------------------------------- zones

function Zones({ isSuperAdmin }) {
  const [rows, reload, loadError] = usePoll(() => api("/zones"), 0);
  const [edit, setEdit] = useState(null);
  const [manage, setManage] = useState(null); // { zoneId, tab }
  return (
    <Card
      title="Zones"
      extra={isSuperAdmin ? (
        <button className="btn primary sm" onClick={() => setEdit({ name: "", code: "", lat: "12.9716", lng: "77.5946" })}>
          Add zone
        </button>
      ) : null}
      tight
    >
      {loadError && <div className="card-body"><div className="error">{loadError}</div></div>}
      <div className="table-wrap"><table>
        <thead>
          <tr>
            <th>Zone</th><th>Code</th><th>Status</th><th>Published</th><th>Latest draft</th>
            <th className="num">Households</th><th className="num">Requests</th><th>Partners</th><th />
          </tr>
        </thead>
        <tbody>{rows?.map((z) => (
          <tr key={z.id}>
            <td><b>Zone {z.no} · {z.name}</b><div className="small muted">ID #{z.id}</div></td>
            <td>{z.code}</td>
            <td><Pill status={z.is_active ? "ok" : "warn"}>{z.is_active ? "Active" : "Draft only"}</Pill></td>
            <td>{z.published_version_no ? `v${z.published_version_no}` : <span className="muted">None</span>}</td>
            <td>{z.latest_draft_status ? <Pill status={z.latest_draft_status === "approved" ? "tag" : "warn"}>{z.latest_draft_status}</Pill> : <span className="muted">—</span>}</td>
            <td className="num">{z.households}</td>
            <td className="num">{z.requests}</td>
            <td>{z.partners.length ? z.partners.join(", ") : <span className="muted">None yet</span>}</td>
            <td>
              {isSuperAdmin && (
                <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                  <button className="btn sm" onClick={() => setManage({ zoneId: z.id, tab: "overview" })}>View</button>
                  <button className="btn sm" onClick={() => setEdit(z)}>Edit</button>
                  <button className="btn sm" onClick={() => setManage({ zoneId: z.id, tab: "draw" })}>Manage Boundaries</button>
                  <button className="btn sm" onClick={() => setManage({ zoneId: z.id, tab: "history" })}>Version History</button>
                </div>
              )}
            </td>
          </tr>
        ))}</tbody>
      </table></div>
      {edit && <ZoneForm zone={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); }} />}
      {manage && (
        <ZoneBoundaryManager
          zoneId={manage.zoneId}
          initialTab={manage.tab}
          onClose={() => setManage(null)}
          onChanged={reload}
        />
      )}
    </Card>
  );
}

function ZoneForm({ zone, onClose, onSaved }) {
  const [f, setF] = useState({ name: zone.name, code: zone.code || "", lat: zone.lat ?? "", lng: zone.lng ?? "" });
  const { save, error, busy, setError } = useSave(onSaved);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  function submit(e) {
    e.preventDefault();
    const lat = parseFloat(f.lat), lng = parseFloat(f.lng);
    if (!f.name.trim()) return setError("Enter the zone name.");
    if (Number.isNaN(lat) || Number.isNaN(lng)) return setError("Enter the map point as two numbers, for example 12.9716 and 77.5946.");
    save(zone.id ? `/zones/${zone.id}` : "/zones", zone.id ? "PUT" : "POST", { name: f.name, code: f.code, lat, lng });
  }
  return (
    <Modal title={zone.id ? `Edit zone ${zone.no}` : "Add a zone"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field"><span>Name</span><input id="zone-name" value={f.name} onChange={set("name")} placeholder="e.g. Indiranagar" maxLength={80} /></label>
        <label className="field"><span>Short code</span><input id="zone-code" value={f.code} onChange={set("code")} placeholder="Made from the name if left empty" maxLength={16} /></label>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>Latitude</span><input id="zone-lat" inputMode="decimal" value={f.lat} onChange={set("lat")} placeholder="12.9716" /></label>
          <label className="field"><span>Longitude</span><input id="zone-lng" inputMode="decimal" value={f.lng} onChange={set("lng")} placeholder="77.5946" /></label>
        </div>
        <p className="small muted" style={{ margin: 0 }}>The map point places the zone on the dashboard map. It must be in Bengaluru.</p>
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>Save zone</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}

// ---------------------------------------------------------------- waste types and rates

function Materials() {
  const [rows, reload] = usePoll(() => api("/materials"), 0);
  const [edit, setEdit] = useState(null);
  return (
    <Card title="Waste types and rates" extra={<button className="btn primary sm" onClick={() => setEdit({ name: "", paid: false, rate_per_kg: 0 })}>Add waste type</button>} tight>
      <div className="table-wrap"><table>
        <thead><tr><th>Waste type</th><th>Paid to the household?</th><th className="num">Rate this month</th><th /></tr></thead>
        <tbody>{rows?.map((m) => (
          <tr key={m.id}><td><b>{m.name}</b><div className="sub">{m.code}</div></td>
            <td>{m.paid ? <Pill status="ok">Paid</Pill> : <Pill>Free pickup</Pill>}</td>
            <td className="num">{m.paid ? `₹${m.rate_per_kg} per kg` : "—"}</td>
            <td><button className="btn sm" onClick={() => setEdit(m)}>{m.paid ? "Change rate" : "Edit"}</button></td></tr>
        ))}</tbody>
      </table></div>
      <div className="card-body small muted">Rates are set each month. Every change is kept in the audit trail with the old and new rate.</div>
      {edit && <MaterialForm m={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); }} />}
    </Card>
  );
}

function MaterialForm({ m, onClose, onSaved }) {
  const [f, setF] = useState({ name: m.name, paid: m.paid, rate: m.paid ? String(m.rate_per_kg) : "" });
  const { save, error, busy, setError } = useSave(onSaved);
  function submit(e) {
    e.preventDefault();
    const rate = f.paid ? parseFloat(f.rate) : 0;
    if (f.paid && !(rate > 0)) return setError("Enter the rate per kg, above ₹0.");
    save(m.id ? `/materials/${m.id}` : "/materials", m.id ? "PUT" : "POST", { name: f.name, paid: f.paid, rate_per_kg: rate });
  }
  return (
    <Modal title={m.id ? `Edit ${m.name}` : "Add a waste type"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field"><span>Name</span><input id="mat-name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={80} /></label>
        <label className="row"><input id="mat-paid" type="checkbox" checked={f.paid} onChange={(e) => setF({ ...f, paid: e.target.checked })} /> The household is paid for this waste</label>
        {f.paid && <label className="field"><span>Rate per kg (₹)</span><input id="mat-rate" inputMode="decimal" value={f.rate} onChange={(e) => setF({ ...f, rate: e.target.value })} placeholder="e.g. 8" /></label>}
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>Save</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}

// ---------------------------------------------------------------- users

function Users() {
  const [rows, reload] = usePoll(() => api("/users"), 0);
  const [meta] = usePoll(() => api("/meta"), 0);
  const [me] = usePoll(() => api("/me"), 0);
  const [edit, setEdit] = useState(null);
  const [open, setOpen] = useState(null);
  const [role, setRole] = useState("");
  return (
    <Card title="Users" extra={<span className="row" style={{ gap: 8 }}>
      <select id="users-role" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role">
        <option value="">All roles ({rows?.length ?? 0})</option>
        {Object.entries(ROLE).map(([k, l]) => <option key={k} value={k}>{l} ({rows?.filter((u) => u.role === k).length ?? 0})</option>)}
      </select>
      <button className="btn primary sm" onClick={() => setEdit({ role: "power", active: true })}>Add user</button></span>} tight>
      <div className="table-wrap"><table>
        <thead><tr><th>Name</th><th>User name</th><th>Role</th><th>Signs in on</th><th>WhatsApp number</th><th>Last sign-in</th><th>Last seen</th><th>Status</th><th /></tr></thead>
        <tbody>{rows?.filter((u) => !role || u.role === role).map((u) => (
          <tr key={u.id}><td><b>{u.name}</b>{me?.id === u.id && <span className="small muted"> (you)</span>}</td><td>{u.username}</td>
            <td>{ROLE[u.role] || u.role}{u.partner && <div className="sub">{u.partner.name}</div>}</td>
            <td>{["superadmin", "power"].includes(u.role) ? "Web MIS" : "Mobile app"}</td>
            <td>{u.phone || <span className="muted">—</span>}</td>
            <td className="small">{u.last_sign_in ? fmtWhen(u.last_sign_in) : <span className="muted">Never</span>}</td>
            <td className="small">{u.last_seen_at ? ago(u.last_seen_at) : <span className="muted">—</span>}</td>
            <td>{u.active ? <Pill status="ok">Active</Pill> : <Pill status="cancelled">Switched off</Pill>}</td>
            <td><span className="row" style={{ gap: 6, flexWrap: "nowrap" }}><button className="btn sm" onClick={() => setEdit(u)}>Edit</button><button className="btn sm" onClick={() => setOpen(u.id)}>Sign-ins</button></span></td></tr>
        ))}</tbody>
      </table></div>
      {edit && <UserForm u={edit} meta={meta} isMe={me?.id === edit.id} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); }} />}
      {open && <UserSignIns id={open} onClose={() => { setOpen(null); reload(); }} />}
    </Card>
  );
}

function UserForm({ u, meta, isMe, onClose, onSaved }) {
  const [f, setF] = useState({ username: u.username || "", password: "", name: u.name || "", phone: u.phone || "", address: u.address || "",
                               language: u.language || "English", role: u.role, partner_id: u.partner?.id || "",
                               collector_id: u.collector?.id || "", active: u.active });
  const [collectors] = usePoll(() => api("/collectors"), 0);
  const [pw, setPw] = useState("");
  const [done, setDone] = useState("");
  const { save, error, busy, setError } = useSave();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault();
    if (f.role === "partner" && !f.partner_id) return setError("Choose the agency this person works for.");
    if (f.role === "collector" && !f.collector_id) return setError("Choose the collector this sign-in is for.");
    const body = { ...f, partner_id: f.role === "partner" ? Number(f.partner_id) : null,
                   collector_id: f.role === "collector" ? Number(f.collector_id) : null };
    if (u.id) { delete body.username; delete body.password; }
    if (u.id && u.active && !f.active && !window.confirm(`Switch off ${u.name}? They are signed out at once and can't sign in again until switched back on.`)) return;
    if (await save(u.id ? `/users/${u.id}` : "/users", u.id ? "PUT" : "POST", body)) onSaved();
  }
  async function reset() {
    if (pw.length < 6) return setError("Use at least 6 characters for the new password.");
    if (await save(`/users/${u.id}/password`, "POST", { password: pw })) { setPw(""); setDone(`Password changed. ${u.name} has been signed out everywhere.`); }
  }
  return (
    <Modal title={u.id ? `Edit ${u.name}` : "Add a user"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        {!u.id && <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>User name</span><input id="user-username" value={f.username} onChange={set("username")} autoComplete="off" placeholder="e.g. lakshmi" /></label>
          <label className="field"><span>Password</span><input id="user-password" type="password" value={f.password} onChange={set("password")} autoComplete="new-password" placeholder="At least 6 characters" /></label>
        </div>}
        <label className="field"><span>Full name</span><input id="user-name" value={f.name} onChange={set("name")} maxLength={80} /></label>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>Role</span>
            <select id="user-role" value={f.role} onChange={set("role")} disabled={isMe}>
              <option value="superadmin">Super admin (web MIS, everything)</option>
              <option value="power">Power user (web MIS, BBC Media Action team)</option>
              <option value="partner">Agency (mobile app)</option>
              <option value="collector">Waste collector (mobile app)</option>
            </select></label>
          {f.role === "partner" && <label className="field"><span>Agency</span>
            <select id="user-partner" value={f.partner_id} onChange={set("partner_id")}>
              <option value="">Choose…</option>{meta?.partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select></label>}
          {f.role === "collector" && <label className="field"><span>Collector</span>
            <select id="user-collector" value={f.collector_id} onChange={set("collector_id")}>
              <option value="">Choose…</option>
              {collectors?.filter((c) => !c.username || c.id === u.collector?.id).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.code}) · {c.partner.name}</option>)}
            </select></label>}
        </div>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>WhatsApp number (optional)</span><input id="user-phone" inputMode="tel" value={f.phone} onChange={set("phone")} placeholder="10 digits" /></label>
          <label className="field"><span>Language</span><select id="user-language" value={f.language} onChange={set("language")}>{meta?.languages.map((l) => <option key={l}>{l}</option>)}</select></label>
        </div>
        <label className="field"><span>Address (optional)</span><input id="user-address" value={f.address} onChange={set("address")} maxLength={255} /></label>
        {u.id && !isMe && <label className="row"><input id="user-active" type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} /> Can sign in</label>}
        {error && <div className="error">{error}</div>}
        {done && <div className="notice">{done}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>{u.id ? "Save changes" : "Add user"}</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
      {u.id && !isMe && (
        <div className="stack" style={{ borderTop: "1px solid var(--line)", paddingTop: 12 }}>
          <b>Set a new password</b>
          <div className="row"><input id="user-newpw" type="password" value={pw} onChange={(e) => setPw(e.target.value)} placeholder="New password" autoComplete="new-password" style={{ flex: 1 }} />
            <button type="button" className="btn" disabled={busy} onClick={reset}>Set password</button></div>
          <span className="small muted">They are signed out on every device and sign in again with the new password.</span>
        </div>
      )}
    </Modal>
  );
}

function UserSignIns({ id, onClose }) {
  const [u, reload] = usePoll(() => api(`/users/${id}`), 0, [id]);
  const { save, error, busy } = useSave(reload);
  if (!u) return null;
  return (
    <Modal title={`${u.name}: sign-ins`} onClose={onClose}>
      <b>Signed in now</b>
      {u.sessions.length ? (
        <div className="table-wrap"><table>
          <thead><tr><th>Where</th><th>Since</th><th>Until</th></tr></thead>
          <tbody>{u.sessions.map((s) => <tr key={s.jti}><td>{s.client === "mis" ? "Web MIS" : "Mobile app"}<div className="sub">{s.device || "—"}</div></td><td className="small">{fmtWhen(s.issued_at)}</td><td className="small">{fmtWhen(s.expires_at)}</td></tr>)}</tbody>
        </table></div>
      ) : <p className="muted" style={{ margin: 0 }}>Not signed in anywhere.</p>}
      {u.sessions.length > 0 && <button className="btn danger" disabled={busy} onClick={() => window.confirm(`Sign ${u.name} out on every device?`) && save(`/users/${u.id}/sign-out`, "POST")}>Sign out everywhere</button>}
      {error && <div className="error">{error}</div>}
      <b>Recent sign-ins</b>
      {u.sign_ins.length ? (
        <ul className="timeline">{u.sign_ins.map((e, i) => (
          <li key={i}><div>{e.device || "Unknown device"}{e.lat != null && <> · <a href={`https://www.openstreetmap.org/?mlat=${e.lat}&mlon=${e.lng}#map=16/${e.lat}/${e.lng}`} target="_blank" rel="noreferrer">location</a></>}</div><div className="when">{fmtWhen(e.at)}</div></li>
        ))}</ul>
      ) : <p className="muted" style={{ margin: 0 }}>None yet.</p>}
    </Modal>
  );
}

// ---------------------------------------------------------------- mobile app help

function Help() {
  const [rows, reload] = usePoll(() => api("/help"), 0);
  const [edit, setEdit] = useState(null);
  const { save, error } = useSave(reload);
  return (
    <Card title="Help in the mobile app" extra={<button className="btn primary sm" onClick={() => setEdit({ title: "", points: [] })}>Add article</button>}>
      {error && <div className="error">{error}</div>}
      <div className="stack">
        {rows?.map((h) => (
          <div key={h.id} className="msg">
            <div className="row between"><b>{h.title}</b>
              <span className="row" style={{ gap: 6 }}><button className="btn sm" onClick={() => setEdit(h)}>Edit</button>
                <button className="btn sm danger" onClick={() => window.confirm(`Remove "${h.title}" from the mobile app?`) && save(`/help/${h.id}`, "DELETE")}>Remove</button></span></div>
            <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{h.points.map((p, i) => <li key={i}>{p}</li>)}</ul>
          </div>
        ))}
        {rows && !rows.length && <div className="empty">No help articles yet.</div>}
      </div>
      {edit && <HelpForm h={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); }} />}
    </Card>
  );
}

function HelpForm({ h, onClose, onSaved }) {
  const [title, setTitle] = useState(h.title);
  const [points, setPoints] = useState(h.points.join("\n"));
  const { save, error, busy } = useSave(onSaved);
  function submit(e) {
    e.preventDefault();
    save(h.id ? `/help/${h.id}` : "/help", h.id ? "PUT" : "POST", { title, points: points.split("\n") });
  }
  return (
    <Modal title={h.id ? "Edit help article" : "Add a help article"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field"><span>Title</span><input id="help-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} /></label>
        <label className="field"><span>Points</span><textarea id="help-points" rows={6} value={points} onChange={(e) => setPoints(e.target.value)} placeholder="One point per line" />
          <span className="help">Each line shows as a bullet in the app.</span></label>
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>Save</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}

// ---------------------------------------------------------------- logs

function Pager({ page, size, total, onPage }) {
  const last = Math.max(1, Math.ceil(total / size));
  return (
    <div className="row between card-body">
      <span className="small muted">{total ? `${(page - 1) * size + 1}–${Math.min(page * size, total)} of ${total}` : "Nothing found"}</span>
      <span className="row" style={{ gap: 6 }}><button className="btn sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Newer</button>
        <button className="btn sm" disabled={page >= last} onClick={() => onPage(page + 1)}>Older</button></span>
    </div>
  );
}

const monthAgo = () => { const d = new Date(); d.setDate(d.getDate() - 29); return d.toISOString().slice(0, 10); };

// ---------------------------------------------------------------- roles and permissions

const LEVEL = { none: "No access", view: "View only", edit: "View and change" };

function Roles() {
  const [d, reload] = usePoll(() => api("/roles"), 0);
  const [draft, setDraft] = useState(null);
  const { save, error, busy } = useSave(() => { setDraft(null); reload(); });
  if (!d) return <div className="empty">Loading…</div>;
  const power = draft || d.permissions.power;
  const changed = draft && d.modules.some((m) => draft[m.key] !== d.permissions.power[m.key]);
  return (
    <div className="stack" style={{ gap: 16 }}>
      <Card title="The four kinds of user" tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Role</th><th>Signs in on</th><th className="num">Active users</th><th>What they do</th></tr></thead>
          <tbody>
            <tr><td><b>Super admin</b></td><td>Web MIS</td><td className="num">{d.roles[0].users}</td><td>Everything, including users, roles, masters, settings and the activity log.</td></tr>
            <tr><td><b>Power user</b></td><td>Web MIS</td><td className="num">{d.roles[1].users}</td><td>The BBC Media Action team. The operational work, as set in the table below.</td></tr>
            <tr><td><b>Agency</b></td><td>Mobile app</td><td className="num">{d.roles[2].users}</td><td>{d.mobile.partner.join(". ")}.</td></tr>
            <tr><td><b>Waste collector</b></td><td>Mobile app</td><td className="num">{d.roles[3].users}</td><td>{d.mobile.collector.join(". ")}.</td></tr>
          </tbody>
        </table></div>
      </Card>
      <Card title="What a power user may do" extra={<span className="small muted">Changes apply the next time they open a page</span>} tight>
        <div className="table-wrap"><table className="perm-table">
          <thead><tr><th>Module</th><th>Super admin</th><th>Power user</th></tr></thead>
          <tbody>{d.modules.map((m) => (
            <tr key={m.key}>
              <td><b>{m.name}</b></td>
              <td><Pill status="ok">View and change</Pill></td>
              <td>{m.super_only ? <span className="small muted">Super admin only</span> : (
                <span className="seg" role="group" aria-label={m.name}>
                  {d.levels.map((l) => (
                    <button key={l} type="button" id={`perm-${m.key}-${l}`} className={power[m.key] === l ? "on" : ""}
                      onClick={() => setDraft({ ...power, [m.key]: l })}>{LEVEL[l]}</button>
                  ))}
                </span>)}</td>
            </tr>
          ))}</tbody>
        </table></div>
        <div className="row card-body">
          <button className="btn primary" id="perm-save" disabled={!changed || busy}
            onClick={() => save("/roles/power", "PUT", Object.fromEntries(d.modules.filter((m) => !m.super_only).map((m) => [m.key, power[m.key]])))}>Save permissions</button>
          <button className="btn" disabled={busy} onClick={() => setDraft({ ...d.defaults.power })}>Back to the defaults</button>
          {changed && <span className="small muted">Not saved yet</span>}
          {error && <span className="error">{error}</span>}
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- OTP and tracking settings

function System() {
  const [rows, reload] = usePoll(() => api("/settings"), 0);
  const [f, setF] = useState({});
  const [done, setDone] = useState("");
  const { save, error, busy } = useSave(() => { setF({}); setDone("Saved."); reload(); });
  const [health] = usePoll(() => api("/routing/health").catch(() => null), 0);
  const edit = can("settings", "edit");
  return (
    <div className="grid g-side">
      <Card title="OTP, acknowledgement and tracking">
        <form className="stack" onSubmit={(e) => { e.preventDefault(); setDone(""); save("/settings", "PUT", Object.fromEntries(Object.entries(f).map(([k, v]) => [k, Number(v)]))); }}>
          {rows?.map((s) => (
            <label className="row between" key={s.name} style={{ flexWrap: "nowrap", gap: 12 }}>
              <span>{s.label}<div className="small muted">{s.min} to {s.max} · default {s.default}</div></span>
              <input id={`set-${s.name}`} type="number" min={s.min} max={s.max} style={{ width: 110 }} disabled={!edit}
                value={f[s.name] ?? s.value} onChange={(e) => { setDone(""); setF({ ...f, [s.name]: e.target.value }); }} />
            </label>
          ))}
          {error && <div className="error">{error}</div>}
          {done && <div className="notice">{done}</div>}
          {edit && <div><button className="btn primary" disabled={busy || !Object.keys(f).length}>Save settings</button></div>}
        </form>
      </Card>
      <Card title="Road routes and map">
        <dl className="facts">
          <dt>Routing server</dt><dd>{health?.ok ? <Pill status="ok">Running</Pill> : <Pill status="bad">Not reachable</Pill>}</dd>
          <dt>Engine</dt><dd>{health?.engine || "—"}</dd>
          <dt>Road data</dt><dd>{health?.data || "—"}</dd>
          <dt>City speed</dt><dd>{health?.city_speed_kmh ? `${health.city_speed_kmh} km/h (no live traffic)` : "—"}</dd>
          <dt>Ways of travel</dt><dd>{health?.modes?.join(", ") || "—"}</dd>
          <dt>Messages</dt><dd>WhatsApp and app notifications only. Nothing is sent by SMS.</dd>
        </dl>
      </Card>
    </div>
  );
}

function Messages() {
  const [channel, setChannel] = useState("");
  const [from, setFrom] = useState(monthAgo());
  const [page, setPage] = useState(1);
  const [d] = usePoll(() => api(`/notifications?channel=${channel}&from=${from}&page=${page}&size=50`), 0, [channel, from, page]);
  return (
    <Card title="Message log" extra={<span className="small muted">Every WhatsApp message and app notification the service sent. OTPs are hidden.</span>} tight>
      <div className="toolbar card-body">
        <div className="chips">{[["", "All"], ["whatsapp", "WhatsApp"], ["app", "App notification"]].map(([k, l]) =>
          <button key={k} className={`chip${channel === k ? " on" : ""}`} onClick={() => { setChannel(k); setPage(1); }}>{l}</button>)}</div>
        <label className="row" style={{ gap: 6 }}><span className="small muted">Since</span><input id="msg-from" type="date" value={from} onChange={(e) => { e.target.value && setFrom(e.target.value); setPage(1); }} /></label>
      </div>
      <div className="table-wrap"><table>
        <thead><tr><th>When</th><th>Channel</th><th>To</th><th>Message</th><th>Status</th></tr></thead>
        <tbody>{d?.rows.map((n) => (
          <tr key={n.id}><td className="small" style={{ whiteSpace: "nowrap" }}>{fmtWhen(n.at)}</td>
            <td>{{ whatsapp: "WhatsApp", app: "App notification" }[n.channel] || n.channel}</td>
            <td className="small">{n.to}<div className="sub">{n.recipient}</div></td>
            <td style={{ whiteSpace: "pre-line" }}>{n.title && <b>{n.title}<br /></b>}{n.body}</td>
            <td><Pill status={n.status === "delivered" ? "ok" : "warn"}>{n.status}</Pill></td></tr>
        ))}</tbody>
      </table></div>
      {d && <Pager page={page} size={d.size} total={d.total} onPage={setPage} />}
    </Card>
  );
}
