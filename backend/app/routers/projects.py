import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only, current_user
from ..schemas import ProjectIn

router = APIRouter(prefix="/api/projects", tags=["projects"])


def find_project(db: sqlite3.Connection, project_id: int, user: dict) -> dict:
    """Return the project with its members, or 404 if missing or not visible."""
    row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    members = [dict(m) for m in db.execute(
        "SELECT u.id, u.name FROM project_members pm JOIN users u ON u.id=pm.user_id "
        "WHERE pm.project_id=? ORDER BY u.name", (project_id,))]
    if not row or (user["role"] != "admin" and user["id"] not in [m["id"] for m in members]):
        raise HTTPException(404, "Project not found")
    total, done = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(status='completed'), 0) FROM tasks WHERE project_id=?",
        (project_id,)).fetchone()
    percent = round(100 * done / total) if total else 0
    return {**dict(row), "members": members, "task_count": total, "percent_done": percent}


def set_members(db: sqlite3.Connection, project_id: int, ids: list[int]) -> None:
    db.execute("DELETE FROM project_members WHERE project_id=?", (project_id,))
    for user_id in set(ids):
        if not db.execute("SELECT 1 FROM users WHERE id=? AND role='employee'", (user_id,)).fetchone():
            raise HTTPException(422, f"Employee {user_id} does not exist")
        db.execute("INSERT INTO project_members VALUES (?,?)", (project_id, user_id))
    # Anyone removed from the project is also unassigned from its tasks.
    db.execute("UPDATE tasks SET assignee_id=NULL WHERE project_id=? AND assignee_id NOT IN "
               "(SELECT user_id FROM project_members WHERE project_id=?)", (project_id, project_id))


@router.get("")
def list_projects(user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    sql, args = "SELECT id FROM projects", ()
    if user["role"] != "admin":
        sql = "SELECT project_id FROM project_members WHERE user_id=?"
        args = (user["id"],)
    ids = [r[0] for r in db.execute(sql + " ORDER BY 1 DESC", args)]
    return [find_project(db, i, user) for i in ids]


@router.get("/{project_id}")
def get_project(project_id: int, user=Depends(current_user),
                db: sqlite3.Connection = Depends(get_db)):
    return find_project(db, project_id, user)


@router.post("", status_code=201)
def create_project(body: ProjectIn, user=Depends(admin_only),
                   db: sqlite3.Connection = Depends(get_db)):
    db.execute("BEGIN")  # closing without COMMIT rolls back
    cur = db.execute("INSERT INTO projects (name, description) VALUES (?,?)",
                     (body.name, body.description))
    set_members(db, cur.lastrowid, body.member_ids)
    db.execute("COMMIT")
    return find_project(db, cur.lastrowid, user)


@router.put("/{project_id}")
def update_project(project_id: int, body: ProjectIn, user=Depends(admin_only),
                   db: sqlite3.Connection = Depends(get_db)):
    find_project(db, project_id, user)
    db.execute("BEGIN")
    db.execute("UPDATE projects SET name=?, description=? WHERE id=?",
               (body.name, body.description, project_id))
    set_members(db, project_id, body.member_ids)
    db.execute("COMMIT")
    return find_project(db, project_id, user)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, user=Depends(admin_only),
                   db: sqlite3.Connection = Depends(get_db)):
    find_project(db, project_id, user)
    db.execute("DELETE FROM projects WHERE id=?", (project_id,))
