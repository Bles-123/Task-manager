def notify(db, user_ids, actor_id: int, message: str) -> None:
    """Save a notification for each user, except whoever did the action."""
    for user_id in set(user_ids) - {actor_id, None}:
        db.execute("INSERT INTO notifications (user_id, message) VALUES (%s,%s)",
                   (user_id, message))


def admins(db) -> list[int]:
    return [r["id"] for r in db.execute("SELECT id FROM users WHERE role='admin'")]


def members(db, project_id: int) -> list[int]:
    rows = db.execute("SELECT user_id FROM project_members WHERE project_id=%s", (project_id,))
    return [r["user_id"] for r in rows]