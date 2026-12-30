import { useEffect, useState } from "react";
import { api, PRIORITY } from "./api.js";
import Flags from "./Flags.jsx";

const COLUMNS = { todo: "To Do", in_progress: "In Progress", review: "Review", completed: "Completed" };

export default function Board({ admin }) {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState("");
  const [assignee, setAssignee] = useState("");
  const [priority, setPriority] = useState("");
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/projects").then((list) => { setProjects(list); setProjectId(list[0]?.id || ""); })
      .catch((e) => setError(e.message));
  }, []);

  function load() {
    if (!projectId) return;
    const params = new URLSearchParams({ project_id: projectId });
    if (assignee) params.set("assignee_id", assignee);
    if (priority) params.set("priority", priority);
    api(`/tasks?${params}`)
      .then((list) => setTasks(list.sort((a, b) => a.board_position - b.board_position || b.id - a.id)))
      .catch((e) => setError(e.message));
  }
  useEffect(load, [projectId, assignee, priority]);

  const move = (id, status, beforeId = null) =>
    api(`/tasks/${id}/move`, "PATCH", { status, before_id: beforeId })
      .then(() => setError("")).catch((err) => setError(err.message)).finally(load);

    function drop(e, status, beforeId = null) {
    e.preventDefault();
    e.stopPropagation();
    const id = Number(e.dataTransfer.getData("text"));
    if (!id || id === beforeId) return;
    if (!admin && status === "completed") {
      if (tasks.find((t) => t.id === id)?.status === "completed") return;
      if (confirm("This needs admin approval. Send it to Review?")) move(id, "review");
      return;
    }
    move(id, status, beforeId);
  }

  const members = projects.find((p) => p.id === Number(projectId))?.members || [];

  return (
    <section>
      <div className="row">
        <select aria-label="Project" value={projectId}
          onChange={(e) => { setProjectId(e.target.value); setAssignee(""); }}>
          {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        {admin && (
          <select aria-label="Assignee" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
            <option value="">All assignees</option>
            {members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        )}
        <select aria-label="Priority" value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="">All priorities</option>
          {Object.entries(PRIORITY).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
        </select>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="board">
        {Object.entries(COLUMNS).map(([status, title]) => (
          <div className="column" key={status}
            onDragOver={(e) => e.preventDefault()} onDrop={(e) => drop(e, status)}>
            <b>{title} ({tasks.filter((t) => t.status === status).length})</b>
            {tasks.filter((t) => t.status === status).map((t) => (
              <div className="card" key={t.id} draggable
                onDragStart={(e) => e.dataTransfer.setData("text", t.id)}
                onDrop={(e) => drop(e, status, t.id)}>
                {t.title}
                <small className="block">{PRIORITY[t.priority]}, {t.assignee_name || "unassigned"}</small>
                <Flags t={t} />
                {admin && t.status === "review" && (
                  <div className="row">
                    <button onClick={() => move(t.id, "completed")}>Approve</button>
                    <button onClick={() => move(t.id, "in_progress")}>Send back</button>
                  </div>
                )}
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}