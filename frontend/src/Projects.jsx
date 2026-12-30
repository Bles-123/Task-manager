import { useCallback, useEffect, useState } from "react";
import { api, formData, day } from "./api.js";
import Tasks from "./Tasks.jsx";
import Attachments from "./Attachments.jsx";

export default function Projects({ admin }) {
  const [projects, setProjects] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [openId, setOpenId] = useState(null);
  const [editing, setEditing] = useState(null); // null, {} for new, or a project
  const [error, setError] = useState("");

  const load = useCallback(() => api("/projects").then(setProjects).catch((e) => setError(e.message)), []);
  useEffect(() => {
    load();
    if (admin) api("/employees").then(setEmployees).catch((e) => setError(e.message));
  }, [admin, load]);

  async function save(e) {
    e.preventDefault();
    const member_ids = new FormData(e.target).getAll("member").map(Number);
    const { name, description } = formData(e);
    try {
      const id = editing.id;
      await api(id ? `/projects/${id}` : "/projects", id ? "PUT" : "POST", { name, description, member_ids });
      setEditing(null);
      setError("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(p) {
    if (!confirm(`Delete "${p.name}" and all its tasks?`)) return;
    try {
      await api(`/projects/${p.id}`, "DELETE");
      setOpenId(null);
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function archive(p) {
    if (!confirm(`Archive "${p.name}"? You can restore it later.`)) return;
    try {
      await api(`/projects/${p.id}/archive`, "PATCH");
      setOpenId(null);
      setEditing(null);
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  const open = projects.find((p) => p.id === openId);
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      {editing && (
        <form className="card" key={editing.id || "new"} onSubmit={save}>
          <input name="name" placeholder="Project name" defaultValue={editing.name} required />
          <textarea name="description" placeholder="Description" defaultValue={editing.description} />
          <fieldset>
            <legend>Assign employees</legend>
            {employees.map((u) => (
              <label key={u.id}>
                <input type="checkbox" name="member" value={u.id}
                  defaultChecked={editing.members?.some((m) => m.id === u.id)} /> {u.name}
              </label>
            ))}
            {!employees.length && "Add employees in the Employees tab first."}
          </fieldset>
          <div className="row">
            <button className="primary">Save project</button>
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </form>
      )}
      {open ? (
        <>
          <button onClick={() => { setOpenId(null); setEditing(null); }}>Back to projects</button>
          <h2>{open.name}</h2>
          <p>{open.description}</p>
          <p>Created {day(open.created_at)}. {open.percent_done}% completed, {100 - open.percent_done}% left.</p>
          <p>Members: {open.members.map((m) => m.name).join(", ") || "none yet"}</p>
          {admin && (
            <div className="row">
              <button onClick={() => setEditing(open)}>Edit project</button>
              <button onClick={() => remove(open)}>Delete project</button>
              <button onClick={() => archive(open)}>Archive project</button>
            </div>
          )}
          {/* The key reloads the task list when members change. */}
          <Attachments key={open.id} projectId={open.id} />
          <Tasks key={open.members.map((m) => m.id).join()} admin={admin} project={open} onChange={load} />
        </>
      ) : (
        <>
          {admin && <button className="primary" onClick={() => setEditing({})}>New project</button>}
          {!projects.length && <p>{admin ? "No projects yet. Create one." : "No projects assigned to you yet."}</p>}
          {projects.map((p) => (
            <button className="card item" key={p.id} onClick={() => { setOpenId(p.id); setEditing(null); }}>
              <b>{p.name}</b> {p.description}
              <small className="block">Created {day(p.created_at)}. {100 - p.percent_done}% left to complete.</small>
              <progress max="100" value={p.percent_done} aria-label="Completed" />
            </button>
          ))}
        </>
      )}
    </>
  );
}