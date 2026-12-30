from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from ..database import connect, get_db
from ..deps import admin_only, current_user
from ..notify import admins, members, notify
from ..schemas import Input
from .comments import CommentIn
from .projects import find_project
from .tasks import find_task

router = APIRouter(prefix="/api", tags=["issues"])

Severity = Literal["critical", "high", "medium", "low"]
Status = Literal["open", "in_progress", "resolved", "closed"]
NEXT = {"open": ["in_progress", "resolved", "closed"], "in_progress": ["open", "resolved"],
        "resolved": ["closed", "open"], "closed": ["open"]}
SELECT = ("SELECT i.*, r.name AS reporter, a.name AS assignee, t.title AS task_title FROM issues i "
          "LEFT JOIN users r ON r.id=i.reporter_id LEFT JOIN users a ON a.id=i.assignee_id "
          "LEFT JOIN tasks t ON t.id=i.task_id")


class IssueIn(Input):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field("", max_length=2000)
    severity: Severity = "medium"
    assignee_id: int | None = None
    task_id: int | None = None


class IssueUpdate(Input):
    severity: Severity | None = None
    assignee_id: int | None = None


class IssueStatus(Input):
    status: Status


def setup() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS issues (
              id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
              project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
              task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
              title TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '',
              reporter_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
              assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
              severity TEXT NOT NULL CHECK (severity IN ('critical','high','medium','low')),
              status TEXT NOT NULL DEFAULT 'open'
                  CHECK (status IN ('open','in_progress','resolved','closed')),
              created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS issue_events (
              id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
              issue_id INTEGER NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
              user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
              kind TEXT NOT NULL CHECK (kind IN ('comment','activity')),
              body TEXT NOT NULL,
              created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")


def log(db, issue_id: int, user: dict, body: str, kind: str = "activity") -> None:
    db.execute("INSERT INTO issue_events (issue_id,user_id,kind,body) VALUES (%s,%s,%s,%s)",
               (issue_id, user["id"], kind, body))
    db.execute("UPDATE issues SET updated_at=CURRENT_TIMESTAMP WHERE id=%s", (issue_id,))


def tell(db, issue: dict, user: dict, ids: list, message: str) -> None:
    allowed = set(admins(db) + members(db, issue["project_id"]))
    notify(db, [i for i in ids if i in allowed], user["id"], message)


def writable(db, project_id: int, user: dict) -> dict:
    project = find_project(db, project_id, user)
    if project["archived_at"]:
        raise HTTPException(409, "This project is archived")
    return project


def check_member(project: dict, user_id: int | None) -> None:
    if user_id is not None and user_id not in [m["id"] for m in project["members"]]:
        raise HTTPException(422, "Assignee must be a member of the project")


def find_issue(db, issue_id: int, user: dict) -> dict:
    issue = db.execute(SELECT + " WHERE i.id=%s", (issue_id,)).fetchone()
    if not issue:
        raise HTTPException(404, "Issue not found")
    find_project(db, issue["project_id"], user)  # members only
    return issue


def may_move(issue: dict, user: dict, new: str) -> bool:
    if new not in NEXT[issue["status"]]:
        return False
    owner = "reporter_id" if new == "closed" or issue["status"] in ("resolved", "closed") else "assignee_id"
    return user["role"] == "admin" or issue[owner] == user["id"]


@router.get("/projects/{project_id}/issues")
def list_issues(project_id: int, status: Status | None = None, severity: Severity | None = None,
                user=Depends(current_user), db=Depends(get_db)):
    find_project(db, project_id, user)
    where, args = ["i.project_id=%s"], [project_id]
    for column, value in (("i.status", status), ("i.severity", severity)):
        if value:
            where.append(f"{column}=%s")
            args.append(value)
    return db.execute(
        SELECT + " WHERE " + " AND ".join(where) +
        " ORDER BY array_position(ARRAY['critical','high','medium','low'], i.severity), i.id DESC",
        args).fetchall()


@router.post("/projects/{project_id}/issues", status_code=201)
def raise_issue(project_id: int, body: IssueIn, user=Depends(current_user), db=Depends(get_db)):
    project = writable(db, project_id, user)
    check_member(project, body.assignee_id)
    if body.task_id is not None and find_task(db, body.task_id, user)["project_id"] != project_id:
        raise HTTPException(422, "That task belongs to another project")
    with db.transaction():
        issue_id = db.execute(
            "INSERT INTO issues (project_id,task_id,title,description,reporter_id,assignee_id,severity) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (project_id, body.task_id, body.title, body.description, user["id"],
             body.assignee_id, body.severity)).fetchone()["id"]
        log(db, issue_id, user, "Raised the issue")
        issue = find_issue(db, issue_id, user)
        tell(db, issue, user, admins(db) + members(db, project_id),
             f'{user["name"]} raised a {body.severity} issue: "{body.title}"')
        if body.assignee_id:
            tell(db, issue, user, [body.assignee_id], f'You were assigned the issue "{body.title}"')
    return issue


@router.get("/issues/{issue_id}")
def get_issue(issue_id: int, user=Depends(current_user), db=Depends(get_db)):
    issue = find_issue(db, issue_id, user)
    issue["actions"] = [s for s in NEXT[issue["status"]] if may_move(issue, user, s)]
    issue["events"] = db.execute(
        "SELECT e.*, u.name FROM issue_events e LEFT JOIN users u ON u.id=e.user_id "
        "WHERE issue_id=%s ORDER BY e.id", (issue_id,)).fetchall()
    return issue


@router.patch("/issues/{issue_id}", status_code=204)
def update_issue(issue_id: int, body: IssueUpdate, user=Depends(admin_only), db=Depends(get_db)):
    issue = find_issue(db, issue_id, user)
    project = writable(db, issue["project_id"], user)
    with db.transaction():
        if body.severity and body.severity != issue["severity"]:
            db.execute("UPDATE issues SET severity=%s WHERE id=%s", (body.severity, issue_id))
            log(db, issue_id, user, f"Changed severity to {body.severity}")
        if "assignee_id" in body.model_fields_set and body.assignee_id != issue["assignee_id"]:
            check_member(project, body.assignee_id)
            db.execute("UPDATE issues SET assignee_id=%s WHERE id=%s", (body.assignee_id, issue_id))
            name = next((m["name"] for m in project["members"] if m["id"] == body.assignee_id), "nobody")
            log(db, issue_id, user, f"Assigned to {name}")
            tell(db, issue, user, [body.assignee_id], f'You were assigned the issue "{issue["title"]}"')


@router.patch("/issues/{issue_id}/status", status_code=204)
def change_status(issue_id: int, body: IssueStatus, user=Depends(current_user), db=Depends(get_db)):
    issue = find_issue(db, issue_id, user)
    writable(db, issue["project_id"], user)
    if not may_move(issue, user, body.status):
        raise HTTPException(403, "You cannot make that status change")
    label = body.status.replace("_", " ")
    with db.transaction():
        db.execute("UPDATE issues SET status=%s WHERE id=%s", (body.status, issue_id))
        log(db, issue_id, user, f"Changed status to {label}")
        tell(db, issue, user, [issue["reporter_id"], issue["assignee_id"], *admins(db)],
             f'Issue "{issue["title"]}" is now {label}')


@router.post("/issues/{issue_id}/comments", status_code=201)
def comment(issue_id: int, body: CommentIn, user=Depends(current_user), db=Depends(get_db)):
    issue = find_issue(db, issue_id, user)
    writable(db, issue["project_id"], user)
    log(db, issue_id, user, body.body, "comment")
    tell(db, issue, user, [issue["reporter_id"], issue["assignee_id"], *admins(db)],
         f'{user["name"]} commented on issue "{issue["title"]}"')
    return {"ok": True}
    