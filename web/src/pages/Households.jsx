import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Card, fmtDate, fmtWhen, kg, Modal, Pill, StatusPills, usePoll } from "../ui.jsx";
import { PersonalPanel } from "./Personalised.jsx";

export function Households() {
  const [q, setQ] = useState("");
  const [rows] = usePoll(() => api("/households"), 15000);
  const nav = useNavigate();
  const shown = (rows || []).filter((h) => !q || `${h.code} ${h.name} ${h.zone}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <main className="page">
      <div className="page-head">
        <div><h2>Households</h2><p>People who use the WhatsApp service. Open one to see the persona built from their answers.</p></div>
        <input id="hh-search" type="search" placeholder="Name, code, area" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <Card tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Household</th><th>Area</th><th>Profile</th><th className="num">Requests</th><th className="num">Answers</th><th>Questions</th></tr></thead>
          <tbody>
            {shown.map((h) => (
              <tr key={h.id} className="click" onClick={() => nav(`/households/${h.id}`)}>
                <td><b>{h.name}</b>{h.phone.startsWith("erased-") && <> <Pill status="cancelled">Data erased</Pill></>}<div className="sub">{h.code}{h.phone.startsWith("erased-") ? "" : ` · ${h.phone}`}</div></td>
                <td>{h.zone || <span className="muted">Not given</span>}</td>
                <td>{[h.age_band, h.gender, h.language].filter(Boolean).join(" · ")}</td>
                <td className="num">{h.requests}</td>
                <td className="num">{h.answers}</td>
                <td>{h.questions_ok ? <Pill status="ok">Agreed</Pill> : <Pill>Not agreed</Pill>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </Card>
    </main>
  );
}

export function HouseholdDetail() {
  const { id } = useParams();
  const [h, reload] = usePoll(() => api(`/households/${id}`), 10000, [id]);
  const [asking, setAsking] = useState(false);
  const [editing, setEditing] = useState(false);
  const [erasing, setErasing] = useState(false);
  if (!h) return <main className="page"><div className="empty">Loading…</div></main>;
  const erased = h.phone.startsWith("erased-");
  return (
    <main className="page">
      <div className="page-head">
        <div>
          <p className="small"><Link to="/households">Households</Link> /</p>
          <h2>{h.name || "New household"} <span className="small muted">{h.code}</span></h2>
          <p>{erased ? "Personal data erased on request" : <>{h.phone} · {h.address || "No address yet"}{h.zone && `, ${h.zone}`}</>}</p>
        </div>
        {!erased && <div className="row">
          <button className="btn" onClick={() => setEditing(true)}>Edit profile</button>
          <button className="btn danger" onClick={() => setErasing(true)}>Erase personal data</button>
          <button className="btn primary" onClick={() => setAsking(true)}>Send personalised questions</button>
        </div>}
      </div>
      {editing && <HouseholdForm h={h} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); reload(); }} />}
      {erasing && <EraseForm h={h} onClose={() => setErasing(false)} onDone={() => { setErasing(false); reload(); }} />}
      {asking && (
        <Modal title={`Questions for ${h.name || h.code}`} onClose={() => { setAsking(false); reload(); }}>
          <PersonalPanel householdId={h.id} onSent={reload} />
        </Modal>
      )}
      {!erased && (
        <Card title="Saved GPS Location">
          <dl className="facts">
            <dt>Coordinates</dt>
            <dd>
              {Number.isFinite(h.lat) && Number.isFinite(h.lng) && !(h.lat === 0 && h.lng === 0)
                ? <span className="mono">{h.lat.toFixed(6)}, {h.lng.toFixed(6)}</span>
                : <span className="muted">Not verified yet</span>}
              {h.location_accuracy != null && Number.isFinite(h.location_accuracy) && (
                <span className="small muted"> · ±{Math.round(h.location_accuracy)} m</span>
              )}
            </dd>
            <dt>Map address</dt>
            <dd>{h.location_address || <span className="muted">—</span>}</dd>
            <dt>Verified at</dt>
            <dd>{h.location_verified_at ? fmtWhen(h.location_verified_at) : <span className="muted">Not verified yet</span>}</dd>
          </dl>
        </Card>
      )}
      <div className="grid g2">
        <Card title="Persona" extra={<span className="small muted">Builds up with every set answered</span>}>
          {h.persona.map((t, i) => (
            <div className="trait" key={i}>
              <span className="muted small">{t.trait}</span><span>{t.value}</span><span className="src">{t.source}</span>
            </div>
          ))}
          <p className="small muted" style={{ marginBottom: 0 }}>Each trait shows where it came from, so it can be explained, corrected or deleted.</p>
        </Card>
        <Card title="Consent">
          <dl className="facts">
            <dt>Pickup service</dt><dd>{h.consent_service_at ? `Agreed ${fmtDate(h.consent_service_at)}` : "Not yet"}</dd>
            {h.age_band === "Under 18" && <><dt>Parent's consent</dt><dd>{h.guardian_consent_at ? `Given ${fmtDate(h.guardian_consent_at)}` : "Not given: no questions are sent"}</dd></>}
            <dt>Language</dt><dd>{h.language}</dd>
            <dt>Questionnaires</dt><dd>{h.questions_opted_out ? "Stopped (replied STOP)" : h.consent_questions_at ? `Agreed ${fmtDate(h.consent_questions_at)}` : "Not agreed"}</dd>
          </dl>
          <h3 style={{ fontSize: 14, margin: "18px 0 8px" }}>Question sets received</h3>
          {h.sends.length ? h.sends.map((s, i) => (
            <div className="row between" key={i} style={{ padding: "4px 0" }}>
              <span>{s.kind === "personal" ? "Personal set" : s.set}</span><span className="small muted">{fmtDate(s.sent_at)} · <Pill status={s.status === "completed" ? "ok" : "warn"}>{s.status}</Pill></span>
            </div>
          )) : <p className="muted">None yet.</p>}
        </Card>
      </div>
      {h.campaigns.length > 0 && (
        <Card title="Campaigns for this person" extra={<span className="small muted">Questions in the order they are asked</span>}>
          <div className="stack">
            {h.campaigns.map((c) => (
              <div key={c.set_id}>
                <div className="row between"><Link to={`/campaigns/${c.campaign_id}`}><b>{c.campaign}</b></Link>
                  <Pill status={c.status === "completed" ? "ok" : c.status === "planned" ? "" : "warn"}>{{ planned: "Planned", queued: "Queued", asking: "Answering", completed: "Finished" }[c.status] || c.status}</Pill></div>
                <ol className="seq" style={{ marginTop: 6 }}>{c.questions.map((q) => (
                  <li key={q.id}>{q.text} <span className="row" style={{ gap: 3, display: "inline-flex" }}>{q.why.map((w) => <Pill key={w} status={w === "Everyone" ? "" : "tag"}>{w}</Pill>)}</span>
                    {q.answer && <div className="sub">Answered: <b>{q.answer}</b></div>}</li>
                ))}</ol>
              </div>
            ))}
          </div>
        </Card>
      )}
      {h.queries.length > 0 && (
        <Card title="Questions to the team" tight>
          <div className="table-wrap"><table>
            <thead><tr><th>Question</th><th>Status</th><th>Asked</th></tr></thead>
            <tbody>{h.queries.map((q) => (
              <tr key={q.id}><td><Link to="/queries?status=all">{q.code}</Link> {q.text}{q.replies.map((r, i) => <div key={i} className="sub">Reply: {r.body}</div>)}</td>
                <td><Pill status={q.status === "open" ? "new" : q.status === "answered" ? "ok" : "cancelled"}>{q.status === "open" ? "Waiting for reply" : q.status === "answered" ? "Answered" : "Closed"}</Pill></td>
                <td className="small muted">{fmtWhen(q.created_at)}</td></tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}
      {!erased && <Conversation id={h.id} />}
      <Card title="Answers" tight>
        {h.answers.length ? (
          <div className="table-wrap"><table>
            <thead><tr><th>Question</th><th>Answer</th><th>Set</th><th>When</th></tr></thead>
            <tbody>{h.answers.map((a, i) => <tr key={i}><td>{a.question}</td><td><b>{a.answer}</b></td><td>{a.set}</td><td className="small muted">{fmtWhen(a.at)}</td></tr>)}</tbody>
          </table></div>
        ) : <div className="empty">No answers yet.</div>}
      </Card>
      <Card title="Requests" tight>
        {h.requests.length ? (
          <div className="table-wrap"><table>
            <thead><tr><th>Request</th><th>Waste</th><th>Status</th><th>Collected</th></tr></thead>
            <tbody>{h.requests.map((r) => (
              <tr key={r.id}><td><Link to={`/requests/${r.id}`}>{r.code}</Link><div className="sub">{fmtWhen(r.created_at)}</div></td>
                <td>{r.materials.join(", ")}</td><td><StatusPills r={r} /></td><td className="num">{r.total_kg != null ? kg(r.total_kg) : "—"}</td></tr>
            ))}</tbody>
          </table></div>
        ) : <div className="empty">No requests yet.</div>}
      </Card>
    </main>
  );
}

/** The household's WhatsApp chat, loaded when opened. */
function Conversation({ id }) {
  const [open, setOpen] = useState(false);
  const [msgs] = usePoll(() => (open ? api(`/households/${id}/messages?limit=200`) : Promise.resolve(null)), open ? 15000 : 0, [id, open]);
  return (
    <Card title="WhatsApp conversation" extra={<button className="btn sm" onClick={() => setOpen(!open)}>{open ? "Hide" : "Show"}</button>}>
      {!open ? <p className="muted" style={{ margin: 0 }}>The full chat between this household and the PRIDE WhatsApp service.</p>
        : !msgs ? <div className="empty">Loading…</div>
        : msgs.length ? (
          <div className="thread" style={{ maxHeight: 480, overflowY: "auto" }}>
            {msgs.map((m) => <div key={m.id} className={`say ${m.direction === "in" ? "them" : "us"}`}>{m.body}<span className="t">{m.direction === "in" ? "Household" : "PRIDE"} · {fmtWhen(m.at)}</span></div>)}
          </div>
        ) : <div className="empty">No messages yet.</div>}
    </Card>
  );
}

/** Correct a household's profile, or stop questionnaires. */
function HouseholdForm({ h, onClose, onSaved }) {
  const [meta] = usePoll(() => api("/meta"), 0);
  const [f, setF] = useState({ name: h.name || "", address: h.address || "", zone_id: h.zone_id || "", language: h.language, age_band: h.age_band || "",
                               gender: h.gender || "", dwelling: h.dwelling || "", questions_opted_out: h.questions_opted_out });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try { await api(`/households/${h.id}`, { method: "PUT", body: { ...f, zone_id: f.zone_id ? Number(f.zone_id) : null } }); onSaved(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <Modal title={`Edit ${h.name || h.code}`} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <p className="small muted" style={{ margin: 0 }}>Use this when the household asks for a correction. The phone number can't be changed here: it is their WhatsApp number.</p>
        <label className="field"><span>Name</span><input id="hh-name" value={f.name} onChange={set("name")} maxLength={80} /></label>
        <label className="field"><span>Address</span><input id="hh-address" value={f.address} onChange={set("address")} maxLength={255} /></label>
        <div className="grid g2" style={{ gap: 10 }}>
          <label className="field"><span>Zone</span><select id="hh-zone" value={f.zone_id} onChange={set("zone_id")}>
            <option value="">Not given</option>{meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}</select></label>
          <label className="field"><span>Language</span><select id="hh-language" value={f.language} onChange={set("language")}>{meta?.languages.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field"><span>Age</span><select id="hh-age" value={f.age_band} onChange={set("age_band")}>
            <option value="">Not given</option>{meta?.age_bands.map((a) => <option key={a}>{a}</option>)}<option>Prefer not to say</option></select></label>
          <label className="field"><span>Gender</span><select id="hh-gender" value={f.gender} onChange={set("gender")}>
            <option value="">Not given</option>{meta?.genders.map((g) => <option key={g}>{g}</option>)}<option>Prefer not to say</option></select></label>
        </div>
        <label className="field"><span>Home</span><select id="hh-dwelling" value={f.dwelling} onChange={set("dwelling")}>
          <option value="">Not given</option><option>Apartment</option><option>Independent house</option></select></label>
        <label className="row"><input id="hh-stop" type="checkbox" checked={f.questions_opted_out} onChange={(e) => setF({ ...f, questions_opted_out: e.target.checked })} /> Stop sending questionnaires</label>
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn primary" disabled={busy}>Save changes</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}

/** Erase a household's personal data (DPDP request). The code must be typed to confirm. */
function EraseForm({ h, onClose, onDone }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try { await api(`/households/${h.id}/erase`, { method: "POST", body: { confirm: code } }); onDone(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <Modal title="Erase personal data" onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <p style={{ margin: 0 }}>This removes {h.name || "this household"}'s name, phone number, address, WhatsApp chat, answers and persona. It can't be undone.</p>
        <p className="small muted" style={{ margin: 0 }}>Pickup and weight records stay, without the address, so the totals and partner payments still add up.</p>
        <label className="field"><span>Type {h.code} to confirm</span><input id="erase-code" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" /></label>
        {error && <div className="error">{error}</div>}
        <div className="row"><button className="btn danger" disabled={busy || code.trim().toUpperCase() !== h.code}>Erase</button><button type="button" className="btn" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  );
}
