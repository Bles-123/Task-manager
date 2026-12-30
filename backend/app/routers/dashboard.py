import psycopg

from fastapi import APIRouter, Depends

from ..database import get_db
from ..deps import current_user

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(user=Depends(current_user), db: psycopg.Connection = Depends(get_db)):
    admin = user["role"] == "admin"
    args = () if admin else (user["id"],)
    projects = db.execute("SELECT COUNT(*) AS n FROM projects" if admin else
                          "SELECT COUNT(*) AS n FROM project_members WHERE user_id=%s", args).fetchone()["n"]
    counts = {"todo": 0, "in_progress": 0, "review": 0, "completed": 0}
    where = "" if admin else " WHERE assignee_id=%s"
    counts.update({r["status"]: r["n"] for r in db.execute(
        f"SELECT status, COUNT(*) AS n FROM tasks{where} GROUP BY status", args)})
    by_employee = [dict(r) for r in db.execute(
        "SELECT u.id, u.name, COUNT(t.id) AS tasks, "
        "COUNT(*) FILTER (WHERE t.status='completed') AS completed FROM users u LEFT JOIN tasks t ON t.assignee_id=u.id "
        "WHERE u.role='employee' GROUP BY u.id ORDER BY tasks DESC, u.name")] if admin else []
    return {"projects": projects, "tasks": sum(counts.values()), **counts,
            "by_employee": by_employee}
