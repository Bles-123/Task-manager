# Project & Task Manager

React (Vite), FastAPI, Uvicorn, PostgreSQL, Docker.

## Run with Docker
    docker compose up --build
App: http://localhost:3000. API docs (Swagger): http://localhost:8000/docs

First admin: `admin` / `admin12345` (change with `ADMIN_PASSWORD` before the first run).
The admin creates employee accounts in the Employees tab.

## Run without Docker (Python 3.10+, Node 18+)
Start the database first: `docker compose up -d db`

    cd backend
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload

    cd frontend          # second terminal
    npm install && npm run dev      # http://localhost:5173

## Test
Create the test database once: `docker compose exec db createdb -U taskapp taskmanager_test`

    cd backend && python -m pytest

Due dates (with overdue filter) and a blocked flag are supported on tasks.

## Configuration
| Variable | Purpose | Default |
|---|---|---|
| `JWT_SECRET` | Signs tokens; set 32+ random characters | random per start (logins end on restart) |
| `ADMIN_PASSWORD` | First admin's password | `admin12345` |
| `DATABASE_URL` | PostgreSQL connection URL | local `taskmanager` database |
| `POSTGRES_PASSWORD` | Database password in Docker (letters and digits) | `taskapp` |

## Authentication
- Passwords: salted PBKDF2-SHA256, 600,000 iterations. Plain text is never stored.
- Login returns a JWT (HS256, 8 hours), sent as `Authorization: Bearer <token>`.
- The role is read from the database on every request and checked by the server, not only hidden in the UI.
- The token sits in `sessionStorage`: simple, but readable by injected scripts. HttpOnly cookies would be the production upgrade.

## Permissions
| Action | Admin | Employee |
|---|---|---|
| Create employees, manage projects and tasks | Yes | No |
| View projects | All | Assigned only |
| View, filter, search, sort tasks | All | Own only |
| Change task status | All | Own only |

## Structure
    backend/app/  main, database, security, deps (auth), schemas (validation), routers/
    frontend/src/ App, Login, Dashboard, Projects, Tasks, Employees, api

## Database
```mermaid
erDiagram
  USERS ||--o{ PROJECT_MEMBERS : joins
  PROJECTS ||--o{ PROJECT_MEMBERS : has
  PROJECTS ||--o{ TASKS : contains
  USERS |o--o{ TASKS : "is assigned"
```
- `project_members` is the many-to-many link between employees and projects.
- A task's assignee must be a project member; removing a member unassigns their tasks.
- Deleting a project cascades to its tasks. CHECK constraints guard role, status and priority.

## API
| Method and path | Purpose |
|---|---|
| POST `/api/login`, GET `/api/me` | Authentication |
| GET, POST `/api/employees` | Employees (admin) |
| GET, POST `/api/projects`; GET, PUT, DELETE `/api/projects/{id}` | Projects |
| GET `/api/tasks?project_id&status&priority&assignee_id&q&sort` | List, filter, search, sort |
| POST `/api/projects/{id}/tasks`; PUT, DELETE `/api/tasks/{id}` | Manage tasks (admin) |
| PATCH `/api/tasks/{id}/status` | Change status |
| GET `/api/dashboard` | Totals and distribution |

## Percentages
- Project progress: completed tasks / all tasks in the project (0% if it has none).
- Work rating: an employee's completed tasks / assigned tasks. It measures completion, not quality.

## Design choices and limits
- Plain `psycopg` with parameterised queries, so the SQL is visible and easy to explain.
- OOP is limited to Pydantic models; the routes are plain functions.
- Not included: password change, employee deletion, pagination, login rate limiting.
