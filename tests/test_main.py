import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def database_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "tasks.db"
    monkeypatch.setattr("app.database.DATABASE_PATH", path)
    return path


@pytest.fixture
def migrated_database(database_path: Path) -> Path:
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    return database_path


@pytest.fixture
def client(migrated_database: Path) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_health_check_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_task_returns_created_task(client: TestClient) -> None:
    response = client.post(
        "/tasks",
        json={"title": "Practice API", "description": "Add task creation"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["title"] == "Practice API"
    assert body["description"] == "Add task creation"
    assert body["status"] == "todo"
    assert body["due_date"] is None
    assert datetime.fromisoformat(body["created_at"]) == datetime.fromisoformat(
        body["updated_at"]
    )


def test_create_task_requires_a_non_empty_title(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": ""})

    assert response.status_code == 422


def test_create_task_accepts_due_date(client: TestClient) -> None:
    response = client.post(
        "/tasks",
        json={"title": "Due soon", "due_date": "2030-01-15"},
    )

    assert response.status_code == 201
    assert response.json()["due_date"] == "2030-01-15"


def test_create_task_rejects_invalid_due_date(client: TestClient) -> None:
    response = client.post(
        "/tasks",
        json={"title": "Invalid date", "due_date": "next Friday"},
    )

    assert response.status_code == 422


def test_list_tasks_includes_created_task(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "List me"})
    created_task = create_response.json()

    response = client.get("/tasks")

    assert response.status_code == 200
    assert created_task in response.json()


def test_list_tasks_filters_by_status(client: TestClient) -> None:
    client.post("/tasks", json={"title": "To do"})
    done_task = client.post(
        "/tasks",
        json={"title": "Done", "status": "done"},
    ).json()

    response = client.get("/tasks", params={"status": "done"})

    assert response.status_code == 200
    assert response.json() == [done_task]


def test_list_tasks_rejects_invalid_status_filter(client: TestClient) -> None:
    response = client.get("/tasks", params={"status": "blocked"})

    assert response.status_code == 422


def test_list_tasks_uses_page_and_page_size(client: TestClient) -> None:
    for task_number in range(1, 13):
        client.post("/tasks", json={"title": f"Task {task_number}"})

    response = client.get("/tasks", params={"page": 2, "pageSize": 5})

    assert response.status_code == 200
    assert [task["title"] for task in response.json()] == [
        "Task 6",
        "Task 7",
        "Task 8",
        "Task 9",
        "Task 10",
    ]


def test_list_tasks_rejects_out_of_range_pagination(client: TestClient) -> None:
    invalid_page = client.get("/tasks", params={"page": 0})
    oversized_page = client.get("/tasks", params={"pageSize": 101})

    assert invalid_page.status_code == 422
    assert oversized_page.status_code == 422


def test_get_task_returns_task_with_matching_id(client: TestClient) -> None:
    create_response = client.post(
        "/tasks",
        json={"title": "Fetch me", "description": "Retrieve by ID"},
    )
    created_task = create_response.json()

    response = client.get(f"/tasks/{created_task['id']}")

    assert response.status_code == 200
    assert response.json() == created_task


def test_get_task_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get("/tasks/0")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_patch_task_updates_only_provided_fields(client: TestClient) -> None:
    create_response = client.post(
        "/tasks",
        json={"title": "Original title", "description": "Keep this"},
    )
    created_task = create_response.json()

    response = client.patch(
        f"/tasks/{created_task['id']}",
        json={"title": "Updated title"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created_task["id"]
    assert body["title"] == "Updated title"
    assert body["description"] == "Keep this"
    assert body["status"] == "todo"
    assert body["created_at"] == created_task["created_at"]


def test_patch_task_can_clear_description(client: TestClient) -> None:
    create_response = client.post(
        "/tasks",
        json={"title": "Task", "description": "Remove this"},
    )
    created_task = create_response.json()

    response = client.patch(
        f"/tasks/{created_task['id']}",
        json={"description": None},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_patch_task_can_set_and_clear_due_date(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Task"})
    task_id = create_response.json()["id"]

    set_response = client.patch(
        f"/tasks/{task_id}",
        json={"due_date": "2030-01-15"},
    )
    clear_response = client.patch(
        f"/tasks/{task_id}",
        json={"due_date": None},
    )

    assert set_response.status_code == 200
    assert set_response.json()["due_date"] == "2030-01-15"
    assert clear_response.status_code == 200
    assert clear_response.json()["due_date"] is None


def test_patch_task_updates_updated_at(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_response = client.post("/tasks", json={"title": "Task"})
    created_task = create_response.json()
    updated_timestamp = datetime(2030, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(
        "app.repositories.task_repository.utc_now",
        lambda: updated_timestamp,
    )

    response = client.patch(
        f"/tasks/{created_task['id']}",
        json={"title": "Updated task"},
    )

    assert response.status_code == 200
    assert response.json()["created_at"] == created_task["created_at"]
    assert (
        datetime.fromisoformat(response.json()["updated_at"])
        == updated_timestamp
    )


def test_patch_task_rejects_empty_updates(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Task"})
    task_id = create_response.json()["id"]

    response = client.patch(f"/tasks/{task_id}", json={})

    assert response.status_code == 422


def test_patch_task_does_not_allow_null_title(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Task"})
    task_id = create_response.json()["id"]

    response = client.patch(f"/tasks/{task_id}", json={"title": None})

    assert response.status_code == 422


def test_patch_task_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.patch("/tasks/0", json={"title": "Updated"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_create_task_accepts_valid_status(client: TestClient) -> None:
    response = client.post(
        "/tasks",
        json={"title": "Already done", "status": "done"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "done"


def test_create_task_rejects_invalid_status(client: TestClient) -> None:
    response = client.post(
        "/tasks",
        json={"title": "Invalid status", "status": "blocked"},
    )

    assert response.status_code == 422


def test_patch_task_updates_status(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Start me"})
    task_id = create_response.json()["id"]

    response = client.patch(
        f"/tasks/{task_id}",
        json={"status": "in_progress"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"
    assert response.json()["title"] == "Start me"


def test_patch_task_rejects_null_status(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Task"})
    task_id = create_response.json()["id"]

    response = client.patch(f"/tasks/{task_id}", json={"status": None})

    assert response.status_code == 422


def test_delete_task_removes_task(client: TestClient) -> None:
    create_response = client.post("/tasks", json={"title": "Delete me"})
    task_id = create_response.json()["id"]

    response = client.delete(f"/tasks/{task_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_delete_task_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.delete("/tasks/0")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_tasks_persist_after_app_restart(migrated_database: Path) -> None:
    with TestClient(app) as first_client:
        create_response = first_client.post(
            "/tasks", json={"title": "Keep me after restart"}
        )
        created_task = create_response.json()

    with TestClient(app) as second_client:
        response = second_client.get(f"/tasks/{created_task['id']}")

    assert response.status_code == 200
    assert response.json() == created_task


def test_existing_tasks_receive_default_status_during_migration(
    database_path: Path,
) -> None:
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT
            )
            """
        )
        connection.execute(
            "INSERT INTO tasks (title, description) VALUES (?, ?)",
            ("Existing task", "Keep this task"),
        )

    command.upgrade(Config("alembic.ini"), "head")

    with TestClient(app) as test_client:
        response = test_client.get("/tasks/1")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 1
    assert body["title"] == "Existing task"
    assert body["description"] == "Keep this task"
    assert body["status"] == "todo"
    assert body["due_date"] is None
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert body["created_at"] == body["updated_at"]
