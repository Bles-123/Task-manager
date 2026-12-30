import { useEffect, useState } from "react";
import { api, day } from "./api.js";

export default function Notifications() {
  const [data, setData] = useState({ unread: 0, items: [] });
  const [open, setOpen] = useState(false);
  const load = () => api("/notifications").then(setData).catch(() => {});

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  const send = (path, method) => api(path, method).then(load).catch((e) => alert(e.message));

  return (
    <div className="bell">
      <button aria-label={`Notifications, ${data.unread} unread`} onClick={() => setOpen(!open)}>
        🔔{data.unread > 0 && <b className="badge">{data.unread}</b>}
      </button>
      {open && (
        <div className="card panel">
          {data.items.length > 0 && (
            <div className="row">
              <button className="plain" onClick={() => send("/notifications/read-all", "PATCH")}>Mark all as read</button>
              <button className="plain" onClick={() =>
                confirm("Clear all notifications?") && send("/notifications", "DELETE")}>Clear all</button>
            </div>
          )}
          {!data.items.length && <p>No notifications.</p>}
          {data.items.map((n) => (
            <div className={n.is_read ? "note" : "note unread"} key={n.id}>
              {n.message}
              <small className="block">{day(n.created_at)}</small>
              <div className="row">
                {n.is_read
                  ? <span className="tick">✔ Read</span>
                  : <button className="plain" onClick={() => send(`/notifications/${n.id}/read`, "PATCH")}>Mark as read</button>}
                <button className="plain" onClick={() => send(`/notifications/${n.id}`, "DELETE")}>Clear</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}