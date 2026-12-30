import { useCallback, useEffect, useState } from "react";
import { api, formData, LABELS, PRIORITY, day } from "./api.js";
import Flags from "./Flags.jsx";
import Comments from "./Comments.jsx";
import Attachments from "./Attachments.jsx";

const options = (map) => Object.entries(map).map(([v, t]) => <option key={v} value={v}>{t}</option>);

export default function Tasks({ admin, project, onChange }) {
  const [tasks, setTasks] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [projects, setProjects] = useState([]);
  const [filters, setFilters] = useState({ q: "", status: "", priority: "", flag: "", assignee_id: "", sort: "created" });
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const fail = (e) => setError(e.message);

  const load = useCallback(() => {
    const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v));
    if (project) params.set("project_id", project.id);
    return api(`/tasks?${params}`).then((t) => { setTasks(t); setError(""); }).catch(fail);
  }, [filters, project?.id]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!admin) return;
    api("/employees").then(setEmployees).catch(fail);
    api("/projects").then(setProjects).catch(fail);
  }, [admin]);

  const filter = (key) => (e) => setFilters({ ...filters, [key]: e.target.value });
  const act = (promise) => promise.then(() => { setEditing(null); onChange?.(); return load(); }).catch(fail);

  function save(e) {
    e.preventDefault();
    const f = formData(e);
    const body = { ...f, priority: Number(f.priority), assignee_id: Number(f.assignee_id) || null, due_date: f.due_date || null };
    act(editing.id ? api(`/tasks/${editing.id}`, "PUT", body)
      : api(`/projects/${project.id}/tasks`, "POST", body));
  }

  // Only members of the task's project can be assigned.
  const members = (project || projects.find((p) => p.id === editing?.project_id))?.members || [];

  return (
    <section>
      <div className="row">
        <input placeholder="Search tasks" aria-label="Search tasks" value={filters.q} onChange={filter("q")} />
        <select aria-label="Status" value={filters.status} onChange={filter("status")}>
          <option value="">All statuses</option>{options(LABELS)}
        </select>
        <select aria-label="Priority filter" value={filters.priority} onChange={filter("priority")}>
          <option value="">All priorities</option>{options(PRIORITY)}
        </select>
        {admin && (
          <select aria-label="Employee" value={filters.assignee_id} onChange={filter("assignee_id")}>
            <option value="">All employees</option>
            {employees.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
        )}
        <select aria-label="Flag" value={filters.flag} onChange={filter("flag")}>
          <option value="">Any flag</option>
          <option value="overdue">Overdue</option>
          <option value="blocked">Blocked</option>
        </select>
        <select aria-label="Sort" value={filters.sort} onChange={filter("sort")}>
          <option value="created">Newest first</option>
          <option value="priority">Highest priority</option>
        </select>
        {admin && project && <button className="primary" onClick={() => setEditing({ priority: 2 })}>New task</button>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {editing && (
        <form className="card" key={editing.id || "new"} onSubmit={save}>
          <input name="title" placeholder="Task title" defaultValue={editing.title} required />
          <textarea name="description" placeholder="Description" defaultValue={editing.description} />
          <div className="row">
            <select name="status" aria-label="Task status" defaultValue={editing.status}>{options(LABELS)}</select>
            <select name="priority" aria-label="Priority" defaultValue={editing.priority}>{options(PRIORITY)}</select>
            <select name="assignee_id" aria-label="Assignee" defaultValue={editing.assignee_id || ""}>
              <option value="">Unassigned</option>
              {members.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
            </select>
            <input type="date" name="due_date" aria-label="Due date" defaultValue={editing.due_date || ""}
              min={[new Date().toLocaleDateString("en-CA"), editing.due_date].filter(Boolean).sort()[0]} />
            <button className="primary">Save task</button>
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </form>
      )}
      {!tasks.length && <p>No tasks to show.</p>}
      {tasks.map((t) => (
        <article className={`card task p${t.priority}`} key={t.id}>
          <div>
            <b>{t.title}</b>
            <p>{t.description}</p>
            <small>{t.project_name}, {PRIORITY[t.priority]} priority, {t.assignee_name || "unassigned"}. Created {day(t.created_at)}</small>
            <Flags t={t} />
            <Comments taskId={t.id} />
            <Attachments projectId={t.project_id} taskId={t.id} />

          </div>
          <div className="row">
            <select aria-label={`Status of ${t.title}`} value={t.status}
              disabled={!admin && t.status === "completed"}
              onChange={(e) => act(api(`/tasks/${t.id}/status`, "PATCH", { status: e.target.value }))}>
              {Object.entries(LABELS).map(([v, label]) => (
                <option key={v} value={v} disabled={!admin && v === "completed"}>{label}</option>
              ))}
            </select>
            {t.status !== "completed" && (
              <button onClick={() => {
                const reason = t.blocked_reason ? null : prompt("What is blocking this task?")?.trim();
                if (t.blocked_reason || reason) act(api(`/tasks/${t.id}/blocked`, "PATCH", { reason }));
              }}>{t.blocked_reason ? "Unblock" : "I'm stuck"}</button>
            )}
            {admin && <button onClick={() => setEditing(t)}>Edit</button>}
            {admin && (
              <button onClick={() => confirm("Delete this task?") && act(api(`/tasks/${t.id}`, "DELETE"))}>Delete</button>
            )}
          </div>
        </article>
      ))}
    </section>
  );
}