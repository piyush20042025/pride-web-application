import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { ago, Card, fmtWhen, Pill, usePoll } from "../ui.jsx";

const STATUS = { open: ["new", "Waiting for reply"], answered: ["ok", "Answered"], closed: ["cancelled", "Closed"] };

/** Questions households ask on WhatsApp, answered by the central team. */
export default function Queries() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "open";
  const [list, reload] = usePoll(() => api(`/queries?status=${status}`), 8000, [status]);
  const [sel, setSel] = useState(null);
  const rows = list?.rows || [];
  const active = sel && rows.some((q) => q.id === sel) ? sel : rows[0]?.id;

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Queries</h2>
          <p>Questions households ask on WhatsApp. Your reply goes straight back to them on WhatsApp.</p>
        </div>
      </div>
      <div className="chips">
        {[["open", "Waiting for reply"], ["answered", "Answered"], ["closed", "Closed"], ["all", "All"]].map(([k, l]) => (
          <button key={k} className={`chip${status === k ? " on" : ""}`} onClick={() => { setParams(k === "open" ? {} : { status: k }); setSel(null); }}>
            {l}{list && k !== "all" ? ` (${list.counts[k]})` : ""}
          </button>
        ))}
      </div>
      <div className="grid" style={{ gridTemplateColumns: "minmax(0,1fr) minmax(0,1.4fr)", alignItems: "start" }}>
        <Card tight>
          {rows.length ? rows.map((q) => (
            <button key={q.id} className={`qrow${q.id === active ? " on" : ""}`} onClick={() => { setSel(q.id); if (window.innerWidth < 1000) setTimeout(() => document.getElementById("query-detail")?.scrollIntoView({ behavior: "smooth" }), 50); }}>
              <span className="row between" style={{ width: "100%" }}>
                <b>{q.household.name}</b><span className="small muted">{ago(q.created_at)}</span>
              </span>
              <span className="qtext">{q.text}</span>
              <span className="row" style={{ gap: 4 }}>
                <Pill status={STATUS[q.status][0]}>{STATUS[q.status][1]}</Pill>
                <Pill status="tag">{q.topic}</Pill>
                <span className="small muted">{q.code}</span>
              </span>
            </button>
          )) : <div className="empty">{list ? "Nothing here. All caught up." : "Loading…"}</div>}
        </Card>
        <div id="query-detail">{active ? <QueryDetail id={active} onChange={reload} /> : <Card><div className="empty">Choose a question.</div></Card>}</div>
      </div>
    </main>
  );
}

function QueryDetail({ id, onChange }) {
  const [q, reload] = usePoll(() => api(`/queries/${id}`), 8000, [id]);
  const [faqs] = usePoll(() => api("/faqs"), 0);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { setText(""); setError(""); }, [id]);
  if (!q) return <Card><div className="empty">Loading…</div></Card>;

  async function send(close) {
    setBusy(true);
    setError("");
    try {
      await api(`/queries/${id}/reply`, { method: "POST", body: { text, close } });
      setText("");
      reload();
      onChange();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function closeIt() {
    await api(`/queries/${id}/close`, { method: "POST" });
    reload();
    onChange();
  }

  return (
    <Card title={`${q.code} · ${q.topic}`} extra={<Pill status={STATUS[q.status][0]}>{STATUS[q.status][1]}</Pill>}>
      <div className="stack">
        <div className="row between">
          <div>
            <Link to={`/households/${q.household.id}`}><b>{q.household.name}</b></Link>
            <div className="small muted">{[q.household.phone, q.household.zone, q.household.language, q.household.age_band, q.household.gender].filter(Boolean).join(" · ")}</div>
          </div>
          <span className="small muted">Asked {fmtWhen(q.created_at)}</span>
        </div>
        <div className="thread">
          <div className="say them">{q.text}<span className="t">{q.household.name} · {fmtWhen(q.created_at)}</span></div>
          {q.replies.map((r, i) => (
            <div key={i} className={`say ${r.from_household ? "them" : "us"}`}>{r.body}<span className="t">{r.author} · {fmtWhen(r.at)}</span></div>
          ))}
        </div>
        {q.status !== "closed" ? (
          <>
            {q.household.language !== "English" && <div className="notice small">This household uses <b>{q.household.language}</b>. Reply in {q.household.language} if you can; the reply is sent as you write it.</div>}
            <label className="field"><span>Reply on WhatsApp</span>
              <textarea id="reply" rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder="Write a short, clear answer." />
            </label>
            {faqs?.length > 0 && (
              <div className="row" style={{ gap: 6 }}>
                <span className="small muted">Insert an approved answer:</span>
                {faqs.map((f) => <button key={f.title} className="chip" onClick={() => setText(f.text)}>{f.title}</button>)}
              </div>
            )}
            {error && <div className="error">{error}</div>}
            <div className="row">
              <button className="btn primary" disabled={busy || !text.trim()} onClick={() => send(false)}>Send reply</button>
              <button className="btn" disabled={busy || !text.trim()} onClick={() => send(true)}>Send and close</button>
              <button className="btn" disabled={busy} onClick={closeIt}>Close without reply</button>
            </div>
          </>
        ) : <div className="notice">Closed {fmtWhen(q.closed_at)}. The household can ask again any time from the WhatsApp menu.</div>}
        <details>
          <summary className="small muted" style={{ cursor: "pointer" }}>Persona and recent requests</summary>
          <div className="stack" style={{ marginTop: 8 }}>
            {q.persona.map((t, i) => <div className="trait" key={i}><span className="muted small">{t.trait}</span><span>{t.value}</span><span className="src">{t.source}</span></div>)}
            {q.recent_requests.map((r) => <div key={r.id} className="small"><Link to={`/requests/${r.id}`}>{r.code}</Link> · {r.materials.join(", ")} · <Pill status={r.status} /></div>)}
          </div>
        </details>
      </div>
    </Card>
  );
}
