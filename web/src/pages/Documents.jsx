import { useEffect, useRef, useState } from "react";
import { api, openFile, upload } from "../api.js";
import { Card, fmtWhen, Modal, Pill, usePoll } from "../ui.jsx";

const ACCEPT = ".pdf,.doc,.docx,.odt,.rtf,.txt,.md,.csv,.xls,.xlsx,.ods,.ppt,.pptx,.odp,.png,.jpg,.jpeg,.gif,.webp,.svg,.bmp,.tif,.tiff";
const PREVIEW = (mime) => mime === "application/pdf" || mime.startsWith("image/") || mime.startsWith("text/");

export const size = (n) => (n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`);
function kind(d) {
  const ext = d.filename.split(".").pop().toLowerCase();
  return { pdf: "PDF", doc: "Word", docx: "Word", odt: "Word", rtf: "Word", xls: "Excel", xlsx: "Excel", ods: "Excel", csv: "CSV",
    ppt: "PowerPoint", pptx: "PowerPoint", odp: "PowerPoint", txt: "Text", md: "Text" }[ext] || (d.mime.startsWith("image/") ? "Image" : ext.toUpperCase());
}

/** Document library for admins. Published documents will later feed the AI knowledge base; drafts never do. */
export function Documents() {
  const [tab, setTab] = useState("all");
  const [q, setQ] = useState("");
  const [list, reload] = usePoll(() => api(tab === "deleted" ? "/documents?deleted=true" : `/documents${tab === "all" ? "" : `?status=${tab}`}`), 15000, [tab]);
  const [adding, setAdding] = useState(false);
  const [open, setOpen] = useState(null);
  const rows = (list?.rows || []).filter((d) => !q || `${d.title} ${d.description} ${d.filename}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h2>Documents</h2>
          <p>Upload Word, PDF, Excel, PowerPoint, text and image files. Only published documents will be used for the AI knowledge base; drafts are kept but never used.</p>
        </div>
        <button className="btn primary" onClick={() => setAdding(true)}>Upload document</button>
      </div>
      <div className="toolbar">
        <div className="chips">
          {[["all", "All"], ["published", "Published"], ["draft", "Drafts"], ["deleted", "Deleted"]].map(([k, l]) => (
            <button key={k} className={`chip${tab === k ? " on" : ""}`} onClick={() => setTab(k)}>
              {l}{list && k !== "all" ? ` (${list.counts[k]})` : ""}
            </button>
          ))}
        </div>
        <input id="doc-search" type="search" placeholder="Title, description, file" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <Card tight>
        <div className="table-wrap"><table>
          <thead><tr><th>Document</th><th>File</th><th>Status</th><th>Uploaded</th><th>Last changed</th></tr></thead>
          <tbody>{rows.map((d) => (
            <tr key={d.id} className="click" onClick={() => setOpen(d.id)}>
              <td><b>{d.title}</b><div className="sub">{d.description || <span className="muted">No description</span>}</div></td>
              <td className="small">{d.filename}<div className="sub">{kind(d)} · {size(d.size)}{d.version > 1 ? ` · version ${d.version}` : ""}</div></td>
              <td>{d.deleted_at ? <Pill status="cancelled">Deleted</Pill> : <Pill status={d.status === "published" ? "ok" : "draft"}>{d.status === "published" ? "Published" : "Draft"}</Pill>}</td>
              <td className="small">{d.created_by}<div className="sub">{fmtWhen(d.created_at)}</div></td>
              <td className="small muted">{fmtWhen(d.updated_at)}</td>
            </tr>
          ))}</tbody>
        </table></div>
        {list && !rows.length && <div className="empty">{tab === "deleted" ? "Nothing deleted." : "No documents here yet."}</div>}
      </Card>
      {adding && <UploadForm onClose={() => setAdding(false)} onSaved={(d) => { setAdding(false); reload(); setOpen(d.id); }} />}
      {open && <DocumentPanel id={open} onClose={() => setOpen(null)} onChange={reload} />}
    </main>
  );
}

function FilePicker({ file, setFile }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  return (
    <div className={`drop${over ? " over" : ""}`} onClick={() => input.current.click()}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]); }}>
      <input ref={input} id="doc-file" type="file" accept={ACCEPT} hidden onChange={(e) => e.target.files[0] && setFile(e.target.files[0])} />
      {file ? <span><b>{file.name}</b> · {size(file.size)}</span> : <span>Drop a file here, or <u>choose one</u></span>}
      <span className="small muted">Word, PDF, Excel, PowerPoint, text or images. Up to 25 MB. No video or audio.</span>
    </div>
  );
}

function UploadForm({ onClose, onSaved }) {
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [status, setStatus] = useState("draft");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save() {
    setError("");
    if (file && file.size > 25 * 1024 * 1024) return setError("The file is larger than 25 MB.");
    setBusy(true);
    try {
      const form = new FormData();
      form.append("title", title);
      form.append("description", desc);
      form.append("status", status);
      form.append("file", file);
      onSaved(await upload("/documents", form));
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return (
    <Modal title="Upload document" onClose={onClose}>
      <label className="field"><span>Title</span><input id="doc-title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Pickup SOP for collectors" /></label>
      <label className="field"><span>Description</span><textarea id="doc-desc" rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="What it is and who it's for" /></label>
      <div className="field"><span>Attachment</span><FilePicker file={file} setFile={setFile} /></div>
      <div className="field"><span>Status</span>
        <div className="chips">
          <button type="button" className={`chip${status === "draft" ? " on" : ""}`} onClick={() => setStatus("draft")}>Draft</button>
          <button type="button" className={`chip${status === "published" ? " on" : ""}`} onClick={() => setStatus("published")}>Published</button>
        </div>
        <span className="help">Drafts are saved but not used further. Published documents will be used for the AI knowledge base.</span>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="row">
        <button className="btn primary" disabled={busy || !title.trim() || !file} onClick={save}>{busy ? "Uploading…" : "Upload"}</button>
        <button className="btn" onClick={onClose}>Cancel</button>
      </div>
    </Modal>
  );
}

function DocumentPanel({ id, onClose, onChange }) {
  const [d, setD] = useState(null);
  const [edit, setEdit] = useState(false);
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [file, setFile] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { api(`/documents/${id}`).then(setD).catch((e) => setError(e.message)); }, [id]);
  if (!d) return <Modal title="Document" onClose={onClose}><p>{error || "Loading…"}</p></Modal>;

  async function run(fn) {
    setError("");
    try { const r = await fn(); if (r && r.id) setD(r); onChange(); return r; } catch (e) { setError(e.message); }
  }
  const saveText = () => run(() => api(`/documents/${d.id}`, { method: "PUT", body: { title, description: desc } })).then((r) => r && setEdit(false));
  const replace = () => run(() => { const f = new FormData(); f.append("file", file); return upload(`/documents/${d.id}/file`, f); }).then((r) => r && setFile(null));

  return (
    <Modal title={d.title} onClose={onClose}>
      <div className="row" style={{ gap: 6 }}>
        {d.deleted_at ? <Pill status="cancelled">Deleted</Pill> : <Pill status={d.status === "published" ? "ok" : "draft"}>{d.status === "published" ? "Published" : "Draft"}</Pill>}
        <span className="small muted">{d.filename} · {kind(d)} · {size(d.size)} · version {d.version}</span>
      </div>
      {edit ? (
        <>
          <label className="field"><span>Title</span><input id="edit-title" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label className="field"><span>Description</span><textarea id="edit-desc" rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
          <div className="row"><button className="btn primary" onClick={saveText}>Save</button><button className="btn" onClick={() => setEdit(false)}>Cancel</button></div>
        </>
      ) : <p style={{ margin: 0 }}>{d.description || <span className="muted">No description.</span>}</p>}
      {d.duplicates.length > 0 && <div className="notice">The same file is also uploaded as: {d.duplicates.join(", ")}.</div>}
      <div className="row">
        {PREVIEW(d.mime) && <button className="btn" onClick={() => openFile(`/documents/${d.id}/download`, d.filename, true).catch((e) => setError(e.message))}>Open</button>}
        <button className="btn" onClick={() => openFile(`/documents/${d.id}/download`, d.filename, false).catch((e) => setError(e.message))}>Download</button>
        {!d.deleted_at && !edit && <button className="btn" onClick={() => { setTitle(d.title); setDesc(d.description); setEdit(true); }}>Edit details</button>}
        {!d.deleted_at && (d.status === "draft"
          ? <button className="btn primary" onClick={() => run(() => api(`/documents/${d.id}/status`, { method: "POST", body: { status: "published" } }))}>Publish</button>
          : <button className="btn" onClick={() => run(() => api(`/documents/${d.id}/status`, { method: "POST", body: { status: "draft" } }))}>Move to draft</button>)}
        {d.deleted_at
          ? <button className="btn primary" onClick={() => run(() => api(`/documents/${d.id}/restore`, { method: "POST" }))}>Restore</button>
          : <button className="btn danger" onClick={() => setConfirmDelete(true)}>Delete</button>}
      </div>
      {confirmDelete && (
        <div className="error stack" style={{ gap: 8 }}>
          <span>Delete “{d.title}”? It will be hidden and left out of the AI knowledge base. You can restore it from Deleted.</span>
          <div className="row">
            <button className="btn danger" onClick={() => run(() => api(`/documents/${d.id}`, { method: "DELETE" })).then(() => { setConfirmDelete(false); onClose(); })}>Delete</button>
            <button className="btn" onClick={() => setConfirmDelete(false)}>Keep it</button>
          </div>
        </div>
      )}
      {!d.deleted_at && (
        <div className="field"><span>Replace the file</span>
          <FilePicker file={file} setFile={setFile} />
          {file && <div className="row"><button className="btn primary sm" onClick={replace}>Upload as version {d.version + 1}</button><button className="btn sm" onClick={() => setFile(null)}>Cancel</button></div>}
        </div>
      )}
      {error && <div className="error">{error}</div>}
      {d.versions.length > 1 && (
        <div>
          <div className="small muted" style={{ marginBottom: 4 }}>Earlier versions</div>
          {d.versions.slice(1).map((v) => (
            <div key={v.version} className="row between small" style={{ padding: "3px 0" }}>
              <span>Version {v.version}: {v.filename} · {size(v.size)} · {v.uploaded_by}, {fmtWhen(v.uploaded_at)}</span>
              <button className="linkbtn" onClick={() => openFile(`/documents/${d.id}/download?version=${v.version}`, v.filename, false)}>Download</button>
            </div>
          ))}
        </div>
      )}
      <div>
        <div className="small muted" style={{ marginBottom: 4 }}>History</div>
        <ul className="timeline">{d.history.map((h, i) => <li key={i}><div>{h.action}</div><div className="when">{fmtWhen(h.at)} · {h.actor}</div></li>)}</ul>
      </div>
    </Modal>
  );
}
