import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { fetchImageUrl } from "./api.js";

const base = import.meta.env.BASE_URL;

// A request's step. While it is assigned, the step also says where the collector is.
export const STATUS = {
  new: "New", with_partner: "With agency", assigned: "Assigned", acknowledged: "Acknowledged", on_the_way: "On the way",
  arrived: "At the door", collected: "Collected", rated: "Rated", cancelled: "Cancelled",
};
export const ROLE = { superadmin: "Super admin", power: "Power user", partner: "Agency", collector: "Waste collector" };

/** What the signed-in user may do. `can("requests")` to see a module, `can("requests", "edit")` to change it. */
let perms = {};
export const setPermissions = (user) => { perms = user?.permissions || {}; };
export const can = (module, level = "view") => perms[module] === "edit" || (level === "view" && perms[module] === "view");

export function fmtWhen(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}
export function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "";
}
export function ago(iso) {
  if (!iso) return "";
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 48) return `${h} h ago`;
  return `${Math.round(h / 24)} days ago`;
}
export const kg = (v) => (v == null ? "—" : `${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 1 })} kg`);

/** Run fn now and every `ms`, and again whenever `deps` change. */
export function usePoll(fn, ms, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const saved = useRef(fn);
  saved.current = fn;
  const load = useCallback(() => {
    saved.current().then((d) => { setData(d); setError(""); }).catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    load();
    if (!ms) return undefined;
    const t = setInterval(load, ms);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return [data, load, error];
}

// Agreed order (21 Nov): union emblem and Hasiru Dala on the left; BBC Media Action and Saamuhika Shakti on the right.
export function RightLogos() {
  return (
    <>
      <img className="logo-bbc" src={`${base}logos/bbc-media-action.png`} alt="BBC Media Action" />
      <img className="logo-ss" src={`${base}logos/saamuhika-shakti.png`} alt="Saamuhika Shakti" />
    </>
  );
}

export function Logos() {
  return (
    <>
      <img className="logo-tss" src={`${base}logos/waste-pickers-union.png`} alt="Tyajya Shramika Sanghatane Karnataka" />
      <img className="logo-hd" src={`${base}logos/hasiru-dala.png`} alt="Hasiru Dala" />
    </>
  );
}

export function Card({ title, extra, children, tight, className = "" }) {
  return (
    <section className={`card ${className}`}>
      {title && (
        <header className="card-head">
          <h3>{title}</h3>
          {extra}
        </header>
      )}
      <div className={`card-body${tight ? " tight" : ""}`}>{children}</div>
    </section>
  );
}

export function Pill({ status, children }) {
  return <span className={`pill ${status || ""}`}>{children || STATUS[status] || status}</span>;
}

export function StatusPills({ r }) {
  return (
    <span className="row" style={{ gap: 4 }}>
      <Pill status={r.step || r.status} />
      {r.late && !["cancelled"].includes(r.status) && <Pill status="late">{["collected", "rated"].includes(r.status) ? "Late" : "Past 72 h"}</Pill>}
    </span>
  );
}

export function Kpi({ label, value, unit, sub, alert, to }) {
  const Tag = to ? Link : "div";
  return (
    <Tag className={`card kpi${alert ? " alert" : ""}`} to={to}>
      <span className="label">{label}</span>
      <span className="value">{value ?? "—"}{unit && <small>{unit}</small>}</span>
      {sub && <span className="sub">{sub}</span>}
    </Tag>
  );
}

export function Modal({ title, onClose, children, wide = false }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal${wide ? " wide" : ""}`} role="dialog" aria-label={title}>
        <header className="card-head"><h3>{title}</h3><button className="btn sm" onClick={onClose}>Close</button></header>
        <div className="card-body">{children}</div>
      </div>
    </div>
  );
}

export function Bars({ rows, value, label, fmt = (v) => v, color }) {
  const max = Math.max(1, ...rows.map(value));
  return (
    <div className="bars">
      {rows.map((r, i) => (
        <div className="bar" key={i}>
          <span>{label(r)}</span>
          <span className="track"><span className="fill" style={{ width: `${(100 * value(r)) / max}%`, background: color?.(r, i) }} /></span>
          <span className="v">{fmt(value(r))}</span>
        </div>
      ))}
    </div>
  );
}

export const Score = ({ v }) => (v == null ? <span className="muted">{"—"}</span> : <span className="num">{"★"} {v}</span>);

/** Authenticated image component: fetches protected /api/... images with JWT and handles loading/error states. */
export function AuthImage({ src, alt, className = "", style = {}, fallback = null, onClick }) {
  const [url, setUrl] = useState("");
  const [err, setErr] = useState(false);
  const [loading, setLoading] = useState(Boolean(src));

  useEffect(() => {
    if (!src) { setUrl(""); setErr(false); setLoading(false); return undefined; }
    let alive = true;
    let objUrl = "";
    setLoading(true);
    setErr(false);
    fetchImageUrl(src)
      .then((u) => {
        if (!alive) { URL.revokeObjectURL(u); return; }
        objUrl = u;
        setUrl(u);
        setLoading(false);
      })
      .catch(() => {
        if (!alive) return;
        setErr(true);
        setLoading(false);
      });
    return () => {
      alive = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [src]);

  if (!src) return fallback;
  if (loading) return fallback ?? <span className="small muted">Loading image…</span>;
  if (err || !url) return fallback ?? <span className="small error">Unable to load image</span>;
  return <img src={url} alt={alt} className={className} style={style} onClick={onClick} />;
}
