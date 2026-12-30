import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import attachments


@pytest.fixture
def client(monkeypatch, tmp_path):
    url = os.getenv("TEST_DATABASE_URL", "postgresql://taskapp:taskapp@localhost:5432/taskmanager_test")
    # Tables are wiped before each test, so refuse anything but a test database.
    assert url.endswith("_test"), "TEST_DATABASE_URL must point to a *_test database"
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("DROP TABLE IF EXISTS issue_events, issues, attachments, task_comments, "
                   "notifications, tasks, project_members, projects, users")
    monkeypatch.setenv("DATABASE_URL", url)
    # Startup removes unknown files, so keep tests away from your real uploads.
    monkeypatch.setattr(attachments, "UPLOAD_DIR", tmp_path)
    with TestClient(app) as c:
        yield c


def login(c, username, password, role):
    r = c.post("/api/login", json={"username": username, "password": password, "role": role})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def setup(client):
    admin = login(client, "admin", "admin12345", "admin")
    ids = [client.post("/api/employees", headers=admin, json={
        "name": n, "username": n, "password": "password123"}).json()["id"] for n in ("asha", "ravi")]
    project = client.post("/api/projects", headers=admin,
                          json={"name": "Website", "member_ids": ids[:1]}).json()
    return client, admin, ids, project["id"]


def test_login_required_and_panel_must_match(client):
    assert client.get("/api/projects").status_code == 401
    r = client.post("/api/login", json={"username": "admin", "password": "admin12345", "role": "employee"})
    assert r.status_code == 401


def test_empty_project_has_no_tasks(setup):
    c, admin, _, pid = setup
    assert c.get(f"/api/tasks?project_id={pid}", headers=admin).json() == []


def test_employee_permissions(setup):
    c, admin, ids, pid = setup
    tid = c.post(f"/api/projects/{pid}/tasks", headers=admin,
                 json={"title": "Design", "assignee_id": ids[0]}).json()["id"]
    asha = login(c, "asha", "password123", "employee")
    ravi = login(c, "ravi", "password123", "employee")
    assert len(c.get("/api/tasks", headers=asha).json()) == 1
    assert c.get("/api/tasks", headers=ravi).json() == []
    assert c.get(f"/api/projects/{pid}", headers=ravi).status_code == 404
    done = {"status": "review"}
    assert c.patch(f"/api/tasks/{tid}/status", headers=ravi, json=done).status_code == 404
    assert c.patch(f"/api/tasks/{tid}/status", headers=asha, json=done).status_code == 200
    assert c.post("/api/projects", headers=asha, json={"name": "x"}).status_code == 403


def test_validation_filters_and_cascade(setup):
    c, admin, ids, pid = setup
    url = f"/api/projects/{pid}/tasks"
    assert c.post(url, headers=admin, json={"title": "  "}).status_code == 422
    assert c.post(url, headers=admin, json={"title": "a", "assignee_id": ids[1]}).status_code == 422
    c.post(url, headers=admin, json={"title": "100% done", "priority": 3})
    c.post(url, headers=admin, json={"title": "Other", "status": "completed"})
    found = c.get("/api/tasks", headers=admin, params={"q": "%"}).json()
    assert [t["title"] for t in found] == ["100% done"]
    assert len(c.get("/api/tasks?status=completed", headers=admin).json()) == 1
    assert c.get("/api/tasks?sort=priority", headers=admin).json()[0]["priority"] == 3
    assert c.delete(f"/api/projects/{pid}", headers=admin).status_code == 204
    assert c.get("/api/tasks", headers=admin).json() == []


def test_due_date_and_blocked_flag(setup):
    c, admin, ids, pid = setup
    tid = c.post(f"/api/projects/{pid}/tasks", headers=admin, json={
        "title": "Late", "assignee_id": ids[0]}).json()["id"]
    with psycopg.connect(os.getenv("DATABASE_URL")) as db:
        db.execute("UPDATE tasks SET due_date='2000-01-01' WHERE id=%s", (tid,))

    assert len(c.get("/api/tasks?flag=overdue", headers=admin).json()) == 1
    url = f"/api/tasks/{tid}/blocked"
    ravi = login(c, "ravi", "password123", "employee")
    assert c.patch(url, headers=ravi, json={"reason": "x"}).status_code == 404
    asha = login(c, "asha", "password123", "employee")
    assert c.patch(url, headers=asha, json={"reason": "Need API key"}).status_code == 200
    assert len(c.get("/api/tasks?flag=blocked", headers=admin).json()) == 1
    done = c.patch(f"/api/tasks/{tid}/status", headers=admin, json={"status": "completed"}).json()
    assert done["blocked_reason"] is None
    assert c.get("/api/tasks?flag=overdue", headers=admin).json() == []
