import { useEffect, useState } from "react";
import { api, day, LABELS } from "./api.js";

export default function Archive() {
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState({});
  const [error, setError] = useState("");
  const fail = (e) => setError(e.message);
  const load = () => api("/archived-projects").then(setProjects).catch(fail);
  useEffect(() => { load(); }, []);

  const show = (id) => api(`/tasks?project_id=${id}`)
    .then((list) => setTasks((old) => ({ ...old, [id]: list }))).catch(fail);
  const restore = (id) => api(`/projects/${id}/restore`, "PATCH").then(load).catch(fail);

  return (
    <>
      <h2>Archived projects</h2>
      {error && <p className="error">{error}</p>}
      {!projects.length && <p>Nothing archived.</p>}
      {projects.map((p) => (
        <div className="card" key={p.id}>
          <b>{p.name}</b>
          <small className="block">Archived by {p.archived_by_name || "unknown"} on {day(p.archived_at)}</small>
          <div className="row">
            <button onClick={() => show(p.id)}>View tasks</button>
            <button onClick={() => restore(p.id)}>Restore</button>
          </div>
          {tasks[p.id]?.map((t) => <p key={t.id}>{t.title} ({LABELS[t.status]})</p>)}
          {tasks[p.id]?.length === 0 && <p>No tasks.</p>}
        </div>
      ))}
    </>
  );
}