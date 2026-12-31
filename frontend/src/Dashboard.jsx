import { useEffect, useState } from "react";
import { api, day, LABELS, PRIORITY, isOverdue } from "./api.js";
import Flags from "./Flags.jsx";

const ProjectList = ({ items }) => items.length ? items.map((p) => (
  <div className="card" key={p.id}>
    <b>{p.name}</b>: {p.percent_done}% completed
    <progress max="100" value={p.percent_done} aria-label="Completed" />
  </div>
)) : <p>No projects.</p>;

const TaskList = ({ items }) => items.length ? items.map((t) => (
  <div className="card" key={t.id}>
    <b>{t.title}</b>
    <small className="block">
      <Flags t={t} />
      {t.project_name}, {LABELS[t.status]}, {PRIORITY[t.priority]} priority, {t.assignee_name || "unassigned"}. Created {day(t.created_at)}
    </small>
  </div>
)) : <p>No tasks.</p>;

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [view, setView] = useState(null); // a stat key, or an employee
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([api("/dashboard"), api("/projects"), api("/tasks")])
      .then(([d, p, t]) => { setData(d); setProjects(p); setTasks(t); })
      .catch((e) => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>Loading…</p>;

  const stats = [["projects", "Projects"], ["tasks", "Total tasks"], ["todo", "Pending (todo)"],
    ["in_progress", "In progress"],["review", "In review"], ["completed", "Completed"], ["overdue", "Overdue"], ["blocked", "Blocked"]];
  const flags = { overdue: tasks.filter(isOverdue), blocked: tasks.filter((t) => t.blocked_reason) };
  const person = typeof view === "object" ? view : null;

  return (
    <>
      <div className="stats">
        {stats.map(([key, label]) => (
          <button className="card" key={key} aria-pressed={view === key} onClick={() => setView(key)}>
            <b>{flags[key]?.length ?? data[key]}</b>{label}
          </button>
        ))}
      </div>
      {data.by_employee.length > 0 && (
        <section className="card">
          <h2>Tasks per employee</h2>
          {data.by_employee.map((e) => (
            <button className="card bar" key={e.id} onClick={() => setView(e)}>
              <span>{e.name}</span>
              <meter max={data.tasks || 1} value={e.tasks} />
              <span>{e.tasks}</span>
            </button>
          ))}
        </section>
      )}
      {view === "projects" && <ProjectList items={projects} />}
      {typeof view === "string" && view !== "projects" && (
        <TaskList items={tasks.filter((t) => view === "tasks" || t.status === view
          || flags[view]?.includes(t))} />
      )}
      {person && (
        <section>
          <h2>{person.name}</h2>
          <p>Work rating: {person.tasks ? `${Math.round((100 * person.completed) / person.tasks)}% (${person.completed} of ${person.tasks} tasks completed)` : "no tasks yet"}</p>
          <h3>Projects</h3>
          <ProjectList items={projects.filter((p) => p.members.some((m) => m.id === person.id))} />
          <h3>Assigned tasks</h3>
          <TaskList items={tasks.filter((t) => t.assignee_id === person.id)} />
        </section>
      )}
    </>
  );
}

