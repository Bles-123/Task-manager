import { useEffect, useState } from "react";
import Login from "./Login.jsx";
import Dashboard from "./Dashboard.jsx";
import Projects from "./Projects.jsx";
import Tasks from "./Tasks.jsx";
import Employees from "./Employees.jsx";
import Notifications from "./Notifications.jsx";
import Board from "./Board.jsx";
import Archive from "./Archive.jsx";
import Issues from "./Issues.jsx";
import Password from "./Password.jsx";

export default function App() {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem("user") || "null"));
  const [tab, setTab] = useState("Dashboard");

  // Reload when another tab logs in or out.
  useEffect(() => {
    const sync = (e) => (e.key === null || e.key === "user") && location.reload();
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);

  if (!user) return <Login onLogin={setUser} />;
  const admin = user.role === "admin";
  const tabs = ["Dashboard", "Projects", "Tasks", "Board", "Issues",
    ...(admin ? ["Employees", "Archive"] : ["Password"])];
  const logout = () => {
    localStorage.clear();
    setUser(null);
    setTab("Dashboard");
  };
  return (
    <div className={`layout ${user.role}`}>
      <aside>
        <strong>{admin ? "Admin panel" : "Employee panel"}</strong>
        <nav>
          {tabs.map((t) => (
            <button key={t} aria-current={t === tab} onClick={() => setTab(t)}>{t}</button>
          ))}
        </nav>
        <span>{user.name}</span>
        <button onClick={logout}>Log out</button>
      </aside>
      <main>
        <Notifications />
        {tab === "Dashboard" && <Dashboard />}
        {tab === "Projects" && <Projects admin={admin} />}
        {tab === "Tasks" && <Tasks admin={admin} />}
        {tab === "Board" && <Board admin={admin} />}
        {tab === "Issues" && <Issues admin={admin} />}
        {tab === "Employees" && <Employees />}
        {tab === "Archive" && <Archive />}
        {tab === "Password" && <Password />}
      </main>
    </div>
  );
}