import psycopg
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only, current_user
from ..schemas import BlockedIn, Status, StatusIn, TaskIn, MoveIn
from .projects import find_project
from ..notify import admins, members, notify

router = APIRouter(prefix="/api", tags=["tasks"])

SELECT = ("SELECT t.*, p.name AS project_name, u.name AS assignee_name FROM tasks t "
          "JOIN projects p ON p.id=t.project_id LEFT JOIN users u ON u.id=t.assignee_id")


def find_task(db: psycopg.Connection, task_id: int, user: dict) -> dict:
    row = db.execute(SELECT + " WHERE t.id=%s", (task_id,)).fetchone()
    if not row or (user["role"] != "admin" and row["assignee_id"] != user["id"]):
        raise HTTPException(404, "Task not found")
    return dict(row)


def clear_if_done(db, task_id: int) -> None:
    db.execute("UPDATE tasks SET blocked_reason=NULL, blocked_at=NULL "
               "WHERE id=%s AND status='completed'", (task_id,))


def check_assignee(db, project: dict, assignee_id: int | None) -> None:
    if assignee_id is not None and assignee_id not in [m["id"] for m in project["members"]]:
        raise HTTPException(422, "Assignee must be a member of the project")


@router.get("/tasks")
def list_tasks(project_id: int | None = None, status: Status | None = None,
               assignee_id: int | None = None, q: str = "",
               sort: Literal["created", "priority"] = "created",
               priority: Literal["1", "2", "3"] | None = None,
               flag: Literal["overdue", "blocked"] | None = None,
               user=Depends(current_user), db: psycopg.Connection = Depends(get_db)):
    if project_id is not None:
        find_project(db, project_id, user)
    if user["role"] != "admin":
        assignee_id = user["id"]  # employees only ever see their own tasks
    where, args = [], []
    for column, value in (("t.project_id", project_id), ("t.status", status),
                          ("t.assignee_id", assignee_id), ("t.priority", priority and int(priority))):
        if value is not None:
            where.append(f"{column}=%s")
            args.append(value)
    if q.strip():
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(t.title ILIKE %s ESCAPE '\\' OR t.description ILIKE %s ESCAPE '\\')")
        args += [f"%{term}%"] * 2
    if flag == "overdue":
        where.append("t.due_date < %s AND t.status != 'completed'")
        args.append(date.today())
    elif flag == "blocked":
        where.append("t.blocked_reason IS NOT NULL")
    if project_id is None:
        where.append("p.archived_at IS NULL")
    sql = SELECT + (" WHERE " + " AND ".join(where) if where else "")
    order = "t.priority DESC, t.id DESC" if sort == "priority" else "t.created_at DESC, t.id DESC"
    return [dict(r) for r in db.execute(f"{sql} ORDER BY {order}", args)]

def check_due(new: date | None, old: date | None = None) -> None:
    if new and new != old and new < date.today():
        raise HTTPException(422, "Due date cannot be in the past")

@router.post("/projects/{project_id}/tasks", status_code=201)
def create_task(project_id: int, body: TaskIn, user=Depends(admin_only), db=Depends(get_db)):
    check_due(body.due_date)
    check_assignee(db, find_project(db, project_id, user), body.assignee_id)
    new_id = db.execute(
        "INSERT INTO tasks (project_id,title,description,status,priority,assignee_id,due_date) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
        (project_id, body.title, body.description, body.status, body.priority,
         body.assignee_id, body.due_date)).fetchone()["id"]
    notify(db, [body.assignee_id], user["id"], f'You were assigned "{body.title}"')
    return find_task(db, new_id, user)


@router.put("/tasks/{task_id}")
def update_task(task_id: int, body: TaskIn, user=Depends(admin_only), db=Depends(get_db)):
    old = find_task(db, task_id, user)
    check_due(body.due_date, old["due_date"])
    check_assignee(db, find_project(db, old["project_id"], user), body.assignee_id)
    db.execute("UPDATE tasks SET title=%s,description=%s,status=%s,priority=%s,assignee_id=%s,"
               "due_date=%s WHERE id=%s",
               (body.title, body.description, body.status, body.priority, body.assignee_id,
                body.due_date, task_id))
    clear_if_done(db, task_id)
    if body.assignee_id != old["assignee_id"]:
        notify(db, [body.assignee_id], user["id"], f'You were assigned "{body.title}"')
    elif body.status != old["status"]:
        notify(db, [body.assignee_id, *admins(db)], user["id"],
               f'"{body.title}" is now {body.status.replace("_", " ")}')
    elif any(old[key] != value for key, value in body.model_dump().items()):
        notify(db, [body.assignee_id], user["id"], f'"{body.title}" was updated')
    return find_task(db, task_id, user)


def check_approval(user: dict, old_status: str, new_status: str) -> None:
    if user["role"] != "admin" and "completed" in (old_status, new_status):
        raise HTTPException(403, "Move the task to Review. Only the admin can complete or reopen it")

@router.patch("/tasks/{task_id}/status")
def update_status(task_id: int, body: StatusIn, user=Depends(current_user), db=Depends(get_db)):
    old = find_task(db, task_id, user)
    check_approval(user, old["status"], body.status)
    db.execute("UPDATE tasks SET status=%s WHERE id=%s", (body.status, task_id))
    clear_if_done(db, task_id)
    if body.status != old["status"]:
        notify(db, [old["assignee_id"], *admins(db)], user["id"],
               f'{user["name"]} changed "{old["title"]}" to {body.status.replace("_", " ")}')
    return find_task(db, task_id, user)


@router.patch("/tasks/{task_id}/blocked")
def set_blocked(task_id: int, body: BlockedIn, user=Depends(current_user), db=Depends(get_db)):
    task = find_task(db, task_id, user)
    if task["status"] == "completed" and body.reason:
        raise HTTPException(422, "A completed task cannot be blocked")
    db.execute("UPDATE tasks SET blocked_reason=%s, blocked_at="
               "CASE WHEN %s::text IS NULL THEN NULL ELSE CURRENT_TIMESTAMP END WHERE id=%s",
               (body.reason, body.reason, task_id))
    if body.reason:
        notify(db, members(db, task["project_id"]) + admins(db), user["id"],
               f'{user["name"]} raised an issue on "{task["title"]}": {body.reason}')
    return find_task(db, task_id, user)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, user=Depends(admin_only), db=Depends(get_db)):
    find_task(db, task_id, user)
    db.execute("DELETE FROM tasks WHERE id=%s", (task_id,))

@router.patch("/tasks/{task_id}/move")
def move_task(task_id: int, body: MoveIn, user=Depends(current_user), db=Depends(get_db)):
    task = find_task(db, task_id, user)  # employees: own tasks only
    check_approval(user, task["status"], body.status)
    with db.transaction():
        # Lock the project so two moves cannot reorder it at once.
        db.execute("SELECT id FROM projects WHERE id=%s FOR UPDATE", (task["project_id"],))
        ids = [r["id"] for r in db.execute(
            "SELECT id FROM tasks WHERE project_id=%s AND status=%s AND id<>%s "
            "ORDER BY board_position, id DESC", (task["project_id"], body.status, task_id))]
        if body.before_id is None:
            ids.append(task_id)
        else:
            find_task(db, body.before_id, user)
            if body.before_id not in ids:
                raise HTTPException(422, "That card is not in this column")
            ids.insert(ids.index(body.before_id), task_id)
        db.execute("UPDATE tasks SET status=%s WHERE id=%s", (body.status, task_id))
        for position, each in enumerate(ids):
            db.execute("UPDATE tasks SET board_position=%s WHERE id=%s", (position, each))
        clear_if_done(db, task_id)
    if body.status != task["status"]:
        notify(db, [task["assignee_id"], *admins(db)], user["id"],
               f'{user["name"]} moved "{task["title"]}" to {body.status.replace("_", " ")}')
    return find_task(db, task_id, user)