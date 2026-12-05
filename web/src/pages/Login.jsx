import { useState } from "react";
import { api, auth } from "../api.js";
import { Logos, RightLogos } from "../ui.jsx";

export default function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api("/login", { method: "POST", body: { username, password, device: "Web MIS", client: "mis" } });
      auth.set(r.access_token, r.refresh_token);
      onLogin(r.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="card">
        <div className="logos"><Logos /><RightLogos /></div>
        <form className="card-body stack" onSubmit={submit}>
          <div>
            <h2 style={{ color: "var(--brand)", fontSize: 22 }}>PRIDE Central MIS</h2>
            <p className="muted" style={{ margin: "2px 0 0" }}>For the super admin and the BBC Media Action team</p>
          </div>
          <label className="field"><span>User name</span>
            <input id="username" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" placeholder="e.g. admin" />
          </label>
          <label className="field"><span>Password</span>
            <input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
          </label>
          {error && <div className="error">{error}</div>}
          <button className="btn primary" disabled={busy || !username || !password}>{busy ? "Signing in…" : "Sign in"}</button>
          <p className="small muted" style={{ margin: 0 }}>Sample logins: super admin <b>admin</b> / <b>admin123</b>; power user <b>meera</b> / <b>power123</b>. Agencies and waste collectors sign in on the mobile app.</p>
        </form>
      </div>
    </div>
  );
}
