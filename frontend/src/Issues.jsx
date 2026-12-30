import { useEffect, useState } from "react";
import { api, formData } from "./api.js";

const SEVERITY = ["critical", "high", "medium", "low"];
const STATUS = { open: "Open", in_progress: "In Progress", resolved: "Resolved", closed: "Closed" };
const time = (s) => new Date(s).toLocaleString();
const opts = (list) => list.map(([v, t]) => <option key={v} value={v}>{t}</option>);

export default function Issues({ admin }) {
  const [projects, setProjects] = useState([]);
  const [pid, setPid] = useState("");
  const [filters, setFilters] = useState({ status: "", severity: "" });
  const [issues, setIssues] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [open, setOpen] = useState(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");
  const fail = (e) => setError(e.message);

  useEffect(() => {
    api("/projects").then((p) => { setProjects(p); setPid(p[0]?.id || ""); }).catch(fail);
  }, []);

  const load = () => {
    if (!pid) return;
    const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v));
    api(`/projects/${pid}/issues?${query}`).then(setIssues).catch(fail);
  };
  useEffect(load, [pid, filters]);
  useEffect(() => { if (pid) api(`/tasks?project_id=${pid}`).then(setTasks).catch(fail); }, [pid]);

  const show = (id) => api(`/issues/${id}`).then(setOpen).catch(fail);
  const act = (path, method, body) =>
    api(path, method, body).then(() => { setError(""); load(); return show(open.id); }).catch(fail);
  const members = projects.find((p) => p.id === Number(pid))?.members || [];
  const people = members.map((m) => [m.id, m.name]);
  const severities = SEVERITY.map((s) => [s, s]);

  function create(e) {
    e.preventDefault();
    const f = formData(e);
    api(`/projects/${pid}/issues`, "POST",
      { ...f, assignee_id: Number(f.assignee_id) || null, task_id: Number(f.task_id) || null })
      .then(() => { setAdding(false); setError(""); load(); }).catch(fail);
  }

  function comment(e) {
    e.preventDefault();
    const form = e.target;
    act(`/issues/${open.id}/comments`, "POST", formData(e)).then(() => form.reset());
  }

  return (
    <section>
      <div className="row">
        <select aria-label="Project" value={pid} onChange={(e) => { setPid(e.target.value); setOpen(null); }}>
          {opts(projects.map((p) => [p.id, p.name]))}
        </select>
        <select aria-label="Status" value={filters.status}
          onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
          <option value="">All statuses</option>{opts(Object.entries(STATUS))}
        </select>
        <select aria-label="Severity" value={filters.severity}
          onChange={(e) => setFilters({ ...filters, severity: e.target.value })}>
          <option value="">All severities</option>{opts(severities)}
        </select>
        <button className="primary" disabled={!pid} onClick={() => setAdding(!adding)}>Raise issue</button>
      </div>
      {error && <p className="error">{error}</p>}
      {adding && (
        <form className="card" onSubmit={create}>
          <input name="title" placeholder="Issue title" required maxLength="160" />
          <textarea name="description" placeholder="Description" maxLength="2000" />
          <select name="severity" aria-label="Severity" defaultValue="medium">{opts(severities)}</select>
          <select name="assignee_id" aria-label="Assignee"><option value="">Unassigned</option>{opts(people)}</select>
          <select name="task_id" aria-label="Task">
            <option value="">No linked task</option>{opts(tasks.map((t) => [t.id, t.title]))}
          </select>
          <button className="primary">Submit</button>
        </form>
      )}
      {!issues.length && <p>No issues.</p>}
      {issues.map((i) => (
        <div className="card" key={i.id}>
          <button onClick={() => (open?.id === i.id ? setOpen(null) : show(i.id))}>{i.title}</button>
          <small className="block">
            {i.severity}, {STATUS[i.status]}, reported by {i.reporter || "unknown"}, assigned to {i.assignee || "nobody"}
          </small>
          {open?.id === i.id && (
            <>
              <p>{open.description}</p>
              <small className="block">
                {open.task_title && `Task: ${open.task_title}. `}Created {time(open.created_at)}, updated {time(open.updated_at)}
              </small>
              <div className="row">
                {open.actions.map((s) => (
                  <button key={s} onClick={() => act(`/issues/${i.id}/status`, "PATCH", { status: s })}>
                    {s === "open" && ["resolved", "closed"].includes(open.status) ? "Reopen" : `Mark ${STATUS[s]}`}
                  </button>
                ))}
                {admin && (
                  <>
                    <select aria-label="Change severity" value={open.severity}
                      onChange={(e) => act(`/issues/${i.id}`, "PATCH", { severity: e.target.value })}>
                      {opts(severities)}
                    </select>
                    <select aria-label="Change assignee" value={open.assignee_id || ""}
                      onChange={(e) => act(`/issues/${i.id}`, "PATCH", { assignee_id: Number(e.target.value) || null })}>
                      <option value="">Unassigned</option>{opts(people)}
                    </select>
                  </>
                )}
              </div>
              <b>Comments and history</b>
              {open.events.map((e) => (
                <p key={e.id}>
                  <small>{time(e.created_at)}</small> <b>{e.name}</b>{e.kind === "comment" ? ": " : " "}{e.body}
                </p>
              ))}
              <form className="row" onSubmit={comment}>
                <input name="body" placeholder="Add a comment" required maxLength="500" />
                <button>Send</button>
              </form>
            </>
          )}
        </div>
      ))}
    </section>
  );
}