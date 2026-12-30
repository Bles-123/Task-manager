from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only

router = APIRouter(prefix="/api", tags=["archive"])


@router.get("/archived-projects", dependencies=[Depends(admin_only)])
def archived(db=Depends(get_db)):
    return db.execute(
        "SELECT p.*, u.name AS archived_by_name FROM projects p "
        "LEFT JOIN users u ON u.id=p.archived_by "
        "WHERE p.archived_at IS NOT NULL ORDER BY p.archived_at DESC").fetchall()


@router.patch("/projects/{project_id}/archive", status_code=204)
def archive(project_id: int, user=Depends(admin_only), db=Depends(get_db)):
    cur = db.execute("UPDATE projects SET archived_at=CURRENT_TIMESTAMP, archived_by=%s "
                     "WHERE id=%s AND archived_at IS NULL", (user["id"], project_id))
    if not cur.rowcount:
        raise HTTPException(404, "Active project not found")


@router.patch("/projects/{project_id}/restore", status_code=204, dependencies=[Depends(admin_only)])
def restore(project_id: int, db=Depends(get_db)):
    cur = db.execute("UPDATE projects SET archived_at=NULL, archived_by=NULL "
                     "WHERE id=%s AND archived_at IS NOT NULL", (project_id,))
    if not cur.rowcount:
        raise HTTPException(404, "Archived project not found")