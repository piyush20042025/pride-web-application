import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import L from "leaflet";
import { api, uploadsUrl } from "../api.js";
import { addBasemap, dot, km, mins, roadRoute } from "../map.js";
import { can, Card, fmtWhen, kg, Modal, Pill, StatusPills, usePoll, AuthImage } from "../ui.jsx";
import { TimeLeft } from "./Requests.jsx";

const CHANNEL = { whatsapp: "WhatsApp", app: "App notification" };
const TO = { household: "the household", collector: "the collector", partner: "the agency" };

function validCoord(lat, lng) {
  return Number.isFinite(lat) && Number.isFinite(lng) && lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180 && !(lat === 0 && lng === 0);
}

function resolvePickupCoords(r) {
  if (validCoord(r?.lat, r?.lng)) return { lat: r.lat, lng: r.lng, source: "request" };
  if (validCoord(r?.household?.lat, r?.household?.lng)) return { lat: r.household.lat, lng: r.household.lng, source: "household" };
  return null;
}

export default function RequestDetail() {
  const { id } = useParams();
  const [r, reload] = usePoll(() => api(`/requests/${id}`), 6000, [id]);
  const [choice, setChoice] = useState("");
  const [error, setError] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const [previewPhoto, setPreviewPhoto] = useState(null);

  if (!r) return <main className="page"><div className="empty">Loading…</div></main>;
  const edit = can("requests", "edit");
  const canRoute = edit && ["new", "with_partner"].includes(r.status);
  const selected = choice || (r.status === "new" ? r.partner_options[0]?.id : "") || "";

  async function route() {
    setError("");
    try {
      await api(`/requests/${r.id}/route`, { method: "POST", body: { partner_id: Number(selected) } });
      setChoice("");
      reload();
    } catch (e) { setError(e.message); }
  }
  async function cancel() {
    await api(`/requests/${r.id}/cancel`, { method: "POST", body: { reason: reason || "Cancelled by the central team" } });
    setCancelling(false);
    reload();
  }

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <p className="small"><Link to="/requests">Requests</Link> /</p>
          <h2 className="row">{r.code} <StatusPills r={r} /> {r.first_time && <Pill status="tag">First request</Pill>}</h2>
          <p>Requested {fmtWhen(r.created_at)} · <TimeLeft r={r} /></p>
        </div>
        {edit && !["collected", "rated", "cancelled"].includes(r.status) && <button className="btn danger" onClick={() => setCancelling(true)}>Cancel request</button>}
      </div>

      <div className="grid g-side">
        <div className="stack" style={{ gap: 16 }}>
          {canRoute && (
            <Card title={r.status === "new" ? "Send to an agency" : "Waiting for the agency"}>
              <div className="stack">
                {r.status === "with_partner" && <div className="notice">{r.partner.name} has this request. They will assign a collector or deny it. You can move it to another agency.</div>}
                {r.routings.some((x) => x.response === "denied") && (
                  <div className="error">Denied before: {r.routings.filter((x) => x.response === "denied").map((x) => `${x.partner} (${x.reason})`).join("; ")}</div>
                )}
                <div className="table-wrap"><table>
                  <thead><tr><th></th><th>Agency</th><th>Covers</th><th className="num">Open now</th><th className="num">Denied</th></tr></thead>
                  <tbody>
                    {r.partner_options.map((p) => (
                      <tr key={p.id} className="click" onClick={() => setChoice(String(p.id))}>
                        <td><input type="radio" name="partner" checked={String(selected) === String(p.id)} onChange={() => setChoice(String(p.id))} aria-label={p.name} /></td>
                        <td><b>{p.name}</b><div className="sub">{p.kind} · {p.collectors} collectors</div></td>
                        <td>
                          <span className="row" style={{ gap: 4 }}>
                            <Pill status={p.covers_zone ? "ok" : "warn"}>{p.covers_zone ? "This zone" : "Other zones"}</Pill>
                            {!p.covers_waste && <Pill status="warn">Not all waste types</Pill>}
                            {p.denied_this && <Pill status="denied">Denied this one</Pill>}
                          </span>
                        </td>
                        <td className="num">{p.open}</td>
                        <td className="num">{p.denied}</td>
                      </tr>
                    ))}
                  </tbody>
                </table></div>
                {error && <div className="error">{error}</div>}
                <div className="row">
                  <button className="btn primary" disabled={!selected || (r.partner && String(r.partner.id) === String(selected))} onClick={route}>
                    {r.status === "new" ? "Send to agency" : "Move to this agency"}
                  </button>
                  <span className="small muted">The agency gets an app notification and a WhatsApp message straight away.</span>
                </div>
              </div>
            </Card>
          )}

          {r.collector && r.status !== "cancelled" && <Progress r={r} edit={edit} onChanged={reload} />}

          <Card title="Request">
            <dl className="facts">
              <dt>Household</dt><dd><Link to={`/households/${r.household.id}`}>{r.household.name}</Link> · {r.household.phone} · {r.household.language}</dd>
              <dt>Address</dt><dd>{r.address}<br /><span className="muted">Zone {r.zone.no} · {r.zone.name}</span></dd>
              <dt>GPS location</dt>
              <dd>
                {(() => {
                  const dest = resolvePickupCoords(r);
                  if (!dest) return <span className="muted">Unavailable</span>;
                  return (
                    <>
                      <span className="mono">{dest.lat.toFixed(6)}, {dest.lng.toFixed(6)}</span>
                      {r.household?.location_verified_at && <span className="small muted"> · verified {fmtWhen(r.household.location_verified_at)}</span>}
                      {r.household?.location_address && <div className="small muted">{r.household.location_address}</div>}
                    </>
                  );
                })()}
              </dd>
              <dt>Waste</dt><dd>{r.materials.join(", ")}, about {kg(r.est_kg)}</dd>
              <dt>Preferred time</dt><dd>{fmtWhen(r.preferred_at)}</dd>
              <dt>Photo from household</dt><dd>{r.household_photos?.length ? "Yes, sent on WhatsApp" : r.has_photo ? "Sent on WhatsApp (no image file saved)" : "No"}</dd>
              {r.partner && <><dt>Agency</dt><dd>{r.partner.name}</dd></>}
              {r.collector && <><dt>Collector</dt><dd>{r.collector.name} ({r.collector.code}) · {fmtWhen(r.scheduled_at)}</dd></>}
              {r.pickup_photo && <><dt>Pickup photo</dt><dd><a href={uploadsUrl(r.pickup_photo)} target="_blank" rel="noreferrer">Open photo</a></dd></>}
              {r.rating && <><dt>Rating</dt><dd>Punctuality {r.rating.punctuality ?? "—"} / 5 · Behaviour {r.rating.behaviour ?? "—"} / 5</dd></>}
            </dl>
          </Card>

          {!r.trip && <PickupLocationCard r={r} />}

          <Card title="Household Waste Photos" extra={<span className="small muted">{r.household_photos?.length || 0}</span>}>
            {r.household_photos?.length ? (
              <div className="row" style={{ gap: 12, flexWrap: "wrap" }}>
                {r.household_photos.map((p) => (
                  <div key={p.id} className="stack" style={{ gap: 4, width: 150 }}>
                    <button type="button" onClick={() => setPreviewPhoto(p)} style={{ padding: 0, border: "1px solid var(--line)", borderRadius: 8, overflow: "hidden", background: "var(--bg)", cursor: "pointer", height: 112, display: "grid", placeItems: "center" }}>
                      <AuthImage src={p.url} alt={`Waste photo ${p.id}`} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                    </button>
                    <span className="small muted">{fmtWhen(p.created_at)}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty">No household waste photos uploaded for this request.</div>
            )}
          </Card>

          {r.total_kg != null && <CollectedCard r={r} onSaved={reload} />}

          <Card title="Messages sent" extra={<span className="small muted">{r.notifications.length}</span>}>
            {r.notifications.length ? (
              <div className="stack">
                {r.notifications.map((n, i) => (
                  <div className="msg" key={i}>
                    <div className="meta"><span><b>{CHANNEL[n.channel] || n.channel}</b> to {TO[n.to] || n.to} · {n.recipient}</span><span>{fmtWhen(n.at)} · <Pill status="ok">{n.status}</Pill></span></div>
                    {n.body}
                  </div>
                ))}
              </div>
            ) : <div className="empty">Nothing sent yet.</div>}
          </Card>
        </div>

        <Card title="Timeline">
          <ul className="timeline">
            {r.events.map((e, i) => (
              <li key={i}><div>{e.text}</div><div className="when">{fmtWhen(e.at)} · {e.actor}</div></li>
            ))}
          </ul>
        </Card>
      </div>

      {cancelling && (
        <Modal title={`Cancel ${r.code}`} onClose={() => setCancelling(false)}>
          <p style={{ margin: 0 }}>The household is told on WhatsApp. This can't be undone.</p>
          <label className="field"><span>Reason</span><input id="cancel-reason" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Household asked to cancel" /></label>
          <div className="row"><button className="btn primary" onClick={cancel}>Cancel request</button><button className="btn" onClick={() => setCancelling(false)}>Keep it</button></div>
        </Modal>
      )}
      {previewPhoto && (
        <Modal title={`Household Waste Photo · ${r.code}`} onClose={() => setPreviewPhoto(null)}>
          <div className="stack" style={{ gap: 10 }}>
            <AuthImage src={previewPhoto.url} alt={`Waste photo ${previewPhoto.id}`} style={{ maxWidth: "100%", maxHeight: "70vh", objectFit: "contain", borderRadius: 8 }} />
            <div className="row between small muted">
              <span>Uploaded {fmtWhen(previewPhoto.created_at)}</span>
              <span>{previewPhoto.mime} · {Math.round((previewPhoto.size || 0) / 1024)} KB</span>
            </div>
          </div>
        </Modal>
      )}
    </main>
  );
}

/** Asked for vs collected, and corrections by the central team within a week. */
function CollectedCard({ r, onSaved }) {
  const [meta] = usePoll(() => api("/meta"), 0);
  const [editing, setEditing] = useState(false);
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const asked = new Set(r.requested.map((x) => x.material_id));
  const got = new Set(r.weighed.map((w) => w.material_id));

  function start() {
    const ids = [...new Set([...r.requested.map((x) => x.material_id), ...r.weighed.map((w) => w.material_id)])];
    setRows(ids.map((id) => ({ material_id: id, kg: String(r.weighed.find((w) => w.material_id === id)?.kg ?? "") })));
    setEditing(true);
  }
  async function save() {
    setError("");
    try {
      await api(`/requests/${r.id}/collected`, { method: "PUT", body: { items: rows.map((x) => ({ material_id: x.material_id, kg: Number(x.kg) || 0 })) } });
      setEditing(false);
      onSaved();
    } catch (e) { setError(e.message); }
  }
  const name = (id) => meta?.materials.find((m) => m.id === id)?.name || id;

  return (
    <Card title="Asked for and collected" extra={r.can_correct
      ? <span className="small muted">Can be corrected until {fmtWhen(r.correct_until)}</span>
      : <span className="small muted">Locked</span>}>
      {!editing ? (
        <div className="stack">
          <div className="compare">
            <div>
              <h4>Asked for</h4>
              {r.requested.map((x) => <div key={x.material_id} className={got.has(x.material_id) ? "" : "diff-miss"}>{x.material}{!got.has(x.material_id) && " (not given)"}</div>)}
              <div className="small muted">About {kg(r.est_kg)}</div>
            </div>
            <div>
              <h4>Collected</h4>
              {r.weighed.map((w) => <div key={w.material_id} className={asked.has(w.material_id) ? "" : "diff-add"}>{w.material}: {kg(w.kg)}{!asked.has(w.material_id) && " (extra)"}</div>)}
              <div><b>Total {kg(r.total_kg)}</b></div>
            </div>
          </div>
          {r.pickup_photo && <a href={uploadsUrl(r.pickup_photo)} target="_blank" rel="noreferrer">Open pickup photo</a>}
          {r.can_correct && <div><button className="btn sm" onClick={start}>Correct weights</button></div>}
        </div>
      ) : (
        <div className="stack">
          {rows.map((x, i) => (
            <div key={x.material_id} className="row" style={{ flexWrap: "nowrap" }}>
              <span style={{ flex: 1 }}>{name(x.material_id)}{asked.has(x.material_id) ? "" : " (extra)"}</span>
              <input id={`kg-${x.material_id}`} type="number" min="0" step="0.1" style={{ width: 110 }} value={x.kg} placeholder="0"
                onChange={(e) => setRows(rows.map((y, j) => (j === i ? { ...y, kg: e.target.value } : y)))} /> <span className="small muted">kg</span>
            </div>
          ))}
          <select id="add-material" value="" onChange={(e) => e.target.value && setRows([...rows, { material_id: Number(e.target.value), kg: "" }])}>
            <option value="">+ Add another material</option>
            {meta?.materials.filter((m) => !rows.some((x) => x.material_id === m.id)).map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
          <span className="small muted">Leave a material at 0 if it wasn't given. The change is kept in the timeline; the household is not messaged again.</span>
          {error && <div className="error">{error}</div>}
          <div className="row"><button className="btn primary" onClick={save}>Save correction</button><button className="btn" onClick={() => setEditing(false)}>Cancel</button></div>
        </div>
      )}
    </Card>
  );
}

const FLOW = [["assigned", "Assigned", "assigned_at"], ["acknowledged", "Acknowledged", "acknowledged_at"],
              ["on_the_way", "On the way", "started_at"], ["arrived", "At the door", "arrived_at"], ["collected", "Collected", "collected_at"]];

/** The collector's progress, the household's OTP, and the trip on the map. */
function Progress({ r, edit, onChanged }) {
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const step = r.step === "rated" ? "collected" : r.step;
  const at = FLOW.findIndex(([k]) => k === step);
  const live = ["acknowledged", "on_the_way", "arrived"].includes(r.step);
  async function newOtp() {
    setError(""); setSent(false);
    if (!window.confirm(`Send ${r.household.name} a new OTP on WhatsApp? The old one stops working.`)) return;
    try { await api(`/requests/${r.id}/otp`, { method: "POST" }); setSent(true); onChanged(); } catch (e) { setError(e.message); }
  }
  return (
    <Card title="Collector's progress" extra={<span className="small muted">{r.collector.name} ({r.collector.code}){r.recorded_by === "partner" ? " · recorded by the agency" : ""}</span>}>
      <div className="stack">
        <ol className="steps">
          {FLOW.map(([k, label, field], i) => (
            <li key={k} className={i < at || (i === at && step === "collected") ? "done" : i === at ? "now" : ""}>
              {label}<small>{r[field] ? fmtWhen(r[field]) : i <= at ? "" : "—"}</small>
            </li>
          ))}
        </ol>
        {r.step === "assigned" && <div className="notice">Waiting for {r.collector.name} to tap "I'll collect this" in the app. The household gets the collector's name and an OTP as soon as they do.</div>}
        {live && (
          <div className="row between">
            <span>
              <b>Household's OTP:</b>{" "}
              {r.otp_ok ? <Pill status="ok">Checked at the door</Pill>
                : r.otp_locked ? <Pill status="bad">Locked after {r.otp_tries} wrong tries</Pill>
                  : <Pill status="tag">Sent on WhatsApp{r.otp_tries ? ` · ${r.otp_tries} wrong ${r.otp_tries === 1 ? "try" : "tries"}` : ""}</Pill>}
              <span className="small muted"> The code is shown only to the household.</span>
            </span>
            {edit && !r.otp_ok && <button className="btn sm" id="new-otp" onClick={newOtp}>Send a new OTP</button>}
          </div>
        )}
        {sent && <div className="notice">A new OTP was sent to the household on WhatsApp.</div>}
        {error && <div className="error">{error}</div>}
        {r.trip && <TripMap r={r} />}
      </div>
    </Card>
  );
}

function PickupLocationCard({ r }) {
  const dest = resolvePickupCoords(r);
  const el = useRef(null);
  const map = useRef(null);

  useEffect(() => {
    if (!dest || !el.current) return;
    map.current = L.map(el.current, { scrollWheelZoom: false }).setView([dest.lat, dest.lng], 15);
    addBasemap(map.current);
    L.marker([dest.lat, dest.lng], { icon: dot("#e07b39", "H") })
      .bindTooltip(`Household · ${r.address || r.household?.location_address || "Pickup location"}`)
      .addTo(map.current);
    const ro = new ResizeObserver(() => map.current?.invalidateSize());
    ro.observe(el.current);
    return () => { ro.disconnect(); map.current?.remove(); map.current = null; };
  }, [dest?.lat, dest?.lng, r.address]);

  return (
    <Card title="Pickup Location Map" extra={dest && <span className="mono small muted">{dest.lat.toFixed(5)}, {dest.lng.toFixed(5)}</span>}>
      {dest ? (
        <div ref={el} className="map" />
      ) : (
        <div className="empty">Household GPS location is unavailable for this request.</div>
      )}
    </Card>
  );
}

function TripMap({ r }) {
  const el = useRef(null);
  const map = useRef(null);
  const layer = useRef(null);
  const [route, setRoute] = useState(null);
  const t = r.trip;
  const dest = resolvePickupCoords(r);
  const trailKey = `${t.id}:${t.trail.length}:${t.last_at}`;

  useEffect(() => {
    map.current = L.map(el.current, { scrollWheelZoom: false }).setView([dest?.lat ?? 12.965, dest?.lng ?? 77.62], 14);
    addBasemap(map.current);
    layer.current = L.layerGroup().addTo(map.current);
    const ro = new ResizeObserver(() => map.current?.invalidateSize());
    ro.observe(el.current);
    return () => { ro.disconnect(); map.current.remove(); map.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (t.start && dest) roadRoute(t.start, [dest.lat, dest.lng], t.mode).then(setRoute);
  }, [t.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!layer.current) return;
    layer.current.clearLayers();
    const pts = [];
    if (route?.coords) { L.polyline(route.coords, { color: "#7c8aa0", weight: 4, opacity: 0.55, dashArray: "6 8" }).addTo(layer.current); pts.push(...route.coords); }
    if (t.trail.length > 1) { L.polyline(t.trail, { color: "#0f766e", weight: 5, opacity: 0.9 }).addTo(layer.current); pts.push(...t.trail); }
    if (dest) { L.marker([dest.lat, dest.lng], { icon: dot("#e07b39", "H") }).bindTooltip(`Household · ${r.address}`).addTo(layer.current); pts.push([dest.lat, dest.lng]); }
    if (t.start) L.circleMarker(t.start, { radius: 6, color: "#0b544e", fillColor: "#fff", fillOpacity: 1, weight: 3 }).bindTooltip("Journey started here").addTo(layer.current);
    if (r.collected_at_point) L.circleMarker(r.collected_at_point, { radius: 7, color: "#22774f", fillColor: "#2e9e6b", fillOpacity: 0.9, weight: 2 }).bindTooltip("Collection recorded here").addTo(layer.current);
    const now = t.last || t.start;
    if (now && !t.ended_at) L.marker(now, { icon: dot("#0f766e", r.collector.name.slice(0, 1)), zIndexOffset: 500 }).bindTooltip(`${r.collector.name}, last seen ${fmtWhen(t.last_at)}`).addTo(layer.current);
    if (pts.length) map.current.fitBounds(pts, { padding: [30, 30], maxZoom: 16 });
  }, [trailKey, route]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="stack" style={{ gap: 6 }}>
      <div ref={el} className="map" />
      <div className="small muted">
        {t.mode === "foot" ? "On foot" : "Two-wheeler"} · planned {km(t.planned_m)}, {mins(t.planned_s)} · travelled {km(t.travelled_m)}
        {t.arrived_at && t.started_at ? ` · took ${mins((new Date(t.arrived_at) - new Date(t.started_at)) / 1000)}` : ""}
        {" · "}solid line: where the collector went; dashed line: the planned road route
      </div>
    </div>
  );
}
