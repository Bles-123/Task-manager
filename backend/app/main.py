from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import init_db
from .routers import comments, dashboard, notifications, projects, tasks, users  # changed


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Project & Task Manager", lifespan=lifespan)
for module in (users, projects, tasks, dashboard, notifications, comments):  # changed
    app.include_router(module.router)