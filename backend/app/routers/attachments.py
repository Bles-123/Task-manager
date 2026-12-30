import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..database import connect, get_db
from ..deps import current_user
from .projects import find_project
from .tasks import find_task

router = APIRouter(prefix="/api", tags=["attachments"])

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", Path(__file__).resolve().parents[2] / "uploads"))
MAX_BYTES = 5 * 1024 * 1024


def setup() -> None:
    """Create the folder and table, and remove files left by deleted tasks or projects."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS attachments (
              id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
              project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
              task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
              uploader_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
              name TEXT NOT NULL,
              content_type TEXT NOT NULL,
              size INTEGER NOT NULL,
              storage_key TEXT NOT NULL UNIQUE,
              created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
        keys = {r["storage_key"] for r in db.execute("SELECT storage_key FROM attachments")}
    for path in UPLOAD_DIR.iterdir():
        if path.is_file() and path.name not in keys:
            path.unlink()


def detect_type(data: bytes) -> tuple[str, str] | None:
    """Decide the type from the file's first bytes, not its name."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif", ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf", ".pdf"
    return None


def check_access(db, project_id: int, task_id: int | None, user: dict) -> dict:
    if task_id is None:
        return find_project(db, project_id, user)
    if find_task(db, task_id, user)["project_id"] != project_id:
        raise HTTPException(404, "Task not found")
    return db.execute("SELECT * FROM projects WHERE id=%s", (project_id,)).fetchone()


def find_attachment(db, attachment_id: int, user: dict) -> dict:
    row = db.execute("SELECT * FROM attachments WHERE id=%s", (attachment_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Attachment not found")
    check_access(db, row["project_id"], row["task_id"], user)
    return row


@router.get("/projects/{project_id}/attachments")
def list_attachments(project_id: int, task_id: int | None = None,
                     user=Depends(current_user), db=Depends(get_db)):
    check_access(db, project_id, task_id, user)
    rows = db.execute(
        "SELECT a.id, a.name, a.content_type, a.size, a.created_at, a.uploader_id, "
        "u.name AS uploader FROM attachments a LEFT JOIN users u ON u.id=a.uploader_id "
        "WHERE a.project_id=%s AND a.task_id IS NOT DISTINCT FROM %s ORDER BY a.id DESC",
        (project_id, task_id)).fetchall()
    for row in rows:
        row["can_delete"] = user["role"] == "admin" or row["uploader_id"] == user["id"]
    return rows


@router.post("/projects/{project_id}/attachments", status_code=201)
def upload(project_id: int, file: UploadFile, task_id: int | None = None,
           user=Depends(current_user), db=Depends(get_db)):
    if check_access(db, project_id, task_id, user)["archived_at"]:
        raise HTTPException(409, "This project is archived")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 5 MB")
    detected = detect_type(data)
    if not detected:
        raise HTTPException(415, "Only PNG, JPEG, GIF, WEBP and PDF files are allowed")
    content_type, extension = detected
    name = (Path(file.filename or "").stem[:100] or "file") + extension
    key = uuid.uuid4().hex  # never use the user's filename on disk
    (UPLOAD_DIR / key).write_bytes(data)
    try:
        db.execute(
            "INSERT INTO attachments (project_id,task_id,uploader_id,name,content_type,size,storage_key) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (project_id, task_id, user["id"], name, content_type, len(data), key))
    except Exception:
        (UPLOAD_DIR / key).unlink(missing_ok=True)
        raise
    return {"name": name}


@router.get("/attachments/{attachment_id}/file")
def download(attachment_id: int, user=Depends(current_user), db=Depends(get_db)):
    row = find_attachment(db, attachment_id, user)
    path = UPLOAD_DIR / row["storage_key"]
    if not path.is_file():
        raise HTTPException(404, "The file is missing from storage")
    return FileResponse(path, media_type=row["content_type"], filename=row["name"],
                        headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete(attachment_id: int, user=Depends(current_user), db=Depends(get_db)):
    row = find_attachment(db, attachment_id, user)
    if user["role"] != "admin" and row["uploader_id"] != user["id"]:
        raise HTTPException(403, "You can delete only your own files")
    project = db.execute("SELECT archived_at FROM projects WHERE id=%s",
                         (row["project_id"],)).fetchone()
    if project["archived_at"]:
        raise HTTPException(409, "This project is archived")
    db.execute("DELETE FROM attachments WHERE id=%s", (attachment_id,))
    (UPLOAD_DIR / row["storage_key"]).unlink(missing_ok=True)