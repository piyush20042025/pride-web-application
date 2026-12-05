import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import L from "leaflet";
import { api } from "../api.js";
import { ago, Bars, Card, kg, Kpi, usePoll } from "../ui.jsx";

const PALETTE = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)"];
const BUCKET_COLORS = { "<24h": "var(--ok)", "24–48h": "var(--c5)", "48–72h": "var(--warn)", ">72h": "var(--bad)" };

export default function Dashboard() {
  const [days, setDays] = useState(30);
  const [zone, setZone] = useState("");
  const [s] = usePoll(() => api(`/stats?days=${days}${zone ? `&zone=${zone}` : ""}`), 15000, [days, zone]);
  const [events] = usePoll(() => api("/events?limit=12"), 10000);
  const [meta] = usePoll(() => api("/meta"), 0);

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Dashboard</h2>
          <p>Every number is calculated from the requests, pickups and ratings in the system.</p>
        </div>
        <div className="toolbar">
          <select id="zone" value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zone">
            <option value="">All zones</option>
            {meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}
          </select>
          <div className="chips">
            {[7, 30, 90, 365].map((d) => (
              <button key={d} className={`chip${days === d ? " on" : ""}`} onClick={() => setDays(d)}>
                {d === 365 ? "1 year" : `${d} days`}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="grid g5">
        <Kpi label="Requests" value={s?.requests} sub={`${s?.new ?? 0} waiting for an agency`} to="/requests" />
        <Kpi label="Pending" value={s?.pending} to="/live"
          sub={s?.stages ? `${s.stages.assigned} to acknowledge · ${s.stages.on_the_way + s.stages.arrived} on the way now` : "Not yet collected"} />
        <Kpi label="Collected" value={s?.kg?.toLocaleString("en-IN")} unit="kg" sub={`${s?.collected ?? 0} pickups`} />
        <Kpi label="Past 72 hours" value={s?.late} alert={s?.late > 0} sub={s?.on_time_pct != null ? `${s.on_time_pct}% of pickups on time` : ""} to="/alerts" />
        <Kpi label="Households on WhatsApp" value={s?.households} sub={`${s?.messages ?? 0} messages received`} to="/households" />
      </div>

      <div className="grid g-side">
        <Card title="Requests by zone" extra={<span className="small muted">Circle size shows requests</span>} tight>
          <ZoneMap rows={s?.by_zone || []} />
          <div className="table-wrap">
            <table>
              <thead><tr><th>Zone</th><th className="num">Requests</th><th className="num">Pending</th><th className="num">Collected</th></tr></thead>
              <tbody>
                {s?.by_zone.map((z) => (
                  <tr key={z.id}><td>Zone {z.no} · {z.name}</td><td className="num">{z.requests}</td><td className="num">{z.pending}</td><td className="num">{kg(z.kg)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <div className="stack" style={{ gap: 16 }}>
          <Card title="Requests per day" extra={<span className="small muted">Last {Math.min(days, 30)} days</span>}>
            <div className="spark" aria-label="Requests per day">
              {s?.trend.map((t, i) => {
                const max = Math.max(1, ...s.trend.map((x) => x.requests));
                return <div key={t.date} className={i === s.trend.length - 1 ? "today" : ""} style={{ height: `${(100 * t.requests) / max}%` }} title={`${t.date}: ${t.requests}`} />;
              })}
            </div>
          </Card>
          <Card title="Time to collect" extra={<span className="small muted">From request to pickup</span>}>
            {s && <Bars rows={Object.entries(s.buckets)} label={([k]) => k} value={([, v]) => v} fmt={(v) => `${v} pickups`} color={([k]) => BUCKET_COLORS[k]} />}
          </Card>
          <Card title="Collected by material">
            {s && (s.by_material.length
              ? <Bars rows={s.by_material} label={(r) => r.name} value={(r) => r.kg} fmt={kg} color={(r, i) => PALETTE[i % 6]} />
              : <div className="empty">Nothing collected in this period.</div>)}
          </Card>
        </div>
      </div>

      <Card title="Latest activity" tight>
        {events?.length ? (
          <div className="table-wrap"><table><tbody>
            {events.map((e, i) => (
              <tr key={i}>
                <td style={{ width: 120 }} className="small muted">{ago(e.at)}</td>
                <td>{e.code && <Link to={`/requests/${e.request_id}`}>{e.code}</Link>} {e.text}</td>
                <td className="small muted" style={{ width: 200 }}>{e.actor}</td>
              </tr>
            ))}
          </tbody></table></div>
        ) : <div className="empty">No activity yet.</div>}
      </Card>
    </main>
  );
}

// Map locked to Bengaluru, like the public dashboard.
function ZoneMap({ rows }) {
  const el = useRef(null);
  const map = useRef(null);
  const layer = useRef(null);
  useEffect(() => {
    const bounds = L.latLngBounds([12.83, 77.45], [13.14, 77.78]);
    map.current = L.map(el.current, { minZoom: 11, maxBounds: bounds, maxBoundsViscosity: 1, scrollWheelZoom: false }).setView([12.965, 77.62], 11);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap contributors" }).addTo(map.current);
    layer.current = L.layerGroup().addTo(map.current);
    return () => map.current.remove();
  }, []);
  useEffect(() => {
    if (!layer.current) return;
    layer.current.clearLayers();
    const max = Math.max(1, ...rows.map((r) => r.requests));
    rows.forEach((z) => {
      L.circleMarker([z.lat, z.lng], { radius: 8 + 22 * (z.requests / max), color: "#0b544e", weight: 1.5, fillColor: "#0f766e", fillOpacity: 0.35 })
        .bindTooltip(`<b>Zone ${z.no} · ${z.name}</b><br>${z.requests} requests · ${z.pending} pending<br>${z.kg} kg collected`)
        .addTo(layer.current);
    });
  }, [rows]);
  return <div ref={el} className="map" />;
}
