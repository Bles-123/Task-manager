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

  const read = (path) => api(path, "PATCH").then(load);

  return (
    <div className="bell">
      <button className="plain" aria-label={`Notifications, ${data.unread} unread`} onClick={() => setOpen(!open)}>
        🔔{data.unread > 0 && <b className="badge">{data.unread}</b>}
      </button>
      {open && (
        <div className="card panel">
          <button className="plain" onClick={() => read("/notifications/read-all")}>Mark all as read</button>
          {!data.items.length && <p>No notifications yet.</p>}
          {data.items.map((n) => (
            <div className={n.is_read ? "note" : "note unread"} key={n.id}>
              {n.message}
              <small className="block">{day(n.created_at)}</small>
              {n.is_read
                ? <span className="tick">✔ Read</span>
                : <button className="plain" onClick={() => read(`/notifications/${n.id}/read`)}>Mark as read</button>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}