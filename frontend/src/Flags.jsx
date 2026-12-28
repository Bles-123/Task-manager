import { day, isOverdue } from "./api.js";

export default function Flags({ t }) {
  return (
    <span className="block">
      {t.due_date && <span className={isOverdue(t) ? "error" : ""}>Due {t.due_date}{isOverdue(t) && " (overdue)"} </span>}
      {t.blocked_reason && <span className="error">Blocked since {day(t.blocked_at)}: {t.blocked_reason}</span>}
    </span>
  );
}
