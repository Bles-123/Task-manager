import { useEffect, useState } from "react";
import { api, day, LABELS, PRIORITY, isOverdue } from "./api.js";
import Flags from "./Flags.jsx";

const COLORS = { todo: "#f59e0b", in_progress: "#0284c7", review: "#9333ea", completed: "#16a34a" };
const PRIORITY_COLORS = { 1: "#38bdf8", 2: "#f59e0b", 3: "#e11d48" };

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

const HBar = ({ label, value, max, color, text, onClick }) => (
  <button className="hbar" onClick={onClick}>
    <span>{label}</span>
    <span className="track"><i style={{ width: `${max ? (100 * value) / max : 0}%`, background: color }} /></span>
    <span>{text}</span>
  </button>
);

function StatusDonut({ data, onSelect }) {
  let end = 0;
  const slices = Object.keys(COLORS).map((key) => {
    const start = end;
    end += data.tasks ? (100 * data[key]) / data.tasks : 0;
    return `${COLORS[key]} ${start}% ${end}%`;
  });
  const done = data.tasks ? Math.round((100 * data.completed) / data.tasks) : 0;

  return (
    <div className="card">
      <h3>Tasks by status</h3>
      <div className="donut-wrap">
        <div className="donut" role="img" aria-label={`${done}% of tasks completed`}
          style={{ background: data.tasks ? `conic-gradient(${slices.join(", ")})` : "#e5e7f0" }}>
          <span><b>{done}%</b>done</span>
        </div>
        <div>
          {Object.keys(COLORS).map((key) => (
            <button className="legend" key={key} onClick={() => onSelect(key)}>
              <i style={{ background: COLORS[key] }} />{LABELS[key]}: {data[key]}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function PriorityChart({ tasks }) {
  const counts = [1, 2, 3].map((p) => tasks.filter((t) => t.priority === p).length);
  const max = Math.max(...counts, 1);

  return (
    <div className="card">
      <h3>Tasks by priority</h3>
      <div className="columns">
        {counts.map((n, i) => (
          <div key={i}>
            <b>{n}</b>
            <i style={{ height: `${(110 * n) / max}px`, background: PRIORITY_COLORS[i + 1] }} />
            <span>{PRIORITY[i + 1]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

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
    ["in_progress", "In progress"], ["review", "In review"], ["completed", "Completed"],
    ["overdue", "Overdue"], ["blocked", "Blocked"]];
  const flags = { overdue: tasks.filter(isOverdue), blocked: tasks.filter((t) => t.blocked_reason) };
  const person = view && typeof view === "object" ? view : null;
  const busiest = Math.max(...data.by_employee.map((e) => e.tasks), 1);

  return (
    <>
      <div className="stats">
        {stats.map(([key, label]) => (
          <button className="card" key={key} aria-pressed={view === key} onClick={() => setView(key)}>
            <b>{flags[key]?.length ?? data[key]}</b>{label}
          </button>
        ))}
      </div>

      <div className="charts">
        <StatusDonut data={data} onSelect={setView} />
        <PriorityChart tasks={tasks} />
      </div>

      <section className="card">
        <h3>Project progress</h3>
        {!projects.length && <p>No projects.</p>}
        {projects.map((p) => (
          <HBar key={p.id} label={p.name} value={p.percent_done} max={100} color="var(--accent)"
            text={`${p.percent_done}%`} onClick={() => setView("projects")} />
        ))}
      </section>

      {data.by_employee.length > 0 && (
        <section className="card">
          <h3>Tasks per employee</h3>
          <small>Bar shows assigned tasks. The label shows completed / assigned.</small>
          {data.by_employee.map((e) => (
            <HBar key={e.id} label={e.name} value={e.tasks} max={busiest} color="#7c3aed"
              text={`${e.completed}/${e.tasks}`} onClick={() => setView(e)} />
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



