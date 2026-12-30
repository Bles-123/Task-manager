import { useState } from "react";
import { api, day } from "./api.js";

async function send(path, options = {}) {
  const headers = { Authorization: `Bearer ${localStorage.getItem("token")}` };
  const res = await fetch("/api" + path, { ...options, headers });
  if (res.ok) return res;
  const data = await res.json().catch(() => ({}));
  throw new Error(data.detail || `Request failed (${res.status})`);
}

export default function Attachments({ projectId, taskId }) {
  const [files, setFiles] = useState(null); // null means closed
  const [error, setError] = useState("");
  const url = `/projects/${projectId}/attachments` + (taskId ? `?task_id=${taskId}` : "");
  const fail = (e) => setError(e.message);
  const load = () => api(url).then((list) => { setFiles(list); setError(""); }).catch(fail);
  const blobUrl = async (id) =>
    URL.createObjectURL(await (await send(`/attachments/${id}/file`)).blob());

  function upload(e) {
    const input = e.target;
    if (!input.files[0]) return;
    const body = new FormData();
    body.append("file", input.files[0]);
    send(url, { method: "POST", body }).then(load).catch(fail)
      .finally(() => { input.value = ""; });
  }

  async function download(f) {
    try {
      const link = document.createElement("a");
      link.href = await blobUrl(f.id);
      link.download = f.name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    } catch (e) {
      fail(e);
    }
  }

  async function preview(f) {
    const tab = window.open("", "_blank"); // open now, or the browser may block it
    if (!tab) return setError("Allow pop-ups for this site to preview files");
    tab.document.title = f.name;
    tab.document.body.textContent = "Loading…";
    try {
      const isImage = f.content_type.startsWith("image/");
      const view = tab.document.createElement(isImage ? "img" : "iframe");
      view.src = await blobUrl(f.id);
      view.style.cssText = isImage ? "max-width:100%" : "border:0;width:100%;height:95vh";
      tab.document.body.replaceChildren(view);
    } catch (e) {
      tab.document.body.textContent = e.message;
    }
  }

  return (
    <div>
      <button onClick={() => (files ? setFiles(null) : load())}>Attachments</button>
      {error && <p className="error">{error}</p>}
      {files && (
        <>
          <input type="file" accept=".png,.jpg,.jpeg,.gif,.webp,.pdf" onChange={upload} />
          {!files.length && <p>No files yet.</p>}
          {files.map((f) => (
            <div className="card" key={f.id}>
              <b>{f.name}</b>
              <small className="block">
                {f.content_type}, {Math.ceil(f.size / 1024)} KB, by {f.uploader || "unknown"} on {day(f.created_at)}
              </small>
              <div className="row">
                <button onClick={() => preview(f)}>Preview</button>
                <button onClick={() => download(f)}>Download</button>
                {f.can_delete && (
                  <button onClick={() => confirm("Delete this file?") &&
                    send(`/attachments/${f.id}`, { method: "DELETE" }).then(load).catch(fail)}>Delete</button>
                )}
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}