import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, timezone
from enum import Enum
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

DATABASE_PATH = Path(__file__).with_name("tasks.db")


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    due_date: date | None = None


class Task(TaskCreate):
    id: int
    created_at: datetime
    updated_at: datetime


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = None
    status: TaskStatus | None = None
    due_date: date | None = None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def database_connection() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    with database_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL CHECK (length(trim(title)) > 0),
                description TEXT,
                status TEXT NOT NULL DEFAULT 'todo'
                    CHECK (status IN ('todo', 'in_progress', 'done')),
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(tasks)")
        }
        if "status" not in columns:
            connection.execute(
                """
                ALTER TABLE tasks
                ADD COLUMN status TEXT NOT NULL DEFAULT 'todo'
                    CHECK (status IN ('todo', 'in_progress', 'done'))
                """
            )
        if "due_date" not in columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN due_date TEXT")
        if "created_at" not in columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN created_at TEXT")
        if "updated_at" not in columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN updated_at TEXT")

        migration_timestamp = utc_now().isoformat()
        connection.execute(
            "UPDATE tasks SET created_at = ? WHERE created_at IS NULL",
            (migration_timestamp,),
        )
        connection.execute(
            "UPDATE tasks SET updated_at = ? WHERE updated_at IS NULL",
            (migration_timestamp,),
        )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(title="Task Tracker API", lifespan=lifespan)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks", response_model=list[Task])
def list_tasks(
    status: TaskStatus | None = None,  # Optional query param; omitted lists all tasks.
    page: int = Query(default=1, ge=1),  # ge sets the minimum page number to 1.
    page_size: int = Query(
        default=10,
        alias="pageSize",  # Use `pageSize` as the public query parameter name.
        ge=1,  # Minimum allowed page size.
        le=100,  # Maximum allowed page size.
    ),
) -> list[Task]:
    offset = (page - 1) * page_size
    with database_connection() as connection:
        if status is None:
            rows = connection.execute(
                """
                SELECT id, title, description, status, due_date, created_at, updated_at
                FROM tasks
                ORDER BY id
                LIMIT ? OFFSET ?
                """,
                (page_size, offset),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT id, title, description, status, due_date, created_at, updated_at
                FROM tasks
                WHERE status = ?
                ORDER BY id
                LIMIT ? OFFSET ?
                """,
                (status.value, page_size, offset),
            ).fetchall()
    return [Task.model_validate(dict(row)) for row in rows]


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    with database_connection() as connection:
        row = connection.execute(
            """
            SELECT id, title, description, status, due_date, created_at, updated_at
            FROM tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return Task.model_validate(dict(row))


@app.patch("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, updates: TaskUpdate) -> Task:
    update_data = updates.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=422, detail="At least one field is required")
    if "title" in update_data and update_data["title"] is None:
        raise HTTPException(status_code=422, detail="Title cannot be null")
    if "status" in update_data and update_data["status"] is None:
        raise HTTPException(status_code=422, detail="Status cannot be null")

    fields = ("title", "description", "status", "due_date")
    assignments = ", ".join(f"{field} = ?" for field in fields if field in update_data)
    values = [
        update_data[field].value
        if isinstance(update_data[field], TaskStatus)
        else update_data[field].isoformat()
        if isinstance(update_data[field], date)
        else update_data[field]
        for field in fields
        if field in update_data
    ]
    assignments += ", updated_at = ?"
    values.append(utc_now().isoformat())
    values.append(task_id)

    with database_connection() as connection:
        cursor = connection.execute(
            f"UPDATE tasks SET {assignments} WHERE id = ?",
            values,
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        row = connection.execute(
            """
            SELECT id, title, description, status, due_date, created_at, updated_at
            FROM tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()

    return Task.model_validate(dict(row))


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int) -> None:
    with database_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(task: TaskCreate) -> Task:
    timestamp = utc_now().isoformat()
    with database_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tasks (
                title, description, status, due_date, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                task.title,
                task.description,
                task.status.value,
                task.due_date.isoformat() if task.due_date else None,
                timestamp,
                timestamp,
            ),
        )
        task_id = cursor.lastrowid
        row = connection.execute(
            """
            SELECT id, title, description, status, due_date, created_at, updated_at
            FROM tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()
    return Task.model_validate(dict(row))
