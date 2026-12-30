from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import current_user

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(user=Depends(current_user), db=Depends(get_db)):
    items = db.execute("SELECT * FROM notifications WHERE user_id=%s ORDER BY id DESC LIMIT 100",
                       (user["id"],)).fetchall()
    unread = db.execute("SELECT COUNT(*) AS n FROM notifications WHERE user_id=%s AND NOT is_read",
                        (user["id"],)).fetchone()["n"]
    return {"unread": unread, "items": items}


@router.patch("/read-all", status_code=204)
def read_all(user=Depends(current_user), db=Depends(get_db)):
    db.execute("UPDATE notifications SET is_read=TRUE WHERE user_id=%s", (user["id"],))


@router.patch("/{notification_id}/read", status_code=204)
def read_one(notification_id: int, user=Depends(current_user), db=Depends(get_db)):
    cur = db.execute("UPDATE notifications SET is_read=TRUE WHERE id=%s AND user_id=%s",
                     (notification_id, user["id"]))
    if not cur.rowcount:
        raise HTTPException(404, "Notification not found")

@router.delete("", status_code=204)
def clear_all(user=Depends(current_user), db=Depends(get_db)):
    db.execute("DELETE FROM notifications WHERE user_id=%s", (user["id"],))


@router.delete("/{notification_id}", status_code=204)
def clear_one(notification_id: int, user=Depends(current_user), db=Depends(get_db)):
    cur = db.execute("DELETE FROM notifications WHERE id=%s AND user_id=%s",
                     (notification_id, user["id"]))
    if not cur.rowcount:
        raise HTTPException(404, "Notification not found")