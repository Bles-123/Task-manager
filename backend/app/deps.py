"""Who is calling, and what may they do."""
import psycopg

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .database import get_db
from .security import read_token

bearer = HTTPBearer(auto_error=False)


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: psycopg.Connection = Depends(get_db)) -> dict:
    try:
        user_id = read_token(cred.credentials) if cred else None
    except jwt.InvalidTokenError:
        user_id = None
    row = db.execute("SELECT id, name, username, role FROM users WHERE id=%s",
                     (user_id,)).fetchone()
    if not row:
        raise HTTPException(401, "Please log in again")
    return dict(row)


def admin_only(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user
