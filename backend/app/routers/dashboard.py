from fastapi import APIRouter, Depends

from ..database import get_db
from ..deps import current_user

router = APIRouter(prefix="/api", tags=["dashboard"])

ACTIVE = "SELECT id FROM projects WHERE archived_at IS NULL"


@router.get("/dashboard")
def dashboard(user=Depends(current_user), db=Depends(get_db)):
    admin = user["role"] == "admin"
    args = () if admin else (user["id"],)
    projects = db.execute(
        f"SELECT COUNT(*) AS n FROM ({ACTIVE}) p" if admin else
        f"SELECT COUNT(*) AS n FROM project_members WHERE user_id=%s AND project_id IN ({ACTIVE})",
        args).fetchone()["n"]
    mine = "" if admin else " AND assignee_id=%s"
    counts = {"todo": 0, "in_progress": 0, "review": 0, "completed": 0}
    counts.update({r["status"]: r["n"] for r in db.execute(
        f"SELECT status, COUNT(*) AS n FROM tasks WHERE project_id IN ({ACTIVE}){mine} "
        "GROUP BY status", args)})
    by_employee = db.execute(
        "SELECT u.id, u.name, COUNT(t.id) AS tasks, "
        "COUNT(*) FILTER (WHERE t.status='completed') AS completed FROM users u "
        f"LEFT JOIN tasks t ON t.assignee_id=u.id AND t.project_id IN ({ACTIVE}) "
        "WHERE u.role='employee' GROUP BY u.id ORDER BY tasks DESC, u.name"
    ).fetchall() if admin else []
    return {"projects": projects, "tasks": sum(counts.values()), **counts,
            "by_employee": by_employee}