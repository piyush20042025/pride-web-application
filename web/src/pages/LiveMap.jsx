import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import L from "leaflet";
import { api } from "../api.js";
import { addBasemap, dot, km, mins, roadRoute } from "../map.js";
import { Card, fmtWhen, Pill, STATUS, usePoll } from "../ui.jsx";

const STEPS = ["new", "with_partner", "assigned", "acknowledged", "on_the_way", "arrived"];
const seen = (s) => (s == null ? "no position yet" : s < 60 ? `seen ${s} s ago` : `seen ${Math.round(s / 60)} min ago`);
const waited = (m) => (m < 60 ? `${m} min` : m < 2880 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${Math.round(m / 1440)} days`);

/** Collectors on a trip now, and every open pickup with its current step. */
export default function LiveMap() {
  const [zone, setZone] = useState("");
  const [partner, setPartner] = useState("");
  const [step, setStep] = useState("");
  const [focus, setFocus] = useState(null);
  const [meta] = usePoll(() => api("/meta"), 0);
  const [d] = usePoll(() => api(`/live?${zone ? `zone=${zone}&` : ""}${partner ? `partner=${partner}` : ""}`), 5000, [zone, partner]);
  const board = (d?.board || []).filter((b) => !step || b.step === step);

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Live map</h2>
          <p>Collectors who have started a journey, with their position, the trail so far and the household. Updated every few seconds while their app is open.</p>
        </div>
        <div className="toolbar">
          <select id="live-zone" value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zone">
            <option value="">All zones</option>
            {meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}
          </select>
          <select id="live-partner" value={partner} onChange={(e) => setPartner(e.target.value)} aria-label="Agency">
            <option value="">All agencies</option>
            {meta?.partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
      </div>

      <div className="grid g-side">
        <Card title={`On the way now (${d?.trips.length ?? 0})`} extra={<span className="small muted">{d ? `As of ${new Date(d.at).toLocaleTimeString("en-IN")}` : ""}</span>} tight>
          <TripMap trips={d?.trips || []} waiting={(d?.board || []).filter((b) => ["assigned", "acknowledged"].includes(b.step))} focus={focus} />
        </Card>
        <Card title="Trips">
          <div className="trip-list">
            {d?.trips.map((t) => (
              <button key={t.id} className={`trip${focus === t.id ? " on" : ""}`} onClick={() => setFocus(focus === t.id ? null : t.id)}>
                <div className="row between"><b>{t.collector}</b><Pill status={t.step} /></div>
                <div className="sub">{t.collector_code} · {t.partner}</div>
                <div>{t.code} · {t.household}, {t.zone}</div>
                <div className="sub">{t.materials.join(", ")}</div>
                <div className="sub">
                  Started {fmtWhen(t.trip.started_at)} · {t.trip.mode === "foot" ? "on foot" : "two-wheeler"} · planned {km(t.trip.planned_m)}, {mins(t.trip.planned_s)}
                </div>
                <div className="sub">Travelled {km(t.trip.travelled_m)} · {seen(t.seen_seconds_ago)}</div>
                <Link to={`/requests/${t.id}`} onClick={(e) => e.stopPropagation()}>Open the request</Link>
              </button>
            ))}
            {d && !d.trips.length && <div className="empty">Nobody is on the way right now. A collector appears here when they tap "Start journey" in the app.</div>}
          </div>
        </Card>
      </div>

      <Card title="Who is doing what now" extra={<span className="small muted">Every open pickup, and how long it has been at its step</span>} tight>
        <div className="toolbar card-body">
          <div className="chips">
            <button className={`chip${step === "" ? " on" : ""}`} onClick={() => setStep("")}>All {d ? `(${d.board.length})` : ""}</button>
            {STEPS.map((s) => (
              <button key={s} className={`chip${step === s ? " on" : ""}`} onClick={() => setStep(s)}>{STATUS[s]} ({d?.counts[s] ?? 0})</button>
            ))}
          </div>
        </div>
        <div className="table-wrap"><table>
          <thead><tr><th>Request</th><th>Step</th><th>For how long</th><th>Household</th><th>Agency</th><th>Collector</th><th>Visit time</th></tr></thead>
          <tbody>
            {board.map((b) => (
              <tr key={b.id}>
                <td><Link to={`/requests/${b.id}`}><b>{b.code}</b></Link></td>
                <td><span className="row" style={{ gap: 4 }}><Pill status={b.step}>{b.step_label}</Pill>{b.late && <Pill status="late">Past 72 h</Pill>}</span></td>
                <td className="num" style={{ textAlign: "left" }}>{waited(b.minutes)}</td>
                <td>{b.household}<div className="sub">{b.zone}</div></td>
                <td>{b.partner || <span className="muted">Not sent yet</span>}</td>
                <td>{b.collector || <span className="muted">—</span>}</td>
                <td className="small">{b.scheduled_at ? fmtWhen(b.scheduled_at) : <span className="muted">—</span>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
        {d && !board.length && <div className="empty">No open pickups at this step.</div>}
      </Card>
    </main>
  );
}

function TripMap({ trips, waiting, focus }) {
  const el = useRef(null);
  const map = useRef(null);
  const layer = useRef(null);
  const routes = useRef({}); // planned road route per trip, fetched once
  const fitted = useRef("");
  const [, redraw] = useState(0);

  useEffect(() => {
    map.current = L.map(el.current, { scrollWheelZoom: true }).setView([12.965, 77.62], 12);
    addBasemap(map.current);
    layer.current = L.layerGroup().addTo(map.current);
    const ro = new ResizeObserver(() => map.current?.invalidateSize());
    ro.observe(el.current);
    return () => { ro.disconnect(); map.current.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    trips.forEach((t) => {
      const key = t.trip.id;
      if (routes.current[key] !== undefined || !t.trip.start || t.lat == null) return;
      routes.current[key] = null;
      roadRoute(t.trip.start, [t.lat, t.lng], t.trip.mode).then((r) => { routes.current[key] = r?.coords || null; redraw((n) => n + 1); });
    });
  }, [trips]);

  useEffect(() => {
    if (!layer.current) return;
    layer.current.clearLayers();
    const bounds = [];
    waiting.forEach((b) => {
      if (b.lat == null) return;
      L.circleMarker([b.lat, b.lng], { radius: 5, color: "#9a7310", weight: 1.5, fillColor: "#d9a218", fillOpacity: 0.7 })
        .bindTooltip(`<b>${b.code}</b> · ${b.step_label}<br>${b.household}, ${b.zone}<br>${b.collector || ""}`).addTo(layer.current);
    });
    trips.forEach((t) => {
      const dim = focus && focus !== t.id;
      const planned = routes.current[t.trip.id];
      if (planned) L.polyline(planned, { color: "#7c8aa0", weight: 4, opacity: dim ? 0.2 : 0.55, dashArray: "6 8" }).addTo(layer.current);
      if (t.trip.trail?.length > 1) L.polyline(t.trip.trail, { color: "#0f766e", weight: 5, opacity: dim ? 0.25 : 0.9 }).addTo(layer.current);
      if (t.lat != null) {
        L.marker([t.lat, t.lng], { icon: dot("#e07b39", "H"), opacity: dim ? 0.4 : 1 })
          .bindTooltip(`<b>${t.household}</b><br>${t.address}<br>${t.code}`).addTo(layer.current);
        if (!dim) bounds.push([t.lat, t.lng]);
      }
      const at = t.trip.last || t.trip.start;
      if (at) {
        L.marker(at, { icon: dot(t.step === "arrived" ? "#5b3fa8" : "#0f766e", t.collector.slice(0, 1)), opacity: dim ? 0.4 : 1, zIndexOffset: 500 })
          .bindTooltip(`<b>${t.collector}</b> · ${t.step_label}<br>${t.code} to ${t.household}<br>${seen(t.seen_seconds_ago)}`).addTo(layer.current);
        if (!dim) bounds.push(at);
      }
    });
    // Fit once per set of trips (or when one is picked), so the map doesn't jump while someone is looking around.
    const key = `${focus}|${trips.map((t) => t.id).join(",")}`;
    if (bounds.length && fitted.current !== key) {
      fitted.current = key;
      map.current.fitBounds(bounds, { padding: [50, 50], maxZoom: 16 });
    }
  });

  return <div ref={el} className="map tall" />;
}
