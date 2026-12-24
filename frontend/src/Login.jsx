import { useState } from "react";
import { api, formData } from "./api.js";

export default function Login({ onLogin }) {
  const [role, setRole] = useState("employee");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    try {
      const { token, user } = await api("/login", "POST", { ...formData(e), role });
      sessionStorage.setItem("token", token);
      sessionStorage.setItem("user", JSON.stringify(user));
      onLogin(user);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className={`login card ${role}`} onSubmit={submit}>
      <h1>Task Manager</h1>
      <div className="row">
        {["employee", "admin"].map((r) => (
          <button type="button" key={r} aria-current={r === role} onClick={() => setRole(r)}>
            {r === "admin" ? "Admin login" : "Employee login"}
          </button>
        ))}
      </div>
      <input name="username" placeholder="Username" aria-label="Username" required />
      <input name="password" type="password" placeholder="Password" aria-label="Password" required />
      <button className="primary">Log in</button>
      {error && <p className="error" role="alert">{error}</p>}
    </form>
  );
}
