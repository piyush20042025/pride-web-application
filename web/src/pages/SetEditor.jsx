import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Card, usePoll } from "../ui.jsx";

const EMPTY = { name: "", gender: "Any", age_bands: [], season: "Any", festival_id: null, needs_question_id: null, needs_answer: "", gap_days: 14, status: "draft", question_ids: [] };

export default function SetEditor() {
  const { id } = useParams();
  const isNew = id === "new";
  const nav = useNavigate();
  const [meta] = usePoll(() => api("/meta"), 0);
  const [bank] = usePoll(() => api("/questions"), 0);
  const [fests] = usePoll(() => api("/festivals"), 0);
  const [form, setForm] = useState(isNew ? EMPTY : null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isNew) return;
    api("/sets").then((all) => {
      const s = all.find((x) => String(x.id) === id);
      if (s) setForm({ ...EMPTY, ...s, question_ids: s.questions.map((q) => q.id) });
    });
  }, [id, isNew]);

  if (!form || !meta || !bank) return <main className="page"><div className="empty">Loading…</div></main>;
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const toggle = (k, v) => set(k, form[k].includes(v) ? form[k].filter((x) => x !== v) : [...form[k], v]);
  const move = (i, d) => {
    const ids = [...form.question_ids];
    [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
    set("question_ids", ids);
  };
  const needsQ = bank.find((q) => q.id === Number(form.needs_question_id));

  async function save(status) {
    setError("");
    try {
      const body = { ...form, status, festival_id: form.festival_id ? Number(form.festival_id) : null,
        needs_question_id: form.needs_question_id ? Number(form.needs_question_id) : null, gap_days: Number(form.gap_days) };
      await api(isNew ? "/sets" : `/sets/${id}`, { method: isNew ? "POST" : "PUT", body });
      nav("/questionnaires");
    } catch (e) { setError(e.message); }
  }

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <p className="small"><Link to="/questionnaires">Questionnaires</Link> /</p>
          <h2>{isNew ? "New question set" : form.name}</h2>
        </div>
      </div>
      <div className="grid g2">
        <Card title="Who gets it">
          <div className="stack">
            <label className="field"><span>Name</span><input id="set-name" value={form.name} onChange={(e) => set("name", e.target.value)} placeholder="e.g. Ugadi clear-out" /></label>
            <label className="field"><span>Gender</span>
              <select id="set-gender" value={form.gender} onChange={(e) => set("gender", e.target.value)}>
                <option>Any</option>{meta.genders.map((g) => <option key={g}>{g}</option>)}
              </select></label>
            <div className="field"><span>Age</span>
              <div className="chips">{meta.age_bands.map((b) => (
                <button type="button" key={b} className={`chip${form.age_bands.includes(b) ? " on" : ""}`} onClick={() => toggle("age_bands", b)}>{b}</button>
              ))}</div>
              <span className="help">{form.age_bands.length ? "Only these age bands." : "No band chosen: every age."}</span>
            </div>
            <label className="field"><span>Season</span>
              <select id="set-season" value={form.season} onChange={(e) => set("season", e.target.value)}>
                <option>Any</option>{meta.seasons.map((s) => <option key={s}>{s}</option>)}
              </select><span className="help">Season now: {meta.season_now}. Worked out from the send date.</span></label>
            <label className="field"><span>Festival or event</span>
              <select id="set-festival" value={form.festival_id || ""} onChange={(e) => set("festival_id", e.target.value || null)}>
                <option value="">None</option>{fests?.map((f) => <option key={f.id} value={f.id}>{f.name}{f.on_now ? " (on now)" : ""}</option>)}
              </select><span className="help">Sent only during the festival's dates in the calendar.</span></label>
            <div className="field"><span>Follows an earlier answer</span>
              <div className="grid g2" style={{ gap: 8 }}>
                <select id="set-needs-q" value={form.needs_question_id || ""} onChange={(e) => { set("needs_question_id", e.target.value || null); set("needs_answer", ""); }}>
                  <option value="">No, anyone matching</option>
                  {bank.map((q) => <option key={q.id} value={q.id}>{q.text}</option>)}
                </select>
                <select id="set-needs-a" value={form.needs_answer} disabled={!needsQ} onChange={(e) => set("needs_answer", e.target.value)}>
                  <option value="">Choose the answer</option>
                  {needsQ?.options.map((o) => <option key={o}>{o}</option>)}
                </select>
              </div>
              <span className="help">Use this to ask a follow-up only of people who gave a particular answer.</span>
            </div>
            <label className="field"><span>Gap after the last set (days)</span>
              <input id="set-gap" type="number" min="1" value={form.gap_days} onChange={(e) => set("gap_days", e.target.value)} />
              <span className="help">A household gets this set only if its last set was at least this many days ago.</span></label>
          </div>
        </Card>
        <Card title="Questions" extra={<span className="small muted">{form.question_ids.length} chosen, in this order</span>}>
          <div className="stack">
            {form.question_ids.map((qid, i) => {
              const q = bank.find((x) => x.id === qid);
              return (
                <div className="msg row between" key={qid}>
                  <span style={{ flex: 1, minWidth: 0 }}><b>Q{i + 1}.</b> {q?.text}<br /><span className="small muted">{q?.options.join(" · ")}</span></span>
                  <span className="row" style={{ gap: 4 }}>
                    <button className="btn sm" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up">{"↑"}</button>
                    <button className="btn sm" disabled={i === form.question_ids.length - 1} onClick={() => move(i, 1)} aria-label="Move down">{"↓"}</button>
                    <button className="btn sm danger" onClick={() => toggle("question_ids", qid)}>Remove</button>
                  </span>
                </div>
              );
            })}
            <div className="field"><span>Add from the question bank</span>
              <select id="set-add-q" value="" onChange={(e) => e.target.value && toggle("question_ids", Number(e.target.value))}>
                <option value="">Choose a question…</option>
                {bank.filter((q) => !form.question_ids.includes(q.id)).map((q) => <option key={q.id} value={q.id}>{q.text}</option>)}
              </select>
              <span className="help">Keep sets short: two or three questions.</span>
            </div>
          </div>
        </Card>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="row">
        <button className="btn primary" onClick={() => save("active")}>Save as active</button>
        <button className="btn" onClick={() => save("draft")}>Save as draft</button>
        <Link className="btn" to="/questionnaires">Cancel</Link>
      </div>
    </main>
  );
}
