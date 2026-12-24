import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { api, upload } from "../api.js";
import { addBasemap } from "../map.js";
import { Card, fmtWhen, Modal, Pill } from "../ui.jsx";

const STATUS_PILL = {
  published: "ok",
  approved: "tag",
  draft: "warn",
  archived: "",
};

const vertexIcon = L.divIcon({
  className: "",
  iconSize: [14, 14],
  iconAnchor: [7, 7],
  html: `<span style="display:block;width:14px;height:14px;border-radius:50%;background:#0f766e;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)"></span>`,
});

function partsToGeoJSON(parts) {
  const valid = parts.filter((p) => p.length >= 3);
  if (!valid.length) return null;
  if (valid.length === 1) {
    const ring = [...valid[0], valid[0][0]];
    return { type: "Polygon", coordinates: [ring] };
  }
  return {
    type: "MultiPolygon",
    coordinates: valid.map((pts) => [[...pts, pts[0]]]),
  };
}

function geojsonToParts(featureOrGeom) {
  const g = featureOrGeom?.type === "Feature" ? featureOrGeom.geometry : featureOrGeom;
  if (!g) return [[]];
  if (g.type === "Polygon" && g.coordinates?.[0]) {
    const r = g.coordinates[0];
    return [r.slice(0, r.length - 1).map(([lng, lat]) => [lng, lat])];
  }
  if (g.type === "MultiPolygon" && g.coordinates?.length) {
    return g.coordinates.map((poly) => {
      const r = poly[0] || [];
      return r.slice(0, Math.max(0, r.length - 1)).map(([lng, lat]) => [lng, lat]);
    });
  }
  return [[]];
}

export default function ZoneBoundaryManager({ zoneId, initialTab = "overview", onClose, onChanged }) {
  const [tab, setTab] = useState(initialTab); // overview | draw | import | gis | history
  const [detail, setDetail] = useState(null);
  const [history, setHistory] = useState(null);
  const [auditRows, setAuditRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Overlap & workflow state
  const [overlapInfo, setOverlapInfo] = useState(null);
  const [overrideConfirm, setOverrideConfirm] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");

  // Draw / Edit polygon state
  const [parts, setParts] = useState([[]]);
  const [activePart, setActivePart] = useState(0);

  // Import GeoJSON state
  const [importFile, setImportFile] = useState("");
  const [importJson, setImportJson] = useState(null);

  // GIS Wards state
  const [datasets, setDatasets] = useState([]);
  const [datasetId, setDatasetId] = useState("local_bbmp_243");
  const [wardQuery, setWardQuery] = useState("");
  const [wards, setWards] = useState([]);
  const [selectedWards, setSelectedWards] = useState([]);
  const [gisUploadLabel, setGisUploadLabel] = useState("");

  // Historical version preview
  const [previewVer, setPreviewVer] = useState(null);

  const mapEl = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);

  const loadAll = async () => {
    setLoading(true);
    setError("");
    try {
      const [z, hist] = await Promise.all([
        api(`/zones/${zoneId}`),
        api(`/zones/${zoneId}/boundaries?limit=50&offset=0`),
      ]);
      setDetail(z);
      setHistory(hist);
      const act = await api(`/activity?kind=Admin%20change&q=${encodeURIComponent(z.name)}&size=25`).catch(() => ({ rows: [] }));
      setAuditRows(act.rows || act.items || []);

      const draft = z.latest_draft;
      if (draft?.status === "draft" && draft.validation_geojson) {
        const parsed = geojsonToParts(draft.validation_geojson);
        setParts(parsed);
        setActivePart((prev) => Math.min(prev, Math.max(0, parsed.length - 1)));
      }
      if (draft) {
        const ov = await api(`/zones/${zoneId}/boundaries/${draft.id}/overlap-check`).catch(() => null);
        setOverlapInfo(ov);
      } else {
        setOverlapInfo(null);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoneId]);

  useEffect(() => {
    if (tab !== "gis") return;
    api("/gis/datasets")
      .then((ds) => {
        setDatasets(ds || []);
        if (ds?.length && !ds.some((d) => d.id === datasetId)) setDatasetId(ds[0].id);
      })
      .catch((e) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  useEffect(() => {
    if (tab !== "gis") return;
    api(`/gis/wards?dataset_id=${encodeURIComponent(datasetId)}&q=${encodeURIComponent(wardQuery)}&include_geometry=true&limit=250`)
      .then((res) => setWards(res.items || []))
      .catch((e) => setError(e.message));
  }, [tab, datasetId, wardQuery]);

  // Initialize Leaflet map when modal content is ready
  useEffect(() => {
    if (!detail || !mapEl.current) return;
    const map = L.map(mapEl.current, { scrollWheelZoom: true }).setView([detail.lat || 12.9716, detail.lng || 77.5946], 13);
    addBasemap(map);
    const layer = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerRef.current = layer;

    const ro = new ResizeObserver(() => map.invalidateSize());
    ro.observe(mapEl.current);

    return () => {
      ro.disconnect();
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, [detail?.id]);

  // Click handler for Draw mode
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const onClick = (ev) => {
      if (tab !== "draw") return;
      setParts((prev) => {
        const next = prev.map((p) => [...p]);
        if (!next[activePart]) next[activePart] = [];
        next[activePart].push([Number(ev.latlng.lng.toFixed(6)), Number(ev.latlng.lat.toFixed(6))]);
        return next;
      });
    };
    map.on("click", onClick);
    return () => map.off("click", onClick);
  }, [tab, activePart, detail?.id]);

  // Render map layers according to current tab
  useEffect(() => {
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!map || !layer || !detail) return;
    layer.clearLayers();
    const fitTargets = [];

    // Reference published display geometry
    if (detail.published_version?.display_geojson) {
      const pubLayer = L.geoJSON(detail.published_version.display_geojson, {
        interactive: false,
        style: {
          color: "#0f766e",
          weight: tab === "overview" ? 3 : 2,
          dashArray: tab === "overview" ? null : "6 4",
          fillColor: "#0f766e",
          fillOpacity: tab === "overview" ? 0.14 : 0.05,
        },
      }).addTo(layer);
      fitTargets.push(pubLayer);
    }

    if (tab === "overview" && detail.latest_draft?.display_geojson) {
      const dLayer = L.geoJSON(detail.latest_draft.display_geojson, {
        interactive: false,
        style: { color: "#e07b39", weight: 2.5, fillColor: "#e07b39", fillOpacity: 0.14 },
      }).addTo(layer);
      fitTargets.push(dLayer);
    }

    if (tab === "draw") {
      const geom = partsToGeoJSON(parts);
      if (geom) {
        const gLayer = L.geoJSON(geom, {
          interactive: false,
          style: { color: "#e07b39", weight: 2.5, fillColor: "#e07b39", fillOpacity: 0.16 },
        }).addTo(layer);
        fitTargets.push(gLayer);
      }
      parts.forEach((pts, pIdx) => {
        if (pts.length >= 2 && pts.length < 3) {
          L.polyline(pts.map(([lng, lat]) => [lat, lng]), { color: "#e07b39", weight: 2 }).addTo(layer);
        }
        if (pIdx !== activePart) return;
        pts.forEach(([lng, lat], vIdx) => {
          const m = L.marker([lat, lng], { draggable: true, icon: vertexIcon }).addTo(layer);
          m.on("dragend", () => {
            const p = m.getLatLng();
            setParts((prev) => {
              const next = prev.map((x) => [...x]);
              next[pIdx][vIdx] = [Number(p.lng.toFixed(6)), Number(p.lat.toFixed(6))];
              return next;
            });
          });
        });
      });
    }

    if (tab === "import" && importJson) {
      try {
        const impLayer = L.geoJSON(importJson, {
          style: { color: "#e07b39", weight: 2.5, fillColor: "#e07b39", fillOpacity: 0.16 },
        }).addTo(layer);
        fitTargets.push(impLayer);
      } catch {
        // Backend validation will report exact error
      }
    }

    if (tab === "gis" && selectedWards.length) {
      const chosen = wards.filter((w) => selectedWards.includes(w.code) && w.geometry);
      chosen.forEach((w) => {
        const wLayer = L.geoJSON(w.geometry, {
          style: { color: "#e07b39", weight: 2, fillColor: "#e07b39", fillOpacity: 0.18 },
        }).addTo(layer);
        fitTargets.push(wLayer);
      });
    }

    if (tab === "history" && previewVer?.display_geojson) {
      const hLayer = L.geoJSON(previewVer.display_geojson, {
        style: { color: "#2f7fd1", weight: 3, fillColor: "#2f7fd1", fillOpacity: 0.16 },
      }).addTo(layer);
      fitTargets.push(hLayer);
    }

    if (fitTargets.length && tab !== "draw") {
      const fg = L.featureGroup(fitTargets);
      const b = fg.getBounds();
      if (b.isValid()) map.fitBounds(b, { padding: [20, 20], maxZoom: 15 });
    }
  }, [tab, detail, parts, activePart, importJson, wards, selectedWards, previewVer]);

  const draft = detail?.latest_draft;

  async function runAction(fn, successMsg) {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      setNotice(successMsg);
      setOverrideConfirm(false);
      setOverrideReason("");
      await loadAll();
      onChanged?.();
    } catch (e) {
      if (e.status === 409 && e.detail?.has_overlap) {
        setOverlapInfo({ has_overlap: true, conflicts: e.detail.conflicts || [] });
      }
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const saveDrawnDraft = () => {
    const geom = partsToGeoJSON(parts);
    if (!geom) return setError("Add at least 3 vertices on the map to form a polygon.");
    if (draft?.status === "draft") {
      return runAction(
        () => api(`/zones/${zoneId}/boundaries/${draft.id}`, {
          method: "PUT",
          body: { source_type: "manual", geojson: geom, lock_version: draft.lock_version },
        }),
        `Updated draft v${draft.version_no}.`
      );
    }
    return runAction(
      () => api(`/zones/${zoneId}/boundaries/draft`, {
        method: "POST",
        body: { source_type: "manual", geojson: geom },
      }),
      "Created new manual draft boundary."
    );
  };

  const handleImportFile = (e) => {
    setError("");
    setNotice("");
    const file = e.target.files?.[0];
    if (!file) return;
    setImportFile(file.name);
    const reader = new FileReader();
    reader.onload = () => {
      try {
        setImportJson(JSON.parse(String(reader.result || "")));
      } catch {
        setImportJson(null);
        setError("Selected file is not valid JSON.");
      }
    };
    reader.readAsText(file);
  };

  const saveImportedDraft = () => {
    if (!importJson) return setError("Select a valid GeoJSON file first.");
    return runAction(
      () => api(`/zones/${zoneId}/boundaries/draft`, {
        method: "POST",
        body: { source_type: "imported", geojson: importJson },
      }),
      "Imported GeoJSON saved as a new draft version."
    );
  };

  const saveWardDraft = () => {
    if (!selectedWards.length) return setError("Select at least one GIS ward.");
    return runAction(
      () => api(`/zones/${zoneId}/boundaries/draft`, {
        method: "POST",
        body: { source_type: "gis_wards", ward_codes: selectedWards, dataset_id: datasetId },
      }),
      `Created draft boundary from ${selectedWards.length} selected ward(s).`
    );
  };

  const handleGisUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await upload(`/gis/datasets/upload?label=${encodeURIComponent(gisUploadLabel || file.name)}`, form);
      const ds = await api("/gis/datasets");
      setDatasets(ds || []);
      setDatasetId(res.id);
      setGisUploadLabel("");
      setNotice(`Uploaded GIS dataset "${res.label}" (${res.ward_count} wards).`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={detail ? `Manage Boundaries · Zone ${detail.no} (${detail.name})` : "Manage Boundaries"} onClose={onClose} wide>
      {loading && !detail ? (
        <div className="empty">Loading zone boundaries…</div>
      ) : !detail ? (
        <div className="error">{error || "Unable to load zone."}</div>
      ) : (
        <div className="stack">
          <div className="row between">
            <div className="chips">
              {[
                ["overview", "Overview & Workflow"],
                ["draw", "Draw / Edit Polygon"],
                ["import", "Import GeoJSON"],
                ["gis", "GIS Wards"],
                ["history", `History (${history?.total || 0})`],
              ].map(([k, lbl]) => (
                <button key={k} type="button" className={`chip${tab === k ? " on" : ""}`} onClick={() => { setTab(k); setError(""); setNotice(""); }}>
                  {lbl}
                </button>
              ))}
            </div>
            <div className="row" style={{ gap: 6 }}>
              <Pill status={detail.is_active ? "ok" : "warn"}>{detail.is_active ? "Active" : "Draft only"}</Pill>
              {detail.published_version_no && <Pill status="ok">Published v{detail.published_version_no}</Pill>}
            </div>
          </div>

          <div ref={mapEl} className="zone-map" aria-label="Zone boundary map" />

          {notice && <div className="notice">{notice}</div>}
          {error && <div className="error">{error}</div>}

          {tab === "overview" && (
            <div className="stack">
              <div className="grid g2">
                <Card title="Currently Published">
                  {detail.published_version ? (
                    <dl className="facts">
                      <dt>Version</dt><dd>v{detail.published_version.version_no} <Pill status="ok">published</Pill></dd>
                      <dt>Source</dt><dd>{detail.published_version.source_type}</dd>
                      <dt>Published at</dt><dd>{fmtWhen(detail.published_version.published_at) || "—"}</dd>
                      <dt>Wards</dt><dd>{detail.published_version.ward_codes?.length ? detail.published_version.ward_codes.join(", ") : "Custom polygon"}</dd>
                    </dl>
                  ) : (
                    <div className="muted">No published boundary yet. Create, approve, and publish a draft to activate this zone.</div>
                  )}
                </Card>

                <Card title="Latest Draft / Pending Approval">
                  {draft ? (
                    <div className="stack">
                      <dl className="facts">
                        <dt>Version</dt><dd>v{draft.version_no} <Pill status={STATUS_PILL[draft.status]}>{draft.status}</Pill></dd>
                        <dt>Source</dt><dd>{draft.source_type}</dd>
                        <dt>Lock version</dt><dd className="num">{draft.lock_version}</dd>
                        <dt>Created</dt><dd>{fmtWhen(draft.created_at)}</dd>
                      </dl>
                      {overlapInfo?.has_overlap && (
                        <div className="error">
                          <b>Overlap detected:</b> overlaps with{" "}
                          {overlapInfo.conflicts.map((c) => `Zone ${c.zone_no} (${c.name})`).join(", ")}.
                          <label className="row" style={{ marginTop: 6, gap: 6 }}>
                            <input type="checkbox" checked={overrideConfirm} onChange={(e) => setOverrideConfirm(e.target.checked)} />
                            <span>Confirm explicit overlap override</span>
                          </label>
                          {overrideConfirm && (
                            <input
                              style={{ marginTop: 6, width: "100%" }}
                              placeholder="Reason for overlap override (recorded in audit log)"
                              value={overrideReason}
                              onChange={(e) => setOverrideReason(e.target.value)}
                            />
                          )}
                        </div>
                      )}
                      <div className="row">
                        {draft.status === "draft" && (
                          <>
                            <button
                              type="button"
                              className="btn primary sm"
                              disabled={busy || (overlapInfo?.has_overlap && !overrideConfirm)}
                              onClick={() => runAction(
                                () => api(`/zones/${zoneId}/boundaries/${draft.id}/approve`, {
                                  method: "POST",
                                  body: { lock_version: draft.lock_version, confirm_overlap_override: overrideConfirm, override_reason: overrideReason },
                                }),
                                `Approved v${draft.version_no}.`
                              )}
                            >
                              Approve Draft
                            </button>
                            <button
                              type="button"
                              className="btn danger sm"
                              disabled={busy}
                              onClick={() => runAction(() => api(`/zones/${zoneId}/boundaries/${draft.id}`, { method: "DELETE" }), `Deleted draft v${draft.version_no}.`)}
                            >
                              Delete Draft
                            </button>
                          </>
                        )}
                        {draft.status === "approved" && (
                          <button
                            type="button"
                            className="btn primary sm"
                            disabled={busy || (overlapInfo?.has_overlap && !overrideConfirm)}
                            onClick={() => runAction(
                              () => api(`/zones/${zoneId}/boundaries/${draft.id}/publish`, {
                                method: "POST",
                                body: { lock_version: draft.lock_version, confirm_overlap_override: overrideConfirm, override_reason: overrideReason },
                              }),
                              `Published v${draft.version_no} as active boundary.`
                            )}
                          >
                            Publish Approved Boundary
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="muted">No active draft. Use Draw Polygon, Import GeoJSON, or GIS Wards to create one.</div>
                  )}
                </Card>
              </div>
            </div>
          )}

          {tab === "draw" && (
            <div className="stack">
              <p className="small muted" style={{ margin: 0 }}>
                Click on the map to add vertices to polygon part {activePart + 1}. Drag any green dot to adjust a vertex.
              </p>
              <div className="row between">
                <div className="row">
                  <button type="button" className="btn sm" onClick={() => setParts((p) => { const n = p.map((x) => [...x]); n[activePart]?.pop(); return n; })}>
                    Undo vertex
                  </button>
                  <button type="button" className="btn sm" onClick={() => { setParts((p) => [...p, []]); setActivePart(parts.length); }}>
                    Add polygon part ({parts.length})
                  </button>
                  <button type="button" className="btn sm" onClick={() => { setParts([[]]); setActivePart(0); }}>
                    Clear
                  </button>
                </div>
                <button type="button" className="btn primary sm" disabled={busy} onClick={saveDrawnDraft}>
                  {draft?.status === "draft" ? `Update Draft v${draft.version_no}` : "Save New Draft"}
                </button>
              </div>
            </div>
          )}

          {tab === "import" && (
            <div className="stack">
              <label className="field">
                <span>GeoJSON file (Polygon, MultiPolygon, Feature, or FeatureCollection · WGS84)</span>
                <input type="file" accept=".geojson,.json,application/geo+json,application/json" onChange={handleImportFile} />
              </label>
              {importFile && <div className="small muted">Selected file: <b>{importFile}</b></div>}
              <div>
                <button type="button" className="btn primary sm" disabled={busy || !importJson} onClick={saveImportedDraft}>
                  Save Imported GeoJSON as Draft
                </button>
              </div>
            </div>
          )}

          {tab === "gis" && (
            <div className="stack">
              <div className="notice">
                Administrative GIS ward boundaries are reference data only, not verified PRIDE operational boundaries.
              </div>
              <div className="grid g2">
                <label className="field">
                  <span>GIS Dataset</span>
                  <select value={datasetId} onChange={(e) => { setDatasetId(e.target.value); setSelectedWards([]); }}>
                    {datasets.map((d) => <option key={d.id} value={d.id}>{d.label} ({d.ward_count} wards)</option>)}
                  </select>
                </label>
                <label className="field">
                  <span>Search wards</span>
                  <input type="search" value={wardQuery} onChange={(e) => setWardQuery(e.target.value)} placeholder="Ward name or number" />
                </label>
              </div>
              <div className="ward-list">
                {wards.length ? wards.map((w) => (
                  <label key={w.code} className="ward-item">
                    <input
                      type="checkbox"
                      checked={selectedWards.includes(w.code)}
                      onChange={(e) => setSelectedWards((prev) => (e.target.checked ? [...prev, w.code] : prev.filter((x) => x !== w.code)))}
                    />
                    <span><b>Ward {w.code}</b> · {w.name}</span>
                  </label>
                )) : <div className="muted small">No wards match your filter.</div>}
              </div>
              <div className="row between">
                <span className="small muted">{selectedWards.length} ward(s) selected</span>
                <button type="button" className="btn primary sm" disabled={busy || !selectedWards.length} onClick={saveWardDraft}>
                  Create Draft from Selected Wards
                </button>
              </div>
              <details>
                <summary className="small" style={{ cursor: "pointer" }}>Upload updated GIS GeoJSON dataset</summary>
                <div className="row" style={{ marginTop: 8 }}>
                  <input placeholder="Dataset label (optional)" value={gisUploadLabel} onChange={(e) => setGisUploadLabel(e.target.value)} />
                  <input type="file" accept=".geojson,.json" onChange={handleGisUpload} disabled={busy} />
                </div>
              </details>
            </div>
          )}

          {tab === "history" && (
            <div className="stack">
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Version</th><th>Status</th><th>Source</th><th>Created</th><th>Published</th><th /></tr></thead>
                  <tbody>
                    {history?.items?.map((v) => (
                      <tr key={v.id}>
                        <td><b>v{v.version_no}</b></td>
                        <td><Pill status={STATUS_PILL[v.status]}>{v.status}</Pill></td>
                        <td>{v.source_type}{v.ward_codes?.length ? ` (${v.ward_codes.length} wards)` : ""}</td>
                        <td className="small muted">{fmtWhen(v.created_at)}</td>
                        <td className="small muted">{fmtWhen(v.published_at) || "—"}</td>
                        <td className="row">
                          <button
                            type="button"
                            className="btn sm"
                            onClick={() => api(`/zones/${zoneId}/boundaries/${v.id}`).then(setPreviewVer).catch((e) => setError(e.message))}
                          >
                            Preview
                          </button>
                          <button
                            type="button"
                            className="btn sm"
                            disabled={busy}
                            onClick={() => runAction(() => api(`/zones/${zoneId}/boundaries/${v.id}/rollback`, { method: "POST", body: {} }), `Rolled back v${v.version_no} into a new draft.`)}
                          >
                            Rollback to Draft
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Card title="Audit Log (Zone Changes)" tight>
                {auditRows.length ? (
                  <div className="table-wrap">
                    <table>
                      <thead><tr><th>When</th><th>User</th><th>Details</th></tr></thead>
                      <tbody>
                        {auditRows.map((a) => (
                          <tr key={a.id}>
                            <td className="small muted">{fmtWhen(a.at)}</td>
                            <td className="small">{a.name}</td>
                            <td className="small">{a.detail}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : <div className="empty">No recorded audit events for this zone yet.</div>}
              </Card>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
