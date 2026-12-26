import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only, current_user
from ..schemas import Status, StatusIn, TaskIn
from .projects import find_project

router = APIRouter(prefix="/api", tags=["tasks"])

SELECT = ("SELECT t.*, p.name AS project_name, u.name AS assignee_name FROM tasks t "
          "JOIN projects p ON p.id=t.project_id LEFT JOIN users u ON u.id=t.assignee_id")


def find_task(db: sqlite3.Connection, task_id: int, user: dict) -> dict:
    row = db.execute(SELECT + " WHERE t.id=?", (task_id,)).fetchone()
    if not row or (user["role"] != "admin" and row["assignee_id"] != user["id"]):
        raise HTTPException(404, "Task not found")
    return dict(row)


def check_assignee(db, project: dict, assignee_id: int | None) -> None:
    if assignee_id is not None and assignee_id not in [m["id"] for m in project["members"]]:
        raise HTTPException(422, "Assignee must be a member of the project")


@router.get("/tasks")
def list_tasks(project_id: int | None = None, status: Status | None = None,
               assignee_id: int | None = None, q: str = "",
               sort: Literal["created", "priority"] = "created",
               priority: Literal["1", "2", "3"] | None = None,
               user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    if project_id is not None:
        find_project(db, project_id, user)
    if user["role"] != "admin":
        assignee_id = user["id"]  # employees only ever see their own tasks
    where, args = [], []
    for column, value in (("t.project_id", project_id), ("t.status", status),
                          ("t.assignee_id", assignee_id), ("t.priority", priority)):
        if value is not None:
            where.append(f"{column}=?")
            args.append(value)
    if q.strip():
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(t.title LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\')")
        args += [f"%{term}%"] * 2
    sql = SELECT + (" WHERE " + " AND ".join(where) if where else "")
    order = "t.priority DESC, t.id DESC" if sort == "priority" else "t.created_at DESC, t.id DESC"
    return [dict(r) for r in db.execute(f"{sql} ORDER BY {order}", args)]


@router.post("/projects/{project_id}/tasks", status_code=201)
def create_task(project_id: int, body: TaskIn, user=Depends(admin_only),
                db: sqlite3.Connection = Depends(get_db)):
    check_assignee(db, find_project(db, project_id, user), body.assignee_id)
    cur = db.execute(
        "INSERT INTO tasks (project_id,title,description,status,priority,assignee_id) "
        "VALUES (?,?,?,?,?,?)",
        (project_id, body.title, body.description, body.status, body.priority, body.assignee_id))
    return find_task(db, cur.lastrowid, user)


@router.put("/tasks/{task_id}")
def update_task(task_id: int, body: TaskIn, user=Depends(admin_only),
                db: sqlite3.Connection = Depends(get_db)):
    task = find_task(db, task_id, user)
    check_assignee(db, find_project(db, task["project_id"], user), body.assignee_id)
    db.execute("UPDATE tasks SET title=?,description=?,status=?,priority=?,assignee_id=? WHERE id=?",
               (body.title, body.description, body.status, body.priority, body.assignee_id, task_id))
    return find_task(db, task_id, user)


@router.patch("/tasks/{task_id}/status")
def update_status(task_id: int, body: StatusIn, user=Depends(current_user),
                  db: sqlite3.Connection = Depends(get_db)):
    find_task(db, task_id, user)
    db.execute("UPDATE tasks SET status=? WHERE id=?", (body.status, task_id))
    return find_task(db, task_id, user)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, user=Depends(admin_only),
                db: sqlite3.Connection = Depends(get_db)):
    find_task(db, task_id, user)
    db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
