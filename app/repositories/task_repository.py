from datetime import UTC, date, datetime

from app.database import database_connection
from app.enums import TaskStatus
from app.schemas.task import Task, TaskCreate, TaskUpdate

TASK_COLUMNS = "id, title, description, status, due_date, created_at, updated_at"


def utc_now() -> datetime:
    """Return the current UTC time for persisted task timestamps."""

    return datetime.now(UTC)


def list_tasks(
    status: TaskStatus | None,
    page: int,
    page_size: int,
) -> list[Task]:
    """Return one page of tasks, optionally filtered by status."""

    offset = (page - 1) * page_size
    with database_connection() as connection:
        if status is None:
            rows = connection.execute(
                f"SELECT {TASK_COLUMNS} FROM tasks ORDER BY id LIMIT ? OFFSET ?",
                (page_size, offset),
            ).fetchall()
        else:
            rows = connection.execute(
                f"""
                SELECT {TASK_COLUMNS}
                FROM tasks
                WHERE status = ?
                ORDER BY id
                LIMIT ? OFFSET ?
                """,
                (status.value, page_size, offset),
            ).fetchall()
    return [Task.model_validate(dict(row)) for row in rows]


def get_task(task_id: int) -> Task | None:
    """Fetch a task by ID, or return None if it does not exist."""

    with database_connection() as connection:
        row = connection.execute(
            f"SELECT {TASK_COLUMNS} FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
    if row is None:
        return None
    return Task.model_validate(dict(row))


def create_task(task: TaskCreate) -> Task:
    """Insert a task and return its persisted representation."""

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
        row = connection.execute(
            f"SELECT {TASK_COLUMNS} FROM tasks WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return Task.model_validate(dict(row))


def update_task(task_id: int, updates: TaskUpdate) -> Task | None:
    """Apply supplied fields and refresh updated_at; return None if missing."""

    update_data = updates.model_dump(exclude_unset=True)
    fields = ("title", "description", "status", "due_date")
    # Keep SQL column names restricted to fields defined by the update schema.
    assignments = ", ".join(f"{field} = ?" for field in fields if field in update_data)
    values = []
    for field in fields:
        if field not in update_data:
            continue
        value = update_data[field]
        if isinstance(value, TaskStatus):
            value = value.value
        elif isinstance(value, date):
            value = value.isoformat()
        values.append(value)

    assignments += ", updated_at = ?"
    values.extend((utc_now().isoformat(), task_id))

    with database_connection() as connection:
        cursor = connection.execute(
            f"UPDATE tasks SET {assignments} WHERE id = ?",
            values,
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            f"SELECT {TASK_COLUMNS} FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
    return Task.model_validate(dict(row))


def delete_task(task_id: int) -> bool:
    """Delete a task and report whether a row was removed."""

    with database_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,),
        )
    return cursor.rowcount > 0
