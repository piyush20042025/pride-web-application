import { useMemo, useState } from "react";
import { api, openFile } from "../api.js";
import { base, Chart, COLORS } from "../charts.jsx";
import { Card, kg, Score, usePoll } from "../ui.jsx";

const iso = (d) => d.toISOString().slice(0, 10);
const daysAgo = (n) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-11-03" → "3 Nov"; "2026-11" → "Nov 2026". */
function periodLabel(p) {
  const [y, m, d] = p.split("-");
  return d ? `${+d} ${MONTHS[+m - 1]}` : `${MONTHS[+m - 1]} ${y}`;
}
const PRESETS = [["30 days", 29, "day"], ["90 days", 89, "week"], ["1 year", 364, "month"]];
const EXPORTS = [
  ["requests", "Requests"], ["weights", "Weights by waste type"], ["households", "Households"], ["answers", "Answers"],
  ["queries", "Queries"], ["collectors", "Collectors"], ["partners", "Partners"],
];
const BUCKET_COLORS = ["#2e9e6b", "#3fa68a", "#d9a218", "#cf4949"];

/** Charts from the /api/reports endpoints, and CSV downloads. */
export default function Reports() {
  const [from, setFrom] = useState(daysAgo(29));
  const [to, setTo] = useState(iso(new Date()));
  const [group, setGroup] = useState("day");
  const [zone, setZone] = useState("");
  const [partner, setPartner] = useState("");
  const [measure, setMeasure] = useState("kg");
  const [meta] = usePoll(() => api("/meta"), 0);
  const qs = `from=${from}&to=${to}&group=${group}${zone ? `&zone=${zone}` : ""}${partner ? `&partner=${partner}` : ""}`;
  const [data, , error] = usePoll(async () => {
    const names = ["requests", "partners", "collectors", "zones", "turnaround", "ratings", "engagement"];
    const got = await Promise.all(names.map((n) => api(`/reports/${n}?${qs}`)));
    return Object.fromEntries(names.map((n, i) => [n, got[i]]));
  }, 60000, [qs]);
  const [mats] = usePoll(() => api(`/reports/materials?${qs}&measure=${measure}`), 60000, [qs, measure]);
  const [busy, setBusy] = useState("");
  const [exportError, setExportError] = useState("");

  function preset(days, g) { setFrom(daysAgo(days)); setTo(iso(new Date())); setGroup(g); }
  async function download(name) {
    setBusy(name); setExportError("");
    try { await openFile(`/exports/${name}.csv?${qs}`, `pride-${name}-${from}-to-${to}.csv`, false); }
    catch (e) { setExportError(e.message); } finally { setBusy(""); }
  }

  const totals = useMemo(() => {
    const src = data?.requests.source || [];
    return src.reduce((t, r) => ({ requests: t.requests + r[1], collected: t.collected + r[2], kg: t.kg + r[4] }), { requests: 0, collected: 0, kg: 0 });
  }, [data]);

  const opts = useMemo(() => data && {
    requests: base({
      dataset: { dimensions: data.requests.dimensions, source: data.requests.source },
      xAxis: { ...base().xAxis, axisLabel: { formatter: periodLabel, color: "#4a5a6a" } },
      yAxis: [{ ...base().yAxis, minInterval: 1 },
              { ...base().yAxis, splitLine: { show: false }, axisLabel: { color: "#4a5a6a", formatter: "{value} kg" } }],
      series: [
        { type: "bar", name: "Requests", encode: { x: "period", y: "requests" }, itemStyle: { color: "#cfe6e3" } },
        { type: "bar", name: "Collected", encode: { x: "period", y: "collected" }, itemStyle: { color: COLORS[0] } },
        { type: "line", name: "kg collected", yAxisIndex: 1, encode: { x: "period", y: "kg" }, itemStyle: { color: COLORS[2] }, symbolSize: 5 },
      ],
    }),
    turnaround: base({
      dataset: { source: data.turnaround.source },
      legend: { show: false }, grid: { ...base().grid, top: 12 },
      yAxis: { ...base().yAxis, minInterval: 1 },
      series: [{ type: "bar", name: "Pickups", encode: { x: 0, y: 1 }, barWidth: "50%",
                 itemStyle: { color: (p) => BUCKET_COLORS[p.dataIndex] }, label: { show: true, position: "top", color: "#4a5a6a" } }],
    }),
    ratings: base({
      dataset: { dimensions: data.ratings.dimensions, source: data.ratings.source.map((r) => [`${r[0]} ★`, r[1], r[2]]) },
      yAxis: { ...base().yAxis, minInterval: 1 },
      series: [{ type: "bar", name: "Punctuality", encode: { x: "score", y: "punctuality" } },
               { type: "bar", name: "Behaviour", encode: { x: "score", y: "behaviour" }, itemStyle: { color: COLORS[1] } }],
    }),
    zones: base({
      dataset: { dimensions: data.zones.dimensions, source: [...data.zones.source].reverse() },
      grid: { ...base().grid, left: 8 },
      xAxis: { type: "value", splitLine: { lineStyle: { color: "#e2e8ef" } }, minInterval: 1 },
      yAxis: { type: "category", axisTick: { show: false }, axisLine: { lineStyle: { color: "#e2e8ef" } } },
      series: [{ type: "bar", name: "Collected", stack: "z", encode: { y: "zone", x: "collected" } },
               { type: "bar", name: "Pending", stack: "z", encode: { y: "zone", x: "pending" }, itemStyle: { color: COLORS[2] } }],
    }),
    engagement: base({
      dataset: { dimensions: data.engagement.dimensions, source: data.engagement.source },
      xAxis: { ...base().xAxis, axisLabel: { formatter: periodLabel, color: "#4a5a6a" } },
      yAxis: { ...base().yAxis, minInterval: 1 },
      series: [["households", "Households messaging"], ["messages_in", "Messages in"], ["answers", "Answers"], ["queries", "Queries"]]
        .map(([y, name]) => ({ type: "line", name, encode: { x: "period", y }, symbolSize: 4, smooth: 0.2 })),
    }),
  }, [data]);

  const matOpt = useMemo(() => mats && base({
    dataset: { dimensions: mats.dimensions, source: mats.source },
    xAxis: { ...base().xAxis, axisLabel: { formatter: periodLabel, color: "#4a5a6a" } },
    yAxis: { ...base().yAxis, axisLabel: { color: "#4a5a6a", formatter: measure === "kg" ? "{value} kg" : "₹{value}" } },
    series: mats.dimensions.slice(1).map((name) => ({ type: "bar", name, stack: "m", encode: { x: "period", y: name } })),
  }), [mats, measure]);

  return (
    <main className="page">
      <div className="page-head">
        <div><h2>Reports</h2><p>Charts for any period, zone or partner. Every chart comes from the same records as the dashboard.</p></div>
      </div>
      <Card>
        <div className="toolbar">
          <div className="chips">
            {PRESETS.map(([l, d, g]) => <button key={l} className={`chip${from === daysAgo(d) && to === iso(new Date()) ? " on" : ""}`} onClick={() => preset(d, g)}>{l}</button>)}
          </div>
          <label className="row" style={{ gap: 6 }}><span className="small muted">From</span><input id="from" type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} /></label>
          <label className="row" style={{ gap: 6 }}><span className="small muted">To</span><input id="to" type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} /></label>
          <select id="group" aria-label="Group by" value={group} onChange={(e) => setGroup(e.target.value)}>
            <option value="day">By day</option><option value="week">By week</option><option value="month">By month</option>
          </select>
          <select id="zone" aria-label="Zone" value={zone} onChange={(e) => setZone(e.target.value)}>
            <option value="">All zones</option>{meta?.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.no} · {z.name}</option>)}
          </select>
          <select id="partner" aria-label="Partner" value={partner} onChange={(e) => setPartner(e.target.value)}>
            <option value="">All partners</option>{meta?.partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
      </Card>
      {error && <div className="error">{error}</div>}
      {!data ? <div className="empty">Loading…</div> : (
        <>
          <Card title="Requests and collections (bars) and kg collected (line)" extra={<span className="small muted num">{totals.requests} requests · {totals.collected} collected · {kg(totals.kg)}</span>}>
            <Chart option={opts.requests} height={300} label="Requests, collections and kg over time" />
          </Card>
          <Card title="Waste collected by type" extra={
            <div className="chips">{[["kg", "Weight (kg)"], ["value", "Value (₹)"]].map(([k, l]) => <button key={k} className={`chip${measure === k ? " on" : ""}`} onClick={() => setMeasure(k)}>{l}</button>)}</div>}>
            {matOpt && <Chart option={matOpt} height={300} label="Waste collected by type over time" />}
            {measure === "value" && <p className="small muted" style={{ margin: "6px 0 0" }}>Value uses this month's rate per kg; unpaid types count as ₹0.</p>}
          </Card>
          <div className="grid g2">
            <Card title="Time to collect" extra={<span className="small muted">Target: within 72 hours</span>}>
              <Chart option={opts.turnaround} height={240} label="Pickups by time to collect" />
            </Card>
            <Card title="Household ratings" extra={<span className="small muted">Number of ratings per score</span>}>
              <Chart option={opts.ratings} height={240} label="Ratings for punctuality and behaviour" />
            </Card>
          </div>
          <div className="grid g2">
            <Card title="Zones" extra={<span className="small muted">Requests made in the period</span>}>
              <Chart option={opts.zones} height={240} label="Collected and pending requests by zone" />
            </Card>
            <Card title="WhatsApp engagement">
              <Chart option={opts.engagement} height={240} label="WhatsApp engagement over time" />
            </Card>
          </div>
          <Card title="Partner performance" tight>
            <div className="table-wrap"><table>
              <thead><tr><th>Partner</th><th className="num">Sent</th><th className="num">Denied</th><th className="num">Collected</th><th className="num">Weight</th>
                <th className="num">Avg hours</th><th className="num">On time</th><th>Punctuality</th><th>Behaviour</th></tr></thead>
              <tbody>{data.partners.source.map((r) => (
                <tr key={r[0]}><td><b>{r[0]}</b></td><td className="num">{r[1]}</td><td className="num">{r[2]}</td><td className="num">{r[3]}</td><td className="num">{kg(r[4])}</td>
                  <td className="num">{r[5] ?? "—"}</td><td className="num">{r[6] == null ? "—" : `${r[6]}%`}</td><td><Score v={r[7]} /></td><td><Score v={r[8]} /></td></tr>
              ))}</tbody>
            </table></div>
          </Card>
          <Card title="Collectors" tight>
            <div className="table-wrap"><table>
              <thead><tr><th>Collector</th><th>Partner</th><th className="num">Pickups</th><th className="num">Weight</th><th>Punctuality</th><th>Behaviour</th></tr></thead>
              <tbody>{[...data.collectors.source].sort((a, b) => b[2] - a[2]).map((r, i) => (
                <tr key={i}><td><b>{r[0]}</b>{!r[6] && <span className="small muted"> · switched off</span>}</td><td>{r[1]}</td><td className="num">{r[2]}</td><td className="num">{kg(r[3])}</td><td><Score v={r[4]} /></td><td><Score v={r[5]} /></td></tr>
              ))}</tbody>
            </table></div>
          </Card>
          <Card title="Download as CSV" extra={<span className="small muted">Uses the dates, zone and partner above. Phone numbers are masked.</span>}>
            <div className="row">{EXPORTS.map(([n, l]) => <button key={n} className="btn" disabled={busy === n} onClick={() => download(n)}>{busy === n ? "Preparing…" : l}</button>)}</div>
            {exportError && <div className="error" style={{ marginTop: 10 }}>{exportError}</div>}
          </Card>
        </>
      )}
    </main>
  );
}
