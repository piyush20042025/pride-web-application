import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { usePoll } from "../ui.jsx";

const remember = (k, v) => { try { v == null ? localStorage.getItem(k) : localStorage.setItem(k, v); } catch { /* ignore */ } };
const recall = (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
const time = (iso) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

export function WhatsAppPhone() {
  const [list, reloadList] = usePoll(() => api("/wa/households"), 0);
  const [phone, setPhone] = useState(recall("pride_wa_phone"));
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [newNo, setNewNo] = useState(null);
  const [error, setError] = useState("");
  const body = useRef(null);
  const file = useRef(null);
  const active = phone || list?.[0]?.phone || "";

  useEffect(() => {
    if (!active) return undefined;
    let last = 0;
    let alive = true;
    setMsgs([]);
    const load = () => api(`/wa/messages?phone=${encodeURIComponent(active)}&after=${last}`).then((m) => {
      if (!alive || !m.length) return;
      last = m[m.length - 1].id;
      setMsgs((old) => [...old, ...m]);
    }).catch(() => {});
    load();
    const t = setInterval(load, 2000);
    return () => { alive = false; clearInterval(t); };
  }, [active]);
  useEffect(() => { body.current?.scrollTo(0, body.current.scrollHeight); }, [msgs]);

  async function send(t, kind = "text") {
    if (!t && kind === "text") return;
    setText("");
    setError("");
    await api("/wa/send", { method: "POST", body: { phone: active, text: t, kind } });
  }
  async function sendPhoto(selected) {
    if (!selected) return;
    setError("");
    if (selected.size > 10 * 1024 * 1024) {
      setError("Photo must be 10 MB or smaller.");
      return;
    }
    const form = new FormData();
    form.append("phone", active);
    form.append("file", selected);
    const base = import.meta.env.VITE_API || `${import.meta.env.BASE_URL}api`;
    try {
      const res = await fetch(`${base}/wa/photo`, { method: "POST", body: form });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || "Photo upload failed. Please try again.");
    } catch (err) {
      setError(err.message || "Network error uploading photo.");
    }
  }
  async function startNew(e) {
    e.preventDefault();
    setError("");
    try {
      const h = await api("/wa/start", { method: "POST", body: { phone: newNo } });
      reloadList();
      setPhone(h.phone); remember("pride_wa_phone", h.phone); setNewNo(null);
    } catch (err) { setError(err.message); }
  }
  const who = list?.find((h) => h.phone === active);
  const lastOut = [...msgs].reverse().find((m) => m.direction === "out");

  return (
    <div className="phone">
      <div className="screen">
        <div className="wa-head">
          <div className="av">SS</div>
          <div><b>Saamuhika Shakti</b><small>{who ? `${who.name} · ${who.phone}` : "Business account"}</small></div>
          <select aria-label="Household" value={newNo != null ? "__new" : active} onChange={(e) => {
            if (e.target.value === "__new") { setNewNo(""); return; }
            setNewNo(null); setPhone(e.target.value); remember("pride_wa_phone", e.target.value);
          }}>
            {list?.map((h) => <option key={h.phone} value={h.phone}>{h.name}</option>)}
            <option value="__new">New number…</option>
          </select>
        </div>
        {newNo != null ? (
          <form className="wa-body" onSubmit={startNew} style={{ justifyContent: "center", gap: 10, padding: 20 }}>
            <b>Try it as a new household</b>
            <input id="wa-new" inputMode="numeric" placeholder="10-digit mobile, e.g. 98765 43210" value={newNo} onChange={(e) => setNewNo(e.target.value)} />
            {error && <div className="error">{error}</div>}
            <button className="btn primary">Start chat</button>
            <span className="small muted">Then say Hi. You'll go through consent, profile and booking.</span>
          </form>
        ) : (
          <>
            <div className="wa-body" ref={body}>
              {msgs.map((m) => (
                <div key={m.id} className={`bubble ${m.direction}${m.kind === "template" || m.kind === "otp" ? " template" : ""}${m.kind === "otp" ? " otp" : ""}`}>
                  {m.media_url && (m.media_url.startsWith("/api/wa/photo/") ? (
                    <img src={`${(import.meta.env.VITE_API || `${import.meta.env.BASE_URL}api`).replace(/\/api$/, "")}${m.media_url}`} alt="Uploaded waste" style={{ maxWidth: 200, borderRadius: 6, display: "block", marginBottom: m.body && m.body !== "Photo" ? 6 : 0 }} />
                  ) : null)}
                  {m.kind === "photo" ? (!m.media_url ? "📷 Photo" : "") : m.body}
                  {m.options.length > 0 && m === lastOut && (
                    <div className="opts">{m.options.map((o) => <button key={o} onClick={() => send(o)}>{o}</button>)}</div>
                  )}
                  <span className="t">{time(m.at)}</span>
                </div>
              ))}
              {!msgs.length && <div className="bubble out">Say Hi to start.</div>}
            </div>
            {error && <div className="error" style={{ margin: "4px 10px" }}>{error}</div>}
            <form className="wa-input" onSubmit={(e) => { e.preventDefault(); send(text.trim()); }}>
              <button type="button" className="ghost" title="Send a photo" aria-label="Send a photo" onClick={() => file.current.click()}>{"📷"}</button>
              <input ref={file} type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" hidden onChange={(e) => { sendPhoto(e.target.files?.[0]); e.target.value = ""; }} />
              <input id="wa-text" placeholder="Message" value={text} onChange={(e) => setText(e.target.value)} autoComplete="off" />
              <button aria-label="Send">{"➤"}</button>
            </form>
          </>
        )}
      </div>
    </div>
  );
}

const Standalone = ({ children }) => <div style={{ display: "grid", placeItems: "center", minHeight: "100vh", padding: 12 }}>{children}</div>;
export const WhatsAppPage = () => <Standalone><WhatsAppPhone /></Standalone>;
