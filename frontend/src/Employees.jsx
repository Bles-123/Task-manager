import { useEffect, useState } from "react";
import { api, formData } from "./api.js";

export default function Employees() {
  const [list, setList] = useState([]);
  const [error, setError] = useState("");
  const load = () => api("/employees").then(setList).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function add(e) {
    e.preventDefault();
    const form = e.target;
    try {
      await api("/employees", "POST", formData(e));
      form.reset();
      setError("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <form className="card" onSubmit={add}>
        <input name="name" placeholder="Full name" required />
        <input name="username" placeholder="Username" minLength="3" required />
        <input name="password" type="password" placeholder="Password (8+ characters)" minLength="8" required />
        <button className="primary">Add employee</button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
      {list.map((u) => <div className="card" key={u.id}><b>{u.name}</b> @{u.username}</div>)}
    </>
  );
}
