# Task Tracker API

A backend practice project built with FastAPI and SQLite. It provides task CRUD,
status filtering, page-based pagination, optional due dates, and UTC timestamps.
Database schema changes are managed with Alembic.

## Requirements

- Python 3.11 or newer
- SQLite, included with Python

No separate database server is required.

## Project structure

```text
app/
  main.py                    FastAPI application and router registration
  database.py                SQLite connection and database path
  enums.py                   Task status values
  routers/
    health.py                Health-check endpoint
    tasks.py                 Task HTTP endpoints and request handling
  schemas/
    task.py                  Pydantic request and response schemas
  repositories/
    task_repository.py       SQL queries and task persistence
migrations/
  env.py                     Alembic database configuration
  versions/                  Ordered schema migration scripts
tests/
  test_main.py               API and migration tests
alembic.ini                  Alembic configuration
requirements.txt             Python dependencies
```

The application separates HTTP routing, request/response validation, and SQL
data access. The task schemas are Pydantic models; SQLite is accessed directly
with parameterized SQL rather than through an ORM.

## Setup and run (Windows PowerShell)

Run these commands from the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The migration command creates or upgrades the database schema. Run it before
starting the API after cloning the project or pulling new migration files.

The API runs at <http://127.0.0.1:8000>. Interactive API documentation is
available at <http://127.0.0.1:8000/docs>.

Stop the development server with **Ctrl+C**.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests apply Alembic migrations to temporary SQLite databases. They cover
the API, schema validation, and upgrading a database created with an older
schema; they do not modify the project database.

## Database and migrations

The application database is `tasks.db` in the project root. It is ignored by
Git, so it remains local to each checkout. Alembic records the current schema
revision in the `alembic_version` table.

### Applying migrations

Apply all pending revisions:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Check the current revision and the available migration history:

```powershell
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic history
```

The existing migration chain creates the original task table, adds task status,
then adds due-date and timestamp columns. Migrations check whether the table or
columns already exist, so running them against the existing `tasks.db` records
the Alembic revision and preserves task rows. Older task rows receive the
default `todo` status and timestamps; their due dates remain empty.

### Adding a schema change

Create a new revision for each schema change. Do not edit a revision that has
already been applied to a database; add a new revision so existing databases can
upgrade through the same history.

```powershell
.\.venv\Scripts\python.exe -m alembic revision -m "add task priority"
```

Edit the generated file in `migrations/versions/`. Put the forward change in
`upgrade()` and its reverse in `downgrade()`. For example, to add an optional
column:

```python
def upgrade() -> None:
    op.add_column("tasks", sa.Column("priority", sa.Text(), nullable=True))

def downgrade() -> None:
    op.drop_column("tasks", "priority")
```

For a new table, create it in `upgrade()` and drop it in `downgrade()`:

```python
def upgrade() -> None:
    op.create_table(
        "labels",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
    )

def downgrade() -> None:
    op.drop_table("labels")
```

Consider existing rows when adding a required column. On SQLite, adding a
non-null column to a populated table needs a server default so existing rows
receive a value, or a staged migration that adds a nullable column and
backfills it before enforcing the constraint. Optional columns can remain
nullable, leaving old rows as `NULL`. The
[`add task dates and timestamps` migration](./migrations/versions/fdf78f1b859f_add_task_dates_and_timestamps.py)
shows a backfill for existing task rows.

After changing the database schema, update the corresponding Pydantic schemas,
repository SQL, and API behavior as needed, then add or update tests. Apply and
verify the migration:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m pytest
```

These migrations are written explicitly because the project uses direct SQL
and does not define SQLAlchemy ORM metadata for autogeneration. Review
`downgrade()` carefully: dropping a column or table can permanently remove
data stored in it.

## API overview

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Check that the API is responding |
| `POST` | `/tasks` | Create a task |
| `GET` | `/tasks` | List tasks, optionally filtered and paginated |
| `GET` | `/tasks/{task_id}` | Get one task by ID |
| `PATCH` | `/tasks/{task_id}` | Update supplied task fields |
| `DELETE` | `/tasks/{task_id}` | Delete a task |

### Task fields

| Field | Type | Create behavior |
| --- | --- | --- |
| `title` | string | Required; must not be empty |
| `description` | string or `null` | Optional |
| `status` | enum | Optional; defaults to `todo` |
| `due_date` | date or `null` | Optional; format `YYYY-MM-DD` |
| `id` | integer | Generated by the database |
| `created_at` | timestamp | Set automatically in UTC |
| `updated_at` | timestamp | Set automatically; refreshed on PATCH |

Valid statuses are `todo`, `in_progress`, and `done`.

### Create a task

Send a `POST /tasks` request with a JSON body:

```json
{
  "title": "Practice API",
  "description": "Add task creation",
  "status": "in_progress",
  "due_date": "2030-01-15"
}
```

The response is **201 Created** and includes the generated ID and timestamps.
If `status` is omitted, the task starts as `todo`; `description` and `due_date`
may be omitted or set to `null`.

### List, filter, and paginate tasks

`GET /tasks` returns an array of tasks. Pagination defaults to page 1 with 10
tasks per page. `page` must be at least 1, and `pageSize` must be between 1 and
100. `status` is optional and must be one of the valid status values.

```text
GET /tasks?status=done&page=1&pageSize=10
```

You can omit any or all query parameters. For example, `GET /tasks` returns the
first page of tasks in any status.

### Get one task

```text
GET /tasks/1
```

Returns the task with that ID, or **404 Not Found** if it does not exist.

### Partially update a task

Send only the fields to change in a `PATCH /tasks/{task_id}` request. Omitted
fields remain unchanged. Set `description` or `due_date` to `null` to clear it;
`title` and `status` cannot be `null`.

```json
{
  "status": "done"
}
```

A successful update returns **200 OK** with the updated task. An unknown ID
returns **404 Not Found**.

### Delete a task

```text
DELETE /tasks/1
```

Returns **204 No Content** when deleted, or **404 Not Found** if the ID does not
exist.

### Validation errors

FastAPI returns **422 Unprocessable Content** for invalid request data, such
as an unsupported status, an invalid date, or an out-of-range pagination value.

## Current limitations

Authentication and user ownership are not implemented yet. All clients currently
share the same task collection, so do not expose this practice API publicly or
store sensitive data in it.
