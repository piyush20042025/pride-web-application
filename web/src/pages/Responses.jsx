import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { Card, fmtWhen, Pill, usePoll } from "../ui.jsx";

const COLORS = ["var(--c1)", "var(--c3)", "var(--c2)", "var(--c4)", "var(--c5)", "var(--c6)"];

/** Answers from households, per question, split by gender and age band. */
export function Responses() {
  const [f, setF] = useState({ question_id: "", gender: "", age_band: "", season: "", kind: "" });
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const [data] = usePoll(() => api(`/responses?${qs}`), 15000, [qs]);
  const [bank] = usePoll(() => api("/questions"), 0);
  const [meta] = usePoll(() => api("/meta"), 0);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));

  return (
    <>
      <div className="toolbar">
        <select id="r-q" value={f.question_id} onChange={set("question_id")} style={{ maxWidth: 360 }}>
          <option value="">All questions</option>{bank?.map((q) => <option key={q.id} value={q.id}>{q.text}</option>)}
        </select>
        <select id="r-g" value={f.gender} onChange={set("gender")}><option value="">Any gender</option>{meta?.genders.map((g) => <option key={g}>{g}</option>)}</select>
        <select id="r-a" value={f.age_band} onChange={set("age_band")}><option value="">Any age</option>{meta?.age_bands.map((b) => <option key={b}>{b}</option>)}</select>
        <select id="r-s" value={f.season} onChange={set("season")}><option value="">Any season</option>{meta?.seasons.map((s) => <option key={s}>{s}</option>)}</select>
        <select id="r-k" value={f.kind} onChange={set("kind")}><option value="">All sets</option><option value="fixed">Team-built sets</option><option value="personal">Personal sets</option></select>
        {data && <span className="small muted">{data.total} answers from {data.households} households</span>}
      </div>
      {!data ? <div className="empty">Loading…</div> : !data.questions.length ? <Card><div className="empty">No answers match.</div></Card> : (
        <div className="grid g2">
          {data.questions.map((q) => <QuestionResult key={q.id} q={q} />)}
        </div>
      )}
      <Card title="Latest answers" tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Household</th><th>Persona</th><th>Question</th><th>Answer</th><th>Set</th><th>When</th></tr></thead>
          <tbody>{data?.answers.slice(0, 60).map((a, i) => (
            <tr key={i}>
              <td><Link to={`/households/${a.household.id}`}>{a.household.name}</Link></td>
              <td className="small">{[a.household.age_band, a.household.gender].filter(Boolean).join(" · ")}</td>
              <td className="small">{a.question}</td>
              <td><b>{a.answer}</b></td>
              <td className="small">{a.kind === "personal" ? <Pill status="tag">Personal</Pill> : a.set}</td>
              <td className="small muted">{fmtWhen(a.at)} · {a.season}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </Card>
    </>
  );
}

function QuestionResult({ q }) {
  const [split, setSplit] = useState("by_gender");
  const opts = q.options.filter((o) => q.counts[o]).concat(Object.keys(q.counts).filter((o) => !q.options.includes(o)));
  const max = Math.max(1, ...Object.values(q.counts));
  const groups = Object.entries(q[split]);
  return (
    <Card title={q.text} extra={<span className="small muted">{q.total} answers</span>}>
      <div className="bars">
        {opts.map((o, i) => (
          <div className="bar" key={o}>
            <span>{o}</span>
            <span className="track"><span className="fill" style={{ width: `${(100 * q.counts[o]) / max}%`, background: COLORS[i % 6] }} /></span>
            <span className="v">{q.counts[o]} · {Math.round((100 * q.counts[o]) / q.total)}%</span>
          </div>
        ))}
      </div>
      <div className="row between" style={{ marginTop: 14 }}>
        <span className="small muted">Split by</span>
        <div className="chips">
          <button className={`chip${split === "by_gender" ? " on" : ""}`} onClick={() => setSplit("by_gender")}>Gender</button>
          <button className={`chip${split === "by_age" ? " on" : ""}`} onClick={() => setSplit("by_age")}>Age band</button>
        </div>
      </div>
      <div className="stack" style={{ gap: 6, marginTop: 8 }}>
        {groups.map(([g, counts]) => {
          const n = Object.values(counts).reduce((a, b) => a + b, 0);
          return (
            <div key={g} className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
              <span className="small" style={{ width: 110, flex: "none" }}>{g} <span className="muted">({n})</span></span>
              <span className="stackbar" title={opts.map((o) => `${o}: ${counts[o] || 0}`).join(", ")}>
                {opts.map((o, i) => counts[o] ? <span key={o} style={{ width: `${(100 * counts[o]) / n}%`, background: COLORS[i % 6] }} /> : null)}
              </span>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
