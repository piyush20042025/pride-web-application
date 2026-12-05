import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Card, fmtDate, fmtWhen, Modal, Pill, usePoll } from "../ui.jsx";

const STATUS = { draft: ["draft", "Draft"], planned: ["warn", "Planned"], launched: ["ok", "Launched"] };

/** Campaigns: a name, a season and a festival or event; each person gets their own question sequence. */
export function Campaigns() {
  const [rows, reload] = usePoll(() => api("/campaigns"), 15000);
  const [creating, setCreating] = useState(false);
  const nav = useNavigate();
  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Campaigns</h2>
          <p>Pick a season and a festival or event. Each household gets its own question sequence, chosen from the question bank for their age and gender.</p>
        </div>
        <button className="btn primary" onClick={() => setCreating(true)}>New campaign</button>
      </div>
      <Card tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Campaign</th><th>Season and event</th><th>Dates</th><th className="num">People</th><th className="num">Different sequences</th><th className="num">Answers</th><th>Status</th></tr></thead>
          <tbody>{rows?.map((c) => (
            <tr key={c.id} className="click" onClick={() => nav(`/campaigns/${c.id}`)}>
              <td><b>{c.name}</b><div className="sub">By {c.created_by} · {fmtDate(c.created_at)}</div></td>
              <td><span className="row" style={{ gap: 4 }}><Pill status="tag">{c.season}</Pill>{c.festival && <Pill status="tag">{c.festival}</Pill>}</span></td>
              <td className="small">{fmtDate(c.starts_on)} to {fmtDate(c.ends_on)}</td>
              <td className="num">{c.people}</td>
              <td className="num">{c.distinct_sequences}</td>
              <td className="num">{c.answers}<div className="sub">{c.completed} finished</div></td>
              <td><Pill status={STATUS[c.status][0]}>{STATUS[c.status][1]}</Pill></td>
            </tr>
          ))}</tbody>
        </table></div>
        {rows && !rows.length && <div className="empty">No campaigns yet. Create the first one.</div>}
      </Card>
      {creating && <CampaignForm onClose={() => setCreating(false)} onSaved={(c) => { setCreating(false); reload(); nav(`/campaigns/${c.id}`); }} />}
    </main>
  );
}

function CampaignForm({ campaign, onClose, onSaved }) {
  const [meta] = usePoll(() => api("/meta"), 0);
  const [fests, reloadFests] = usePoll(() => api("/festivals"), 0);
  const [f, setF] = useState(campaign ? {
    name: campaign.name, season: campaign.season, festival_id: campaign.festival_id || "", starts_on: campaign.starts_on,
    ends_on: campaign.ends_on, max_questions: campaign.max_questions, gap_days: campaign.gap_days,
  } : { name: "", season: meta?.season_now || "Post-monsoon", festival_id: "", starts_on: "", ends_on: "", max_questions: 4, gap_days: 7 });
  const [ev, setEv] = useState(null); // new festival or event
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));

  function pickFestival(id) {
    const fest = fests?.find((x) => String(x.id) === String(id));
    setF((x) => ({ ...x, festival_id: id, starts_on: x.starts_on || fest?.starts_on || "", ends_on: x.ends_on || fest?.ends_on || "" }));
  }
  async function addEvent() {
    setError("");
    try {
      const list = await api("/festivals", { method: "POST", body: ev });
      reloadFests();
      const made = list.find((x) => x.name === ev.name.trim() && x.starts_on === ev.starts_on);
      if (made) setF((x) => ({ ...x, festival_id: made.id, starts_on: made.starts_on, ends_on: made.ends_on }));
      setEv(null);
    } catch (e) { setError(e.message); }
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      const body = { ...f, festival_id: f.festival_id ? Number(f.festival_id) : null, max_questions: Number(f.max_questions), gap_days: Number(f.gap_days) };
      const c = await api(campaign ? `/campaigns/${campaign.id}` : "/campaigns", { method: campaign ? "PUT" : "POST", body });
      onSaved(c);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  return (
    <Modal title={campaign ? "Change campaign" : "New campaign"} onClose={onClose}>
      <label className="field"><span>Campaign name</span><input id="c-name" value={f.name} onChange={set("name")} placeholder="e.g. Diwali 2026" /></label>
      <div className="grid g2" style={{ gap: 10 }}>
        <label className="field"><span>Season</span>
          <select id="c-season" value={f.season} onChange={set("season")}><option>Any</option>{meta?.seasons.map((s) => <option key={s}>{s}</option>)}</select>
        </label>
        <label className="field"><span>Festival or event</span>
          <select id="c-fest" value={f.festival_id} onChange={(e) => e.target.value === "__new" ? setEv({ name: "", starts_on: "", ends_on: "" }) : pickFestival(e.target.value)}>
            <option value="">None</option>
            {fests?.map((x) => <option key={x.id} value={x.id}>{x.name} ({fmtDate(x.starts_on)})</option>)}
            <option value="__new">+ New festival or event…</option>
          </select>
        </label>
      </div>
      {ev && (
        <div className="notice stack" style={{ gap: 8 }}>
          <b>New festival or event</b>
          <input id="ev-name" placeholder="e.g. Ugadi, or Ward clean-up day" value={ev.name} onChange={(e) => setEv({ ...ev, name: e.target.value })} />
          <div className="grid g2" style={{ gap: 8 }}>
            <input id="ev-from" type="date" value={ev.starts_on} onChange={(e) => setEv({ ...ev, starts_on: e.target.value })} aria-label="From" />
            <input id="ev-to" type="date" value={ev.ends_on} onChange={(e) => setEv({ ...ev, ends_on: e.target.value })} aria-label="To" />
          </div>
          <div className="row"><button className="btn primary sm" disabled={!ev.name || !ev.starts_on} onClick={addEvent}>Add to calendar</button><button className="btn sm" onClick={() => setEv(null)}>Cancel</button></div>
        </div>
      )}
      <div className="grid g2" style={{ gap: 10 }}>
        <label className="field"><span>Starts</span><input id="c-from" type="date" value={f.starts_on} onChange={set("starts_on")} /></label>
        <label className="field"><span>Ends</span><input id="c-to" type="date" value={f.ends_on} onChange={set("ends_on")} /></label>
        <label className="field"><span>Questions per person</span>
          <select id="c-max" value={f.max_questions} onChange={set("max_questions")}>{[2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}</select>
        </label>
        <label className="field"><span>Gap after a person's last set (days)</span><input id="c-gap" type="number" min="0" value={f.gap_days} onChange={set("gap_days")} /></label>
      </div>
      <p className="small muted" style={{ margin: 0 }}>Saving builds each person's plan straight away. Nothing is sent until you launch.</p>
      {error && <div className="error">{error}</div>}
      <div className="row">
        <button className="btn primary" disabled={busy || !f.name || !f.starts_on || !f.ends_on} onClick={save}>{busy ? "Building plans…" : campaign ? "Save and rebuild plans" : "Create and build plans"}</button>
        <button className="btn" onClick={onClose}>Cancel</button>
      </div>
    </Modal>
  );
}

export function CampaignDetail() {
  const { id } = useParams();
  const [c, , err] = usePoll(() => api(`/campaigns/${id}`), 10000, [id]);
  const [data, setData] = useState(null);
  const [view, setView] = useState("people");
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");
  const camp = data && String(data.id) === id ? data : c;
  if (!camp) return <main className="page"><div className="empty">{err || "Loading…"}</div></main>;
  const draft = camp.status !== "launched";

  async function act(path, method = "POST") {
    setError("");
    try { setData(await api(path, { method })); } catch (e) { setError(e.message); }
  }
  const people = camp.plan.filter((p) => !q || `${p.household.name} ${p.household.age_band} ${p.household.gender}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <p className="small"><Link to="/campaigns">Campaigns</Link> /</p>
          <h2 className="row">{camp.name} <Pill status={STATUS[camp.status][0]}>{STATUS[camp.status][1]}</Pill></h2>
          <p className="row" style={{ gap: 6 }}>
            <Pill status="tag">{camp.season}</Pill>{camp.festival && <Pill status="tag">{camp.festival}</Pill>}
            <span>{fmtDate(camp.starts_on)} to {fmtDate(camp.ends_on)} · up to {camp.max_questions} questions each</span>
          </p>
        </div>
        <div className="row">
          {draft && <button className="btn" onClick={() => setEditing(true)}>Change</button>}
          {draft && <button className="btn" onClick={() => act(`/campaigns/${camp.id}/plan`)}>Rebuild plans</button>}
          {draft && <button className="btn primary" disabled={!camp.people} onClick={() => setConfirming(true)}>Launch to {camp.people}</button>}
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="grid g4">
        <div className="card kpi"><span className="label">People</span><span className="value">{camp.people}</span><span className="sub">with their own plan</span></div>
        <div className="card kpi"><span className="label">Different sequences</span><span className="value">{camp.distinct_sequences}</span><span className="sub">chosen from age and gender</span></div>
        <div className="card kpi"><span className="label">Answers</span><span className="value">{camp.answers}</span><span className="sub">{camp.completed} {camp.completed === 1 ? "person" : "people"} finished</span></div>
        <div className="card kpi"><span className="label">Left out</span><span className="value">{Object.values(camp.skipped || {}).reduce((a, b) => a + b, 0)}</span>
          <span className="sub">{Object.entries(camp.skipped || {}).map(([w, n]) => `${w[0].toUpperCase()}${w.slice(1)}: ${n}`).join(" · ") || (draft ? "Nobody" : "")}</span></div>
      </div>
      <div className="row between">
        <div className="chips">
          <button className={`chip${view === "people" ? " on" : ""}`} onClick={() => setView("people")}>By person</button>
          <button className={`chip${view === "questions" ? " on" : ""}`} onClick={() => setView("questions")}>By question</button>
        </div>
        {view === "people" && <input id="cp-search" type="search" placeholder="Name, age, gender" value={q} onChange={(e) => setQ(e.target.value)} />}
      </div>
      {view === "people" ? (
        <Card tight>
          <div className="table-wrap"><table>
            <thead><tr><th style={{ width: 220 }}>Person</th><th>Questions, in order</th><th style={{ width: 130 }}>Status</th></tr></thead>
            <tbody>{people.map((p) => (
              <tr key={p.set_id}>
                <td><Link to={`/households/${p.household.id}`}><b>{p.household.name}</b></Link>
                  <div className="sub">{[p.household.age_band, p.household.gender, p.language].filter(Boolean).join(" · ")}</div>
                  {draft && <button className="btn sm danger" style={{ marginTop: 6 }} onClick={() => window.confirm(`Leave ${p.household.name} out of this campaign? Rebuild plans brings everyone back.`) && act(`/campaigns/${camp.id}/people/${p.set_id}`, "DELETE")}>Leave out</button>}
                </td>
                <td><ol className="seq">{p.questions.map((x) => (
                  <li key={x.id}>
                    <span>{x.text}</span>{" "}
                    <span className="row" style={{ gap: 3, display: "inline-flex" }}>{x.why.map((w) => <Pill key={w} status={w === "Everyone" ? "" : "tag"}>{w}</Pill>)}</span>
                    {x.answer && <div className="sub">Answered: <b>{x.answer}</b></div>}
                    {draft && (
                      <span className="seq-actions">
                        <button className="linkbtn" onClick={() => act(`/campaigns/${camp.id}/people/${p.set_id}/questions/${x.id}/swap`)}>Swap</button>
                        <button className="linkbtn danger" onClick={() => act(`/campaigns/${camp.id}/people/${p.set_id}/questions/${x.id}`, "DELETE")}>Remove</button>
                      </span>
                    )}
                  </li>
                ))}</ol></td>
                <td><Pill status={p.status === "completed" ? "ok" : p.status === "planned" ? "" : "warn"}>{{ planned: "Planned", queued: "Queued", asking: "Answering", completed: "Finished" }[p.status] || p.status}</Pill>
                  {p.sent_at && <div className="sub">Sent {fmtWhen(p.sent_at)}</div>}</td>
              </tr>
            ))}</tbody>
          </table></div>
          {!people.length && <div className="empty">Nobody in this campaign yet. Add questions tagged for this season or event to the question bank, then rebuild.</div>}
        </Card>
      ) : (
        <Card tight>
          <div className="table-wrap"><table>
            <thead><tr><th>Question</th><th>Theme</th><th className="num">Sent to</th><th>Answers so far</th></tr></thead>
            <tbody>{camp.by_question.map((r) => (
              <tr key={r.question_id}><td>{r.text}</td><td><Pill status="tag">{r.section}</Pill></td><td className="num">{r.people} {r.people === 1 ? "person" : "people"}</td>
                <td className="small">{Object.entries(r.answers).map(([a, n]) => `${a}: ${n}`).join(" · ") || <span className="muted">None yet</span>}</td></tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}
      {draft && camp.left_out?.length > 0 && (
        <Card tight>
          <details>
            <summary style={{ cursor: "pointer", padding: "12px 16px" }}><b>Left out ({camp.left_out.length})</b> <span className="small muted">Who isn't in this campaign, and why. Rebuild plans to bring back people you left out.</span></summary>
            <div className="table-wrap"><table>
              <thead><tr><th>Person</th><th>Why</th></tr></thead>
              <tbody>{camp.left_out.map((x) => (
                <tr key={x.household.id}>
                  <td><Link to={`/households/${x.household.id}`}>{x.household.name || x.household.code}</Link>
                    <div className="sub">{[x.household.age_band, x.household.gender].filter(Boolean).join(" · ")}</div></td>
                  <td className="small">{x.reason[0].toUpperCase() + x.reason.slice(1)}</td>
                </tr>
              ))}</tbody>
            </table></div>
          </details>
        </Card>
      )}
      {editing && <CampaignForm campaign={camp} onClose={() => setEditing(false)} onSaved={(x) => { setEditing(false); setData(x); }} />}
      {confirming && (
        <Modal title={`Launch “${camp.name}”`} onClose={() => setConfirming(false)}>
          <p style={{ margin: 0 }}>Each of the {camp.people} people gets their own questions on WhatsApp, in their language, one after another. This can't be undone.</p>
          <div className="row">
            <button className="btn primary" onClick={async () => { await act(`/campaigns/${camp.id}/launch`); setConfirming(false); }}>Launch</button>
            <button className="btn" onClick={() => setConfirming(false)}>Not yet</button>
          </div>
        </Modal>
      )}
    </main>
  );
}
