import re

from fastapi import APIRouter, Depends
from pydantic import Field

from ..database import get_db
from ..deps import current_user
from ..notify import admins, members, notify
from ..schemas import Input
from .tasks import find_task

router = APIRouter(prefix="/api/tasks/{task_id}/comments", tags=["comments"])


class CommentIn(Input):
    body: str = Field(min_length=1, max_length=500)


@router.get("")
def list_comments(task_id: int, user=Depends(current_user), db=Depends(get_db)):
    find_task(db, task_id, user)
    return db.execute("SELECT c.*, u.name FROM task_comments c JOIN users u ON u.id=c.user_id "
                      "WHERE task_id=%s ORDER BY c.id", (task_id,)).fetchall()


@router.post("", status_code=201)
def add_comment(task_id: int, body: CommentIn, user=Depends(current_user), db=Depends(get_db)):
    task = find_task(db, task_id, user)
    db.execute("INSERT INTO task_comments (task_id, user_id, body) VALUES (%s,%s,%s)",
               (task_id, user["id"], body.body))
    names = [n.rstrip(".").lower() for n in re.findall(r"(?<!\w)@([\w.@-]+)", body.body)]
    allowed = set(admins(db) + members(db, task["project_id"]))
    rows = db.execute("SELECT id FROM users WHERE lower(username) = ANY(%s)", (names,))
    notify(db, [r["id"] for r in rows if r["id"] in allowed], user["id"],
           f'{user["name"]} mentioned you on "{task["title"]}": {body.body}')