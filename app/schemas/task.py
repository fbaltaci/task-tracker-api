from datetime import date, datetime

from pydantic import BaseModel, Field

from app.enums import TaskStatus


class TaskCreate(BaseModel):
    """Fields clients may provide when creating a task."""

    title: str = Field(min_length=1)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    due_date: date | None = None


class Task(TaskCreate):
    """Task representation returned by the API."""

    id: int
    created_at: datetime
    updated_at: datetime


class TaskUpdate(BaseModel):
    """Fields clients may optionally change with PATCH."""

    title: str | None = Field(default=None, min_length=1)
    description: str | None = None
    status: TaskStatus | None = None
    due_date: date | None = None
