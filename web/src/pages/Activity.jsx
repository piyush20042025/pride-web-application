import { useState } from "react";
import { Link } from "react-router-dom";
import { api, openFile } from "../api.js";
import { Card, usePoll } from "../ui.jsx";

const KIND_CLASS = {
  "Sign-in": "signin", "Sign-out": "signin", "Sign-in failed": "failed", Assignment: "assignment", Request: "assignment",
  Pickup: "pickup", OTP: "otp", Collection: "collection", "WhatsApp sent": "whatsapp", "Notification sent": "whatsapp",
  Alert: "alert", "Admin change": "admin", Account: "admin", Export: "admin",
};
// Local date and time in the form the <input type="datetime-local"> uses.
const stamp = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
const hoursAgo = (h) => stamp(new Date(Date.now() - h * 3600000));
const when = (iso) => new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" });

/** The activity log, for the super admin: who did what, when, from which app and IP address. */
export default function Activity() {
  const [f, setF] = useState({ from: hoursAgo(24), to: "", user: "", app: "", kind: "", q: "" });
  const [range, setRange] = useState(24);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const query = `date_from=${encodeURIComponent(f.from)}&date_to=${encodeURIComponent(f.to)}&user=${encodeURIComponent(f.user)}`
    + `&app=${encodeURIComponent(f.app)}&kind=${encodeURIComponent(f.kind)}&q=${encodeURIComponent(f.q)}`;
  const [d, reload] = usePoll(() => api(`/activity?${query}&page=${page}&size=50`), 15000, [query, page]);
  const set = (k) => (e) => { setF({ ...f, [k]: e.target.value }); setPage(1); if (k === "from" || k === "to") setRange(0); };
  const quick = (h) => { setRange(h); setF({ ...f, from: hoursAgo(h), to: "" }); setPage(1); };
  const last = d ? Math.max(1, Math.ceil(d.total / d.size)) : 1;
  const person = d?.users.find((u) => String(u.id) === f.user);

  async function exportCsv() {
    setError("");
    try { await openFile(`/activity.csv?${query}`, "pride-activity-log.csv", false); reload(); } catch (e) { setError(e.message); }
  }

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Activity log</h2>
          <p>Every sign-in, message, assignment and other action, with the date and time, the user, the IP address and what was done. Only the super admin can open this page. Entries can't be changed or deleted.</p>
        </div>
        <button className="btn" onClick={exportCsv}>Export CSV</button>
      </div>

      <Card>
        <div className="stack">
          <div className="filters">
            <label className="field"><span>From</span><input id="act-from" type="datetime-local" value={f.from} onChange={set("from")} /></label>
            <label className="field"><span>To</span><input id="act-to" type="datetime-local" value={f.to} onChange={set("to")} /></label>
            <label className="field"><span>User (optional)</span>
              <select id="act-user" value={f.user} onChange={set("user")}>
                <option value="">Everyone</option>
                {d?.users.map((u) => <option key={u.id} value={u.id}>{u.name} ({u.username}) · {u.role_name}</option>)}
              </select></label>
            <label className="field"><span>App</span>
              <select id="act-app" value={f.app} onChange={set("app")}>
                <option value="">All apps</option>
                {d?.apps.map((a) => <option key={a}>{a}</option>)}
              </select></label>
            <label className="field"><span>Search</span><input id="act-q" type="search" value={f.q} onChange={set("q")} placeholder="Request, name, IP address" /></label>
          </div>
          <div className="row between">
            <div className="chips">
              {[[24, "Last 24 hours"], [168, "Last 7 days"], [720, "Last 30 days"]].map(([h, l]) => (
                <button key={h} className={`chip${range === h ? " on" : ""}`} onClick={() => quick(h)}>{l}</button>
              ))}
              <button className="chip" onClick={() => { setRange(0); setF({ from: "", to: "", user: "", app: "", kind: "", q: "" }); setPage(1); }}>Clear filters</button>
            </div>
            <span className="small muted">{d ? `${d.total.toLocaleString("en-IN")} ${d.total === 1 ? "activity" : "activities"}${person ? ` by ${person.name}` : ""} in this period` : ""}</span>
          </div>
          <div className="chips">
            <button className={`chip${f.kind === "" ? " on" : ""}`} onClick={() => { setF({ ...f, kind: "" }); setPage(1); }}>All actions {d ? `(${d.all})` : ""}</button>
            {d?.by_kind.map((k) => (
              <button key={k.kind} className={`chip${f.kind === k.kind ? " on" : ""}`} onClick={() => { setF({ ...f, kind: k.kind }); setPage(1); }}>{k.kind} ({k.count})</button>
            ))}
          </div>
          {error && <div className="error">{error}</div>}
        </div>
      </Card>

      <Card tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Date and time</th><th>User</th><th>App</th><th>IP address</th><th>Action</th><th>Details</th></tr></thead>
          <tbody>
            {d?.rows.map((a) => (
              <tr key={a.id}>
                <td className="mono" style={{ whiteSpace: "nowrap" }}>{when(a.at)}</td>
                <td><b>{a.name}</b><div className="sub">{a.username ? `${a.username} · ` : ""}{a.role_name}</div></td>
                <td style={{ whiteSpace: "nowrap" }}>{a.app}</td>
                <td className="mono" title={a.agent}>{a.ip || "—"}</td>
                <td><span className={`kind ${KIND_CLASS[a.kind] || ""}`}>{a.kind}</span></td>
                <td>{a.detail}{a.request_id && <> · <Link to={`/requests/${a.request_id}`}>{a.code || "Open request"}</Link></>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
        {d && !d.rows.length && <div className="empty">No activity matches these filters.</div>}
        {d && (
          <div className="row between card-body">
            <span className="small muted">{d.total ? `${(d.page - 1) * d.size + 1}–${Math.min(d.page * d.size, d.total)} of ${d.total.toLocaleString("en-IN")}` : ""}</span>
            <span className="row" style={{ gap: 6 }}>
              <button className="btn sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Newer</button>
              <span className="small muted">Page {page} of {last}</span>
              <button className="btn sm" disabled={page >= last} onClick={() => setPage(page + 1)}>Older</button>
            </span>
          </div>
        )}
      </Card>
    </main>
  );
}
