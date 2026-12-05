import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { ago, Card, Pill, usePoll } from "../ui.jsx";

/**
 * Builds a set for each household from its persona (age, gender) and the time of year
 * (season, festival), using questions from the bank that suit them and that they haven't
 * been asked yet. Used on the Questionnaires page for everyone, and on a household's page
 * for one person.
 */
export function PersonalPanel({ householdId, onSent }) {
  const [gap, setGap] = useState(14);
  const [maxQ, setMaxQ] = useState(3);
  const [preview, reload] = usePoll(
    () => api(`/personal/preview?gap_days=${gap || 1}&max_q=${maxQ}${householdId ? `&household_id=${householdId}` : ""}`),
    0, [gap, maxQ, householdId]);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  async function send() {
    setBusy(true);
    const r = await api("/personal/send", { method: "POST", body: { gap_days: gap || 1, max_q: maxQ, household_ids: householdId ? [householdId] : [] } });
    setResult(r);
    setBusy(false);
    reload();
    onSent?.(r);
  }

  return (
    <div className="stack">
      <div className="row" style={{ gap: 16, alignItems: "flex-end" }}>
        <label className="field" style={{ width: 210 }}><span>Gap after last set (days)</span>
          <input id="p-gap" type="number" min="1" value={gap} onChange={(e) => setGap(Number(e.target.value))} />
        </label>
        <label className="field" style={{ width: 170 }}><span>Questions per person</span>
          <select id="p-max" value={maxQ} onChange={(e) => setMaxQ(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select>
        </label>
        {preview && (
          <div className="small" style={{ paddingBottom: 8 }}>
            Now: <Pill status="tag">{preview.season}</Pill> {preview.festival ? <Pill status="tag">{preview.festival}</Pill> : <span className="muted">no festival on</span>}
          </div>
        )}
      </div>
      {result && <div className="notice">Sent to {result.sent} household{result.sent === 1 ? "" : "s"} on WhatsApp. Their answers appear under Responses.</div>}
      {!preview ? <div className="empty">Working out who gets what…</div> : (
        <>
          {preview.rows.length ? (
            <div className="table-wrap"><table>
              <thead><tr><th>Household</th><th>Persona</th><th>Questions chosen for them</th></tr></thead>
              <tbody>{preview.rows.map((r) => (
                <tr key={r.household.id}>
                  <td><Link to={`/households/${r.household.id}`}><b>{r.household.name}</b></Link><div className="sub">{r.household.code} · {r.household.zone}</div></td>
                  <td className="small">{[r.household.age_band, r.household.gender].filter(Boolean).join(" · ") || <span className="muted">Not given</span>}</td>
                  <td><div className="stack" style={{ gap: 6 }}>{r.questions.map((q) => (
                    <div key={q.id}>{q.text} <span className="row" style={{ gap: 3, display: "inline-flex" }}>{q.why.map((w) => <Pill key={w} status={w === "Everyone" ? "" : "tag"}>{w}</Pill>)}</span></div>
                  ))}</div></td>
                </tr>
              ))}</tbody>
            </table></div>
          ) : <div className="empty">{householdId ? "Nothing to send to this person right now." : "Nobody is due a set right now."}</div>}
          {Object.keys(preview.skipped).length > 0 && (
            <div className="small muted">Not now: {Object.entries(preview.skipped).map(([why, n]) => `${n} ${why}`).join(" · ")}</div>
          )}
          <div className="row">
            <button className="btn primary" disabled={!preview.eligible || busy} onClick={send}>
              Send to {preview.eligible} household{preview.eligible === 1 ? "" : "s"}
            </button>
            <span className="small muted">Each person gets only their own questions, as a WhatsApp template.</span>
          </div>
        </>
      )}
    </div>
  );
}

export function Personalised() {
  const [history, reload] = usePoll(() => api("/personal/history"), 10000);
  return (
    <>
      <Card title="Build a set for each person" extra={<span className="small muted">From age, gender, season and festival</span>}>
        <PersonalPanel onSent={reload} />
      </Card>
      <Card title="Personal sets sent" tight>
        {history?.length ? (
          <div className="table-wrap"><table>
            <thead><tr><th>Household</th><th>Questions</th><th>Sent</th><th>Status</th></tr></thead>
            <tbody>{history.map((h, i) => (
              <tr key={i}>
                <td><Link to={`/households/${h.household.id}`}>{h.household.name}</Link><div className="sub">{[h.household.age_band, h.household.gender].filter(Boolean).join(" · ")}</div></td>
                <td className="small">{h.questions.join(" · ")}</td>
                <td className="small muted">{ago(h.sent_at)}</td>
                <td><Pill status={h.status === "completed" ? "ok" : "warn"}>{h.status === "completed" ? `Answered ${h.answers}` : "Waiting"}</Pill></td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : <div className="empty">None sent yet.</div>}
      </Card>
    </>
  );
}
