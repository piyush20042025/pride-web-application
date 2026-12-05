import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { Card, fmtDate, Modal, Pill, usePoll } from "../ui.jsx";
import { Personalised } from "./Personalised.jsx";
import { Responses } from "./Responses.jsx";

export function targeting(s) {
  const t = [];
  t.push(s.gender === "Any" ? "Any gender" : s.gender);
  t.push(s.age_bands.length ? `Age ${s.age_bands.join(", ")}` : "Any age");
  t.push(s.season === "Any" ? "Any season" : s.season);
  if (s.festival) t.push(s.festival.name);
  return t;
}

export default function Questionnaires() {
  const [tab, setTab] = useState("personal");
  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Questionnaires</h2>
          <p>Send questions on WhatsApp, either as sets the team builds or as sets built for each person from their age, gender, the season and festivals. Answers build each household's persona.</p>
        </div>
      </div>
      <div className="chips">
        {[["personal", "Personalised"], ["sets", "Team-built sets"], ["responses", "Responses"], ["bank", "Question bank"], ["festivals", "Festival calendar"]].map(([k, l]) => (
          <button key={k} className={`chip${tab === k ? " on" : ""}`} onClick={() => setTab(k)}>{l}</button>
        ))}
      </div>
      {tab === "personal" && <Personalised />}
      {tab === "sets" && <Sets />}
      {tab === "responses" && <Responses />}
      {tab === "bank" && <Bank />}
      {tab === "festivals" && <Festivals />}
    </main>
  );
}

function Sets() {
  const [sets, reload] = usePoll(() => api("/sets"), 10000);
  const [meta] = usePoll(() => api("/meta"), 0);
  const [checking, setChecking] = useState(null);
  const nav = useNavigate();
  return (
    <>
      <div className="row between">
        <span className="muted">Season now: <b>{meta?.season_now}</b></span>
        <button className="btn primary" onClick={() => nav("/questionnaires/sets/new")}>New question set</button>
      </div>
      <Card tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Question set</th><th>Who gets it</th><th className="num">Questions</th><th className="num">Gap</th><th>Status</th><th className="num">Sent</th><th></th></tr></thead>
          <tbody>
            {sets?.map((s) => (
              <tr key={s.id}>
                <td><b>{s.name}</b><div className="sub">{s.questions.map((q) => q.text).join(" · ")}</div></td>
                <td>
                  <div className="row" style={{ gap: 4 }}>{targeting(s).map((t) => <Pill key={t} status="tag">{t}</Pill>)}</div>
                  {s.needs_question && <div className="sub" style={{ marginTop: 4 }}>Only if they answered “{s.needs_answer}” to “{s.needs_question}”</div>}
                </td>
                <td className="num">{s.questions.length}</td>
                <td className="num">{s.gap_days} days</td>
                <td><Pill status={s.status}>{s.status === "active" ? "Active" : "Draft"}</Pill></td>
                <td className="num">{s.sent}<div className="sub">{s.completed} answered</div></td>
                <td><div className="row" style={{ justifyContent: "flex-end" }}>
                  <Link className="btn sm" to={`/questionnaires/sets/${s.id}`}>Edit</Link>
                  <button className="btn sm primary" onClick={() => setChecking(s)}>Send…</button>
                </div></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </Card>
      {checking && <SendModal set={checking} onClose={() => { setChecking(null); reload(); }} />}
    </>
  );
}

function SendModal({ set, onClose }) {
  const [preview] = usePoll(() => api(`/sets/${set.id}/preview`), 0, [set.id]);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  async function send() {
    setBusy(true);
    setResult(await api(`/sets/${set.id}/send`, { method: "POST" }));
    setBusy(false);
  }
  return (
    <Modal title={`Send “${set.name}”`} onClose={onClose}>
      {!preview ? <p>Checking who matches…</p> : result ? (
        <>
          <div className="notice">Sent to {result.sent} household{result.sent === 1 ? "" : "s"} on WhatsApp. Households in the middle of a booking get it when they finish.</div>
          <button className="btn primary" onClick={onClose}>Done</button>
        </>
      ) : (
        <>
          <p style={{ margin: 0 }}><b>{preview.eligible}</b> household{preview.eligible === 1 ? "" : "s"} match right now{preview.names.length ? `: ${preview.names.join(", ")}${preview.eligible > preview.names.length ? "…" : ""}` : "."}</p>
          {Object.keys(preview.skipped).length > 0 && (
            <div>
              <div className="small muted" style={{ marginBottom: 4 }}>Not sent to:</div>
              {Object.entries(preview.skipped).map(([why, n]) => <div key={why} className="small">{n} · {why}</div>)}
            </div>
          )}
          <p className="small muted" style={{ margin: 0 }}>The live service sends these as WhatsApp templates approved by Meta. Households can reply STOP to end them.</p>
          <div className="row">
            <button className="btn primary" disabled={!preview.eligible || busy} onClick={send}>Send to {preview.eligible}</button>
            <button className="btn" onClick={onClose}>Not now</button>
          </div>
        </>
      )}
    </Modal>
  );
}

export function suits(q) {
  const t = [];
  if (q.gender !== "Any") t.push(q.gender);
  if (q.age_bands.length) t.push(`Age ${q.age_bands.join(", ")}`);
  if (q.season !== "Any") t.push(q.season);
  if (q.festival) t.push(q.festival);
  return t.length ? t : ["Everyone"];
}

function Bank() {
  const [qs, reload] = usePoll(() => api("/questions"), 0);
  const [meta] = usePoll(() => api("/meta"), 0);
  const [fests] = usePoll(() => api("/festivals"), 0);
  const [text, setText] = useState("");
  const [opts, setOpts] = useState("");
  const [trait, setTrait] = useState("");
  const [gender, setGender] = useState("Any");
  const [ages, setAges] = useState([]);
  const [season, setSeason] = useState("Any");
  const [festival, setFestival] = useState("");
  const [section, setSection] = useState("General");
  const [tr, setTr] = useState({ Hindi: { text: "", options: "" }, Kannada: { text: "", options: "" }, Tamil: { text: "", options: "" } });
  const [error, setError] = useState("");
  async function add(e) {
    e.preventDefault();
    setError("");
    if (text.trim().length < 5 || opts.split("\n").filter((o) => o.trim()).length < 2) {
      setError("Write the question and at least two answer choices, one per line.");
      return;
    }
    try {
      await api("/questions", { method: "POST", body: {
        text, options: opts.split("\n"), trait, gender, age_bands: ages, season, festival_id: festival ? Number(festival) : null, section,
        translations: Object.fromEntries(Object.entries(tr).map(([l, v]) => [l, { text: v.text, options: v.options.split("\n") }])),
      } });
      setText(""); setOpts(""); setTrait(""); setGender("Any"); setAges([]); setSeason("Any"); setFestival(""); setSection("General");
      setTr({ Hindi: { text: "", options: "" }, Kannada: { text: "", options: "" }, Tamil: { text: "", options: "" } });
      reload();
    } catch (err) { setError(err.message); }
  }
  async function toggle(q) {
    await api(`/questions/${q.id}`, { method: "PUT", body: { ...q, active: !q.active } });
    reload();
  }
  return (
    <div className="grid g-side">
      <Card title="Question bank" tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Question</th><th>Theme</th><th>Suits</th><th>Languages</th><th className="num">Answers</th><th></th></tr></thead>
          <tbody>{qs?.map((q) => (
            <tr key={q.id} style={q.active ? {} : { opacity: 0.5 }}>
              <td>{q.text}<div className="sub">{q.options.join(" · ")}</div></td>
              <td><span className="row" style={{ gap: 3 }}>{suits(q).map((t) => <Pill key={t} status={t === "Everyone" ? "" : "tag"}>{t}</Pill>)}</span></td>
              <td><Pill status="tag">{q.section}</Pill></td>
              <td className="small">{["English", ...Object.keys(q.translations || {})].map((l) => l.slice(0, 2).toUpperCase()).join(" · ")}</td>
              <td className="num">{q.answers}</td>
              <td><button className="btn sm" onClick={() => toggle(q)}>{q.active ? "Pause" : "Use again"}</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      </Card>
      <Card title="Add a question">
        <form className="stack" onSubmit={add}>
          <label className="field"><span>Question</span><input id="q-text" value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. How often do you sell newspapers?" /></label>
          <label className="field"><span>Answer choices</span>
            <textarea id="q-opts" rows={4} value={opts} onChange={(e) => setOpts(e.target.value)} placeholder={"One per line, e.g.\nEvery month\nEvery few months\nNever"} />
            <span className="help">Households tap one. A Skip button is added automatically.</span>
          </label>
          <label className="field"><span>Persona trait</span><input id="q-trait" value={trait} onChange={(e) => setTrait(e.target.value)} placeholder="e.g. Sells newspapers" />
            <span className="help">The answer is saved on the household's persona under this name.</span></label>
          <label className="field"><span>Theme</span>
            <select id="q-section" value={section} onChange={(e) => setSection(e.target.value)}>{meta?.sections.map((x) => <option key={x}>{x}</option>)}</select>
            <span className="help">Campaigns take questions from different themes so each sequence covers several topics.</span></label>
          <div className="field"><span>Who it suits</span>
            <div className="grid g2" style={{ gap: 8 }}>
              <select id="q-gender" value={gender} onChange={(e) => setGender(e.target.value)} aria-label="Gender"><option value="Any">Any gender</option>{meta?.genders.map((g) => <option key={g}>{g}</option>)}</select>
              <select id="q-season" value={season} onChange={(e) => setSeason(e.target.value)} aria-label="Season"><option value="Any">Any season</option>{meta?.seasons.map((x) => <option key={x}>{x}</option>)}</select>
            </div>
            <select id="q-fest" value={festival} onChange={(e) => setFestival(e.target.value)} aria-label="Festival"><option value="">No festival</option>{fests?.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
            <div className="chips">{meta?.age_bands.map((b) => (
              <button type="button" key={b} className={`chip${ages.includes(b) ? " on" : ""}`} onClick={() => setAges(ages.includes(b) ? ages.filter((x) => x !== b) : [...ages, b])}>{b}</button>
            ))}</div>
            <span className="help">Personalised sets only give a question to people it suits, and festival questions only during the festival.</span>
          </div>
          {error && <div className="error">{error}</div>}
          <details className="field">
            <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 13 }}>Translations (Hindi, Kannada, Tamil)</summary>
            <div className="stack" style={{ marginTop: 8 }}>
              {Object.keys(tr).map((l) => (
                <div key={l} className="stack" style={{ gap: 4 }}>
                  <b className="small">{l}</b>
                  <input id={`tr-${l}`} placeholder={`Question in ${l}`} value={tr[l].text} onChange={(e) => setTr({ ...tr, [l]: { ...tr[l], text: e.target.value } })} />
                  <textarea id={`tro-${l}`} rows={3} placeholder="Answer choices, one per line, in the same order" value={tr[l].options} onChange={(e) => setTr({ ...tr, [l]: { ...tr[l], options: e.target.value } })} />
                </div>
              ))}
              <span className="help">Households see the question in their language. Answers are stored in English so results add up across languages. A question is sent only in languages it has been translated into (and English). Fill in the question and every choice, or leave a language empty.</span>
            </div>
          </details>
          <button className="btn primary">Add question</button>
        </form>
      </Card>
    </div>
  );
}

function Festivals() {
  const [rows, reload] = usePoll(() => api("/festivals"), 0);
  const [name, setName] = useState("");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [error, setError] = useState("");
  async function add(e) {
    e.preventDefault();
    setError("");
    try { await api("/festivals", { method: "POST", body: { name, starts_on: a, ends_on: b || a } }); setName(""); setA(""); setB(""); reload(); }
    catch (err) { setError(err.message); }
  }
  async function del(id) {
    setError("");
    try { await api(`/festivals/${id}`, { method: "DELETE" }); reload(); } catch (err) { setError(err.message); }
  }
  return (
    <div className="grid g-side">
      <Card title="Festival calendar" extra={<span className="small muted">A festival set goes out only between these dates</span>} tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Festival or event</th><th>From</th><th>To</th><th></th></tr></thead>
          <tbody>{rows?.map((f) => (
            <tr key={f.id}><td><b>{f.name}</b> {f.on_now && <Pill status="ok">On now</Pill>}</td><td>{fmtDate(f.starts_on)}</td><td>{fmtDate(f.ends_on)}</td>
              <td style={{ textAlign: "right" }}><button className="btn sm danger" onClick={() => del(f.id)}>Remove</button></td></tr>
          ))}</tbody>
        </table></div>
        <p className="small muted" style={{ padding: "0 16px" }}>Sample dates. Check them against the year's calendar before use.</p>
      </Card>
      <Card title="Add a festival or event">
        <form className="stack" onSubmit={add}>
          <label className="field"><span>Name</span><input id="f-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Ugadi" /></label>
          <div className="grid g2" style={{ gap: 10 }}>
            <label className="field"><span>From</span><input id="f-from" type="date" value={a} onChange={(e) => setA(e.target.value)} /></label>
            <label className="field"><span>To</span><input id="f-to" type="date" value={b} onChange={(e) => setB(e.target.value)} /></label>
          </div>
          {error && <div className="error">{error}</div>}
          <button className="btn primary" disabled={!name || !a}>Add to calendar</button>
        </form>
      </Card>
    </div>
  );
}
