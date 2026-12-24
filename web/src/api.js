// Small fetch wrapper. The API lives next to the web app (proxied by Vite in development).
const BASE = import.meta.env.VITE_API || `${import.meta.env.BASE_URL}api`;
const KEY = "pride_mis_token";
const REFRESH = "pride_mis_refresh";

function read(k) {
  try { return localStorage.getItem(k) || ""; } catch { return ""; }
}
function write(k, v) {
  try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch { /* private mode */ }
}

/** JWT sign-in: a short-lived access token, and a refresh token to get a new one. */
export const auth = {
  get token() { return read(KEY); },
  get refresh() { return read(REFRESH); },
  set(token, refresh = "") {
    write(KEY, token);
    write(REFRESH, token ? refresh : "");
  },
};

let renewing = null;
/** Get a new access token with the refresh token. One renewal at a time. */
async function renew() {
  if (!auth.refresh) return false;
  renewing ||= fetch(BASE + "/auth/refresh", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: auth.refresh }),
  }).then(async (r) => {
    if (!r.ok) return false;
    const t = await r.json();
    auth.set(t.access_token, t.refresh_token);
    return true;
  }).catch(() => false).finally(() => { setTimeout(() => { renewing = null; }, 0); });
  return renewing;
}

/** fetch with the access token; on 401, renew once and try again, else sign out. */
async function authed(path, init = {}, retry = true) {
  const headers = { ...(init.headers || {}), ...(auth.token ? { Authorization: `Bearer ${auth.token}` } : {}) };
  const res = await fetch(BASE + path, { ...init, headers });
  if (res.status !== 401 || path === "/login") return res;
  if (retry && (await renew())) return authed(path, init, false);
  auth.set("");
  window.dispatchEvent(new Event("pride:logout"));
  return res;
}

/** Sign out: cancel the sign-in on the server, then forget the tokens. */
export async function signOut() {
  if (auth.token) await fetch(BASE + "/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${auth.token}` } }).catch(() => {});
  auth.set("");
}

export async function api(path, { method = "GET", body } = {}) {
  const res = await authed(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = typeof data.detail === "string" ? data.detail : data.detail?.message || "Something went wrong. Try again.";
    const err = new Error(msg);
    err.status = res.status;
    err.detail = data.detail;
    throw err;
  }
  return data;
}

export const uploadsUrl = (p) => (p ? `${import.meta.env.BASE_URL.replace(/\/$/, "")}${p}` : "");

/** Fetch a protected image with JWT auth and return a revocable object URL. */
export async function fetchImageUrl(path) {
  if (!path) return "";
  const rel = path.startsWith("/api/") ? path.slice(4) : path;
  const res = await authed(rel);
  if (!res.ok) throw new Error("The image couldn't be loaded.");
  return URL.createObjectURL(await res.blob());
}

/** Upload a form with a file (multipart). */
export async function upload(path, form) {
  const res = await authed(path, { method: "POST", body: form });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "The upload didn't work. Try again.");
  return data;
}

/** Fetch a protected file and open it (preview) or save it. */
export async function openFile(path, filename, preview) {
  const res = await authed(path);
  if (!res.ok) throw new Error("The file couldn't be opened.");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  // SVG files can carry scripts, so they are always downloaded, never opened in a tab.
  if (preview && !/\.svg$/i.test(filename || "")) a.target = "_blank";
  else a.download = filename;
  a.rel = "noreferrer";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
