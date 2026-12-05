import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { ago, Card, Pill, usePoll } from "../ui.jsx";

const KIND = {
  denied: ["denied", "Agency denied"], late: ["late", "Past 72 hours"], low_rating: ["warn", "Low rating"],
  no_ack: ["warn", "Not acknowledged"], otp: ["bad", "Wrong OTP"], stalled: ["warn", "No movement"], far: ["warn", "Far from the household"],
};

export default function Alerts() {
  const [all, setAll] = useState(false);
  const [rows, reload] = usePoll(() => api(`/alerts${all ? "?all=true" : ""}`), 8000, [all]);

  async function ack(id) {
    await api(`/alerts/${id}/ack`, { method: "POST" });
    reload();
  }

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Alerts</h2>
          <p>Denied requests, pickups a collector hasn't acknowledged, wrong OTPs, trips that have stopped moving, collections recorded far from the household, requests past the 72-hour limit and low ratings.</p>
        </div>
        <div className="chips">
          <button className={`chip${!all ? " on" : ""}`} onClick={() => setAll(false)}>Needs action</button>
          <button className={`chip${all ? " on" : ""}`} onClick={() => setAll(true)}>All</button>
        </div>
      </div>
      <Card tight>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Alert</th><th>What happened</th><th>When</th><th></th></tr></thead>
            <tbody>
              {rows?.map((a) => (
                <tr key={a.id}>
                  <td><Pill status={KIND[a.kind]?.[0]}>{KIND[a.kind]?.[1] || a.kind}</Pill></td>
                  <td>{a.message}</td>
                  <td className="small muted">{ago(a.created_at)}</td>
                  <td>
                    <div className="row" style={{ justifyContent: "flex-end" }}>
                      {a.request_id && <Link className="btn sm" to={`/requests/${a.request_id}`}>Open request</Link>}
                      {!a.acknowledged_at && <button className="btn sm" onClick={() => ack(a.id)}>Mark as seen</button>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows && !rows.length && <div className="empty">No alerts. Everything is on track.</div>}
        </div>
      </Card>
    </main>
  );
}
