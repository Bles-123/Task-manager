"""SQLite schema and connection handling."""
import os
import sqlite3
from pathlib import Path

from .security import hash_password

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','employee'))
);
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS project_members (
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  PRIMARY KEY (project_id, user_id)
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','in_progress','completed')),
  priority INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
  assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect() -> sqlite3.Connection:
    # Autocommit, so a write is saved before the response reaches the client.
    conn = sqlite3.connect(os.getenv("DB_PATH", Path(__file__).resolve().parent.parent / "app.db"), isolation_level=None,
                           check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Create tables and, on an empty database, the first admin."""
    conn = connect()
    conn.executescript(SCHEMA)
    # Add newer columns to existing databases without losing data.
    have = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)")}
    for column in ("due_date", "blocked_reason", "blocked_at"):
        if column not in have:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {column} TEXT")
    if not conn.execute("SELECT 1 FROM users").fetchone():
        conn.execute(
            "INSERT INTO users (name, username, password_hash, role) VALUES (?,?,?,'admin')",
            ("Admin", "admin", hash_password(os.getenv("ADMIN_PASSWORD", "admin12345"))),
        )
    conn.close()
