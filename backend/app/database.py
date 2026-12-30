"""PostgreSQL schema and connection handling."""
import os

import psycopg
from psycopg.rows import dict_row

from .security import hash_password

DEFAULT_URL = "postgresql://taskapp:taskapp@localhost:5432/taskmanager"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name TEXT NOT NULL,
  username TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','employee'))
);
CREATE UNIQUE INDEX IF NOT EXISTS users_username_ci ON users (lower(username));
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS project_members (
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  PRIMARY KEY (project_id, user_id)
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','in_progress','completed')),
  priority INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
  assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  due_date DATE,
  blocked_reason TEXT,
  blocked_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  message TEXT NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS task_comments (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect() -> psycopg.Connection:
    # Autocommit, so a write is saved before the response reaches the client.
    return psycopg.connect(os.getenv("DATABASE_URL", DEFAULT_URL),
                           autocommit=True, row_factory=dict_row)


def get_db():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Create tables, apply upgrades and add the first admin."""
    with connect() as conn:
        conn.execute(SCHEMA)

        # Kanban board
        conn.execute("""
            ALTER TABLE tasks ADD COLUMN IF NOT EXISTS board_position INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE tasks DROP CONSTRAINT IF EXISTS tasks_status_check;
            ALTER TABLE tasks ADD CONSTRAINT tasks_status_check
                CHECK (status IN ('todo','in_progress','review','completed'));
        """)

        # Project archive
        conn.execute("""
            ALTER TABLE projects ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;
            ALTER TABLE projects ADD COLUMN IF NOT EXISTS archived_by INTEGER
                REFERENCES users(id) ON DELETE SET NULL;

            CREATE OR REPLACE FUNCTION block_archived() RETURNS trigger AS $$
            DECLARE pid INTEGER;
            BEGIN
                IF TG_TABLE_NAME = 'tasks' THEN pid := NEW.project_id;
                ELSE SELECT project_id INTO pid FROM tasks WHERE id = NEW.task_id;
                END IF;
                IF EXISTS (SELECT 1 FROM projects WHERE id = pid AND archived_at IS NOT NULL) THEN
                    RAISE EXCEPTION 'This project is archived';
                END IF;
                RETURN NEW;
            END $$ LANGUAGE plpgsql;

            CREATE OR REPLACE TRIGGER tasks_archived BEFORE INSERT OR UPDATE ON tasks
                FOR EACH ROW EXECUTE FUNCTION block_archived();
            CREATE OR REPLACE TRIGGER comments_archived BEFORE INSERT OR UPDATE ON task_comments
                FOR EACH ROW EXECUTE FUNCTION block_archived();
        """)

        if not conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            conn.execute(
                "INSERT INTO users (name, username, password_hash, role) VALUES (%s,%s,%s,'admin')",
                ("Admin", "admin", hash_password(os.getenv("ADMIN_PASSWORD", "admin12345"))),
            )