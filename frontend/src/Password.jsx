import { useState } from "react";
import { api, formData } from "./api.js";

export default function Password() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    const form = e.target;
    const { confirm_password, ...body } = formData(e);
    setMessage("");
    setError("");
    if (body.new_password !== confirm_password) return setError("New passwords don't match");
    try {
      await api("/me/password", "PUT", body);
      form.reset();
      setMessage("Password changed");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Change password</h2>
      <input type="password" name="current_password" placeholder="Current password" required />
      <input type="password" name="new_password" placeholder="New password (8+ characters)" minLength="8" required />
      <input type="password" name="confirm_password" placeholder="Confirm new password" minLength="8" required />
      <button className="primary">Update password</button>
      {message && <p className="tick">{message}</p>}
      {error && <p className="error">{error}</p>}
    </form>
  );
}