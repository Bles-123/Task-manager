from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .database import init_db
from .routers import archive, comments, dashboard, notifications, projects, tasks, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Project & Task Manager", lifespan=lifespan)
for module in (users, projects, tasks, dashboard, notifications, comments, archive):
    app.include_router(module.router)


@app.exception_handler(psycopg.errors.RaiseException)
def rejected_by_database(_, error):
    return JSONResponse(status_code=409, content={"detail": error.diag.message_primary})