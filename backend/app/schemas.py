"""Request bodies and their validation rules."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["todo", "in_progress", "review", "completed"]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Login(BaseModel):
    username: str
    password: str
    role: Literal["admin", "employee"]

class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
    


class EmployeeIn(Input):
    name: str = Field(min_length=1, max_length=80)
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=128)


class ProjectIn(Input):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field("", max_length=2000)
    member_ids: list[int] = []


class TaskIn(Input):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field("", max_length=2000)
    status: Status = "todo"
    priority: int = Field(2, ge=1, le=3)  # 1 low, 2 medium, 3 high
    assignee_id: int | None = None
    due_date: date | None = None


class StatusIn(Input):
    status: Status


class BlockedIn(Input):
    reason: str | None = Field(None, min_length=1, max_length=300)  # None clears it


class MoveIn(Input):
    status: Status
    before_id: int | None = None  # None means end of the column
    
