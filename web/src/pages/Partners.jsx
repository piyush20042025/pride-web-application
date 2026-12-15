import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, upload } from "../api.js";
import { ago, AuthImage, can, Card, fmtDate, fmtWhen, kg, Kpi, Modal, Pill, Score, usePoll } from "../ui.jsx";

export function Partners() {
  const [rows, reload] = usePoll(() => api("/partners"), 15000);
  const [adding, setAdding] = useState(false);
  return (
    <main className="page">
      <div className="page-head">
        <div><h2>Agencies</h2><p>The agencies (partners) that take requests and send their own waste collectors.</p></div>
        {can("masters", "edit") && <button className="btn primary" onClick={() => setAdding(true)}>Add agency</button>}
      </div>
      {adding && <PartnerForm onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload(); }} />}
      <div className="grid g3">
        {rows?.map((p) => (
          <Link key={p.id} to={`/partners/${p.id}`} className="card" style={{ color: "inherit" }}>
            <div className="card-head"><h3>{p.name}</h3><span className="row" style={{ gap: 6 }}>{!p.active && <Pill status="cancelled">Switched off</Pill>}<span className="small muted">{p.code}</span></span></div>
            <div className="card-body stack">
              <div className="row" style={{ gap: 4 }}>{p.zones.map((z) => <Pill key={z.id} status="tag">Zone {z.no} · {z.name}</Pill>)}</div>
              <div className="grid g3" style={{ gap: 8 }}>
                <div><div className="small muted">Open now</div><b className="num">{p.open}</b></div>
                <div><div className="small muted">Collected</div><b className="num">{p.collected}</b></div>
                <div><div className="small muted">Denied</div><b className="num">{p.denied} of {p.routed}</b></div>
              </div>
              <div className="small muted">{p.kind} · {p.collectors} collectors · {kg(p.kg)} collected</div>
            </div>
          </Link>
        ))}
      </div>
    </main>
  );
}

export function PartnerDetail() {
  const { id } = useParams();
  const [p, reload] = usePoll(() => api(`/partners/${id}`), 15000, [id]);
  const [editing, setEditing] = useState(false);
  const [collector, setCollector] = useState(null);
  if (!p) return <main className="page"><div className="empty">Loading…</div></main>;
  return (
    <main className="page">
      <div className="page-head">
        <div>
          <p className="small"><Link to="/partners">Agencies</Link> /</p>
          <h2>{p.name}</h2>
          <p>{p.kind} · {p.address} · {p.phone} · Coordinator: {p.coordinators.join(", ") || "none yet"}</p>
        </div>
        <div className="row">
          {!p.active && <Pill status="cancelled">Switched off</Pill>}
          {can("masters", "edit") && <button className="btn" onClick={() => setEditing(true)}>Edit agency</button>}
          {can("masters", "edit") && <button className="btn primary" disabled={!p.active} onClick={() => setCollector({ partner_id: p.id })}>Add collector</button>}
        </div>
      </div>
      {editing && <PartnerForm p={p} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); reload(); }} />}
      {collector && <CollectorForm c={collector} onClose={() => setCollector(null)} onSaved={() => { setCollector(null); reload(); }} />}
      <div className="grid g4">
        <Kpi label="Open now" value={p.open} />
        <Kpi label="Collected" value={p.collected} sub={kg(p.kg)} />
        <Kpi label="Denied" value={p.denied} sub={`of ${p.routed} sent`} alert={p.routed && p.denied / p.routed > 0.15} />
        <Kpi label="Collectors" value={p.collectors} />
      </div>
      <div className="row" style={{ gap: 6 }}>
        <span className="small muted">Covers</span>{p.zones.map((z) => <Pill key={z.id} status="tag">Zone {z.no} · {z.name}</Pill>)}
        <span className="small muted" style={{ marginLeft: 10 }}>Takes</span><span className="small">{p.materials.join(", ")}</span>
      </div>
      <div className="grid g-side">
        <Card title="Collectors" tight>
          <div className="table-wrap"><table>
            <thead><tr><th>Collector</th><th>WhatsApp number</th><th>App sign-in</th><th className="num">Pickups</th><th className="num">Collected</th><th>Punctuality</th><th>Behaviour</th><th>Checks</th><th /></tr></thead>
            <tbody>
              {p.collector_list.map((c) => (
                <tr key={c.id}>
                  <td>
                    <div className="row" style={{ gap: 10, flexWrap: "nowrap", alignItems: "center" }}>
                      {c.photo ? (
                        <AuthImage src={c.photo} alt={c.name} style={{ width: 34, height: 34, borderRadius: "50%", objectFit: "cover", flex: "none", border: "1px solid var(--line)" }}
                          fallback={<span style={{ width: 34, height: 34, borderRadius: "50%", background: "var(--bg)", display: "inline-grid", placeItems: "center", fontSize: 12, fontWeight: 600, flex: "none" }}>{c.name.slice(0, 1)}</span>} />
                      ) : (
                        <span style={{ width: 34, height: 34, borderRadius: "50%", background: "var(--bg)", border: "1px solid var(--line)", display: "inline-grid", placeItems: "center", fontSize: 12, fontWeight: 600, flex: "none", color: "var(--muted)" }}>{c.name.slice(0, 1)}</span>
                      )}
                      <div>
                        <b>{c.name}</b>{!c.active && <> <Pill status="cancelled">Switched off</Pill></>}
                        <div className="sub">{c.code} · joined {fmtDate(c.joined_on)}</div>
                      </div>
                    </div>
                  </td>
                  <td>{c.phone}</td>
                  <td>{c.username ? <>{c.username}<div className="sub">{c.last_seen_at ? `seen ${ago(c.last_seen_at)}` : "never signed in"}</div></> : <span className="muted">None</span>}</td>
                  <td className="num">{c.pickups}{c.upcoming ? <div className="sub">{c.upcoming} upcoming</div> : null}</td>
                  <td className="num">{kg(c.kg)}</td>
                  <td><Score v={c.punctuality} /></td>
                  <td><Score v={c.behaviour} /></td>
                  <td><span className="row" style={{ gap: 4 }}><Pill status={c.id_verified ? "ok" : "warn"}>ID card</Pill><Pill status={c.kit_issued ? "ok" : "warn"}>Safety kit</Pill></span></td>
                  <td>{can("masters", "edit") && <button className="btn sm" onClick={() => setCollector(c)}>Edit</button>}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
        <Card title="Denials" extra={<span className="small muted">{p.denials.length}</span>}>
          {p.denials.length ? (
            <ul className="timeline">{p.denials.map((d, i) => <li key={i}><div><b>{d.code}</b>: {d.reason}</div><div className="when">{fmtWhen(d.at)}</div></li>)}</ul>
          ) : <div className="empty">No denials.</div>}
        </Card>
      </div>
    </main>
  );
}

/** Add or edit a partner: details, zones covered and waste types taken. */
function PartnerForm({ p, onClose, onSaved }) {
  const [meta] = usePoll(() => api("/meta"), 0);
  const [f, setF] = useState({
    name: p?.name || "", kind: p?.kind || "", phone: p?.phone || "", address: p?.address || "",
    zone_ids: p?.zone_ids || [], material_ids: p?.material_ids || [], active: p ? p.active : true,
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  // Functional update, so quick clicks on several chips all count.
  const toggle = (k, id) => setF((cur) => ({ ...cur, [k]: cur[k].includes(id) ? cur[k].filter((x) => x !== id) : [...cur[k], id] }));
  async function submit(e) {
    e.preventDefault();
    if (p && p.active && !f.active && !window.confirm(`Switch off ${p.name}? Its coordinators are signed out and it gets no new requests.`)) return;
    setBusy(true); setError("");
    try { await api(p ? `/partners/${p.id}` : "/partners", { method: p ? "PUT" : "POST", body: f }); onSaved(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <Modal title={p ? `Edit ${p.name}` : "Add an agency"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field"><span>Name</span><input id="partner-name" value={f.name} onChange={set("name")} maxLength={120} /></label>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>Kind</span><select id="partner-kind" value={f.kind} onChange={set("kind")}>
            <option value="">Choose…</option>{meta?.partner_kinds.map((k) => <option key={k}>{k}</option>)}</select></label>
          <label className="field"><span>Phone</span><input id="partner-phone" inputMode="tel" value={f.phone} onChange={set("phone")} placeholder="10 digits" /></label>
        </div>
        <label className="field"><span>Address</span><input id="partner-address" value={f.address} onChange={set("address")} maxLength={255} /></label>
        <div className="field"><span>Zones covered</span><div className="chips">{meta?.zones.map((z) => (
          <button type="button" key={z.id} className={`chip${f.zone_ids.includes(z.id) ? " on" : ""}`} onClick={() => toggle("zone_ids", z.id)}>Zone {z.no} · {z.name}</button>))}</div></div>
        <div className="field"><span>Waste types taken</span><div className="chips">{meta?.materials.map((m) => (
          <button type="button" key={m.id} className={`chip${f.material_ids.includes(m.id) ? " on" : ""}`} onClick={() => toggle("material_ids", m.id)}>{m.name}</button>))}</div></div>
        {p && <label className="row"><input id="partner-active" type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} /> Takes new requests</label>}
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>{p ? "Save changes" : "Add agency"}</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}

const PHOTO_ACCEPT = ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp";
const PHOTO_MAX_BYTES = 10 * 1024 * 1024;
const PHOTO_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

/** Register or edit a collector. Collectors use the mobile app; they are also reached on WhatsApp at this number. */
function CollectorForm({ c, onClose, onSaved }) {
  const [meta] = usePoll(() => api("/meta"), 0);
  const editing = Boolean(c.id);
  const [f, setF] = useState({
    name: c.name || "", phone: c.phone || "", address: c.address || "", zone_id: c.zone_id || "", zone2_id: c.zone2_id || "",
    id_verified: c.id_verified ?? false, kit_issued: c.kit_issued ?? false, active: c.active ?? true,
  });
  const [photoFile, setPhotoFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [removePhoto, setRemovePhoto] = useState(false);
  const [savedId, setSavedId] = useState(c.id || null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!photoFile) { setPreviewUrl(""); return undefined; }
    const u = URL.createObjectURL(photoFile);
    setPreviewUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [photoFile]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  function onSelectPhoto(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    if (!PHOTO_TYPES.has(file.type) && !["jpg", "jpeg", "png", "webp"].includes(ext)) {
      setError("Unsupported image format. Please choose a JPG, JPEG, PNG or WebP file.");
      e.target.value = "";
      return;
    }
    if (file.size > PHOTO_MAX_BYTES) {
      setError("Collector profile photo must be 10 MB or smaller.");
      e.target.value = "";
      return;
    }
    setError("");
    setPhotoFile(file);
    setRemovePhoto(false);
  }

  async function submit(e) {
    e.preventDefault();
    if (!f.zone_id) return setError("Choose the collector's main zone.");
    if (editing && c.active && !f.active && !window.confirm(`Switch off ${c.name}? They won't be offered for new pickups.`)) return;
    const body = { ...f, zone_id: Number(f.zone_id), zone2_id: f.zone2_id ? Number(f.zone2_id) : null, ...(savedId ? {} : { partner_id: c.partner_id }) };
    setBusy(true); setError("");
    try {
      const targetId = savedId;
      const saved = await api(targetId ? `/collectors/${targetId}` : "/collectors", { method: targetId ? "PUT" : "POST", body });
      if (!savedId) setSavedId(saved.id);
      if (photoFile) {
        const form = new FormData();
        form.append("file", photoFile);
        await upload(`/collectors/${saved.id}/photo`, form);
      } else if (editing && removePhoto && c.photo) {
        await api(`/collectors/${saved.id}/photo`, { method: "DELETE" });
      }
      onSaved();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  const showExisting = editing && c.photo && !photoFile && !removePhoto;
  return (
    <Modal title={editing ? `Edit ${c.name}` : "Register a collector"} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <div className="field">
          <span>Collector Profile Photo</span>
          <div className="row" style={{ gap: 12, alignItems: "center" }}>
            {previewUrl ? (
              <img src={previewUrl} alt="Selected preview" style={{ width: 64, height: 64, borderRadius: "50%", objectFit: "cover", border: "1px solid var(--line)" }} />
            ) : showExisting ? (
              <AuthImage src={c.photo} alt={c.name} style={{ width: 64, height: 64, borderRadius: "50%", objectFit: "cover", border: "1px solid var(--line)" }} />
            ) : (
              <span style={{ width: 64, height: 64, borderRadius: "50%", background: "var(--bg)", border: "1px dashed var(--line)", display: "inline-grid", placeItems: "center", fontSize: 11, color: "var(--muted)" }}>No photo</span>
            )}
            <div className="stack" style={{ gap: 6, flex: 1 }}>
              <input id="col-photo" type="file" accept={PHOTO_ACCEPT} onChange={onSelectPhoto} disabled={busy} />
              <div className="row" style={{ gap: 8 }}>
                <span className="small muted">JPG, JPEG, PNG or WebP · max 10 MB</span>
                {(photoFile || showExisting) && (
                  <button type="button" className="btn sm danger" disabled={busy} onClick={() => { setPhotoFile(null); setRemovePhoto(true); }}>
                    Remove photo
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
        <label className="field"><span>Full name</span><input id="col-name" value={f.name} onChange={set("name")} maxLength={80} /></label>
        <label className="field"><span>WhatsApp number</span><input id="col-phone" inputMode="tel" value={f.phone} onChange={set("phone")} placeholder="10 digits" /></label>
        <label className="field"><span>Address</span><input id="col-address" value={f.address} onChange={set("address")} maxLength={255} /></label>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>Main zone</span><select id="col-zone" value={f.zone_id} onChange={set("zone_id")}>
            <option value="">Choose…</option>{meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}</select></label>
          <label className="field"><span>Second zone (optional)</span><select id="col-zone2" value={f.zone2_id} onChange={set("zone2_id")}>
            <option value="">None</option>{meta?.zones.filter((z) => String(z.id) !== String(f.zone_id)).map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}</select></label>
        </div>
        <label className="row"><input id="col-id" type="checkbox" checked={f.id_verified} onChange={(e) => setF({ ...f, id_verified: e.target.checked })} /> ID card checked</label>
        <label className="row"><input id="col-kit" type="checkbox" checked={f.kit_issued} onChange={(e) => setF({ ...f, kit_issued: e.target.checked })} /> Safety kit given</label>
        {editing && <label className="row"><input id="col-active" type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} /> Available for pickups</label>}
        {!editing && <div className="notice">An app sign-in is made from the collector's first name, with the password 123456. They change it in the app. It is listed on Settings, Users.</div>}
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>{busy ? "Saving…" : editing ? "Save changes" : "Register"}</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}
