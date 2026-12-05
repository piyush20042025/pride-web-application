import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { ago, Card, kg, StatusPills, usePoll } from "../ui.jsx";

const FILTERS = [
  ["open", "Open"], ["new", "Needs an agency"], ["with_partner", "With agency"], ["assigned", "With a collector"],
  ["done", "Collected"], ["cancelled", "Cancelled"], ["", "All"],
];

export function TimeLeft({ r }) {
  if (["collected", "rated"].includes(r.status)) return <span className="small muted">Took {Math.round(r.hours_open)} h</span>;
  if (r.status === "cancelled") return null;
  const left = Math.round(72 - r.hours_open);
  return left >= 0
    ? <span className={`small ${left < 12 ? "" : "muted"}`} style={left < 12 ? { color: "var(--warn)", fontWeight: 600 } : {}}>{left} h left</span>
    : <span className="small" style={{ color: "var(--bad)", fontWeight: 600 }}>{-left} h over</span>;
}

export default function Requests() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "open";
  const [q, setQ] = useState("");
  const [zone, setZone] = useState("");
  const nav = useNavigate();
  const [meta] = usePoll(() => api("/meta"), 0);
  const [rows] = usePoll(() => api(`/requests?status=${status}${zone ? `&zone=${zone}` : ""}`), 8000, [status, zone]);
  const shown = (rows || []).filter((r) => !q || `${r.code} ${r.household.name} ${r.address} ${r.zone.name}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Requests</h2>
          <p>Open requests are listed oldest first, so the ones nearest the 72-hour limit are on top.</p>
        </div>
      </div>
      <div className="toolbar">
        <div className="chips">
          {FILTERS.map(([k, label]) => (
            <button key={k} className={`chip${status === k ? " on" : ""}`} onClick={() => setParams(k === "open" ? {} : { status: k })}>{label}</button>
          ))}
        </div>
        <select id="req-zone" value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zone">
          <option value="">All zones</option>
          {meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}
        </select>
        <input id="req-search" type="search" placeholder="Code, name, address" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <Card tight>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Request</th><th>Household</th><th>Pickup address</th><th>Waste</th><th>Step</th><th>Agency and collector</th><th>72-hour limit</th></tr></thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.id} className="click" onClick={() => nav(`/requests/${r.id}`)}>
                  <td style={{ whiteSpace: "nowrap" }}><b>{r.code}</b><div className="sub">{ago(r.created_at)}</div></td>
                  <td>{r.household.name}<div className="sub">{r.household.phone}</div></td>
                  <td>{r.address}<div className="sub">Zone {r.zone.no} · {r.zone.name}</div></td>
                  <td>{r.materials.join(", ")}<div className="sub">About {kg(r.est_kg)}{r.total_kg != null && ` · weighed ${kg(r.total_kg)}`}</div></td>
                  <td><StatusPills r={r} /></td>
                  <td>{r.partner?.name || <span className="muted">Not sent yet</span>}<div className="sub">{r.collector?.name}</div></td>
                  <td><TimeLeft r={r} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows && !shown.length && <div className="empty">No requests here.</div>}
        </div>
      </Card>
    </main>
  );
}
