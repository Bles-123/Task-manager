import { useState } from "react";
import Login from "./Login.jsx";
import Dashboard from "./Dashboard.jsx";
import Projects from "./Projects.jsx";
import Tasks from "./Tasks.jsx";
import Employees from "./Employees.jsx";
import Notifications from "./Notifications.jsx";
import Board from "./Board.jsx";
import Archive from "./Archive.jsx";

export default function App() {
  const [user, setUser] = useState(() => JSON.parse(sessionStorage.getItem("user") || "null"));
  const [tab, setTab] = useState("Dashboard");
  if (!user) return <Login onLogin={setUser} />;
  const admin = user.role === "admin";
  const tabs = ["Dashboard", "Projects", "Tasks", "Board", ...(admin ? ["Employees", "Archive"] : [])];
    const logout = () => {
    sessionStorage.clear();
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
        {tab === "Employees" && <Employees />}
        {tab === "Archive" && <Archive />}
      </main>
    </div>
  );
}