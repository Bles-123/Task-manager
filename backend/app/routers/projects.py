import psycopg

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only, current_user
from ..schemas import ProjectIn

router = APIRouter(prefix="/api/projects", tags=["projects"])


def find_project(db: psycopg.Connection, project_id: int, user: dict) -> dict:
    """Return the project with its members, or 404 if missing or not visible."""
    row = db.execute("SELECT * FROM projects WHERE id=%s", (project_id,)).fetchone()
    members = [dict(m) for m in db.execute(
        "SELECT u.id, u.name FROM project_members pm JOIN users u ON u.id=pm.user_id "
        "WHERE pm.project_id=%s ORDER BY u.name", (project_id,))]
    if not row or (user["role"] != "admin" and user["id"] not in [m["id"] for m in members]):
        raise HTTPException(404, "Project not found")
    stats = db.execute(
        "SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE status='completed') AS done "
        "FROM tasks WHERE project_id=%s", (project_id,)).fetchone()
    total, done = stats["total"], stats["done"]
    percent = round(100 * done / total) if total else 0
    return {**dict(row), "members": members, "task_count": total, "percent_done": percent}


def set_members(db: psycopg.Connection, project_id: int, ids: list[int]) -> None:
    db.execute("DELETE FROM project_members WHERE project_id=%s", (project_id,))
    for user_id in set(ids):
        if not db.execute("SELECT 1 FROM users WHERE id=%s AND role='employee'", (user_id,)).fetchone():
            raise HTTPException(422, f"Employee {user_id} does not exist")
        db.execute("INSERT INTO project_members VALUES (%s,%s)", (project_id, user_id))
    # Anyone removed from the project is also unassigned from its tasks.
    db.execute("UPDATE tasks SET assignee_id=NULL WHERE project_id=%s AND assignee_id NOT IN "
               "(SELECT user_id FROM project_members WHERE project_id=%s)", (project_id, project_id))


@router.get("")
def list_projects(user=Depends(current_user), db: psycopg.Connection = Depends(get_db)):
    sql, args = "SELECT id AS pid FROM projects", ()
    if user["role"] != "admin":
        sql = "SELECT project_id AS pid FROM project_members WHERE user_id=%s"
        args = (user["id"],)
    ids = [r["pid"] for r in db.execute(sql + " ORDER BY 1 DESC", args)]
    found = [find_project(db, i, user) for i in ids]
    return [p for p in found if not p["archived_at"]]


@router.get("/{project_id}")
def get_project(project_id: int, user=Depends(current_user),
                db: psycopg.Connection = Depends(get_db)):
    return find_project(db, project_id, user)


@router.post("", status_code=201)
def create_project(body: ProjectIn, user=Depends(admin_only),
                   db: psycopg.Connection = Depends(get_db)):
    with db.transaction():
        new_id = db.execute("INSERT INTO projects (name, description) VALUES (%s,%s) RETURNING id",
                            (body.name, body.description)).fetchone()["id"]
        set_members(db, new_id, body.member_ids)
    return find_project(db, new_id, user)


@router.put("/{project_id}")
def update_project(project_id: int, body: ProjectIn, user=Depends(admin_only),
                   db: psycopg.Connection = Depends(get_db)):
    if find_project(db, project_id, user)["archived_at"]:
        raise HTTPException(409, "This project is archived")
    with db.transaction():
        db.execute("UPDATE projects SET name=%s, description=%s WHERE id=%s",
                   (body.name, body.description, project_id))
        set_members(db, project_id, body.member_ids)
    return find_project(db, project_id, user)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, user=Depends(admin_only),
                   db: psycopg.Connection = Depends(get_db)):
    find_project(db, project_id, user)
    db.execute("DELETE FROM projects WHERE id=%s", (project_id,))