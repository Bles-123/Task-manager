import psycopg

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..deps import admin_only, current_user
from ..schemas import EmployeeIn, Login, PasswordIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["users"])


@router.post("/login")
def login(body: Login, db: psycopg.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM users WHERE lower(username)=lower(%s)", (body.username.strip(),)).fetchone()
    if not row or row["role"] != body.role or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Wrong username or password for this panel")
    return {"token": create_token(row["id"]),
            "user": {k: row[k] for k in ("id", "name", "username", "role")}}


@router.get("/me")
def me(user=Depends(current_user)):
    return user


@router.get("/employees", dependencies=[Depends(admin_only)])
def list_employees(db: psycopg.Connection = Depends(get_db)):
    rows = db.execute("SELECT id, name, username FROM users WHERE role='employee' ORDER BY name")
    return [dict(r) for r in rows]


@router.post("/employees", status_code=201, dependencies=[Depends(admin_only)])
def create_employee(body: EmployeeIn, db: psycopg.Connection = Depends(get_db)):
    try:
        cur = db.execute(
            "INSERT INTO users (name, username, password_hash, role) VALUES (%s,%s,%s,'employee') RETURNING id",
            (body.name, body.username, hash_password(body.password)))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "That username is taken")
    return {"id": cur.fetchone()["id"], "name": body.name, "username": body.username}

@router.put("/me/password", status_code=204)
def change_password(body: PasswordIn, user=Depends(current_user), db=Depends(get_db)):
    row = db.execute("SELECT password_hash FROM users WHERE id=%s", (user["id"],)).fetchone()
    if not verify_password(body.current_password, row["password_hash"]):
        raise HTTPException(400, "Current password is wrong")
    if body.new_password == body.current_password:
        raise HTTPException(400, "Choose a different password")
    db.execute("UPDATE users SET password_hash=%s WHERE id=%s",
               (hash_password(body.new_password), user["id"]))