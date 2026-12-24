import { useEffect, useState } from "react";
import { api } from "./api.js";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/dashboard").then(setData).catch((e) => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>Loading…</p>;
  const stats = [["Projects", data.projects], ["Total tasks", data.tasks], ["Pending (todo)", data.todo],
    ["In progress", data.in_progress], ["Completed", data.completed]];
  return (
    <>
      <div className="stats">
        {stats.map(([label, n]) => <div className="card" key={label}><b>{n}</b>{label}</div>)}
      </div>
      {data.by_employee.length > 0 && (
        <section className="card">
          <h2>Tasks per employee</h2>
          {data.by_employee.map((e, i) => (
            <label className="bar" key={i}>
              <span>{e.name}</span>
              <meter max={data.tasks || 1} value={e.tasks} />
              <span>{e.tasks}</span>
            </label>
          ))}
        </section>
      )}
    </>
  );
}
