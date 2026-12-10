from fastapi import APIRouter, HTTPException, Query

from app.enums import TaskStatus
from app.repositories import task_repository
from app.schemas.task import Task, TaskCreate, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[Task])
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
    """List a page of tasks, optionally filtered by status."""

    return task_repository.list_tasks(status, page, page_size)


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return one task, or 404 when its ID is unknown."""

    task = task_repository.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("", response_model=Task, status_code=201)
def create_task(task: TaskCreate) -> Task:
    """Create a task and return it with its generated ID."""

    return task_repository.create_task(task)


@router.patch("/{task_id}", response_model=Task)
def update_task(task_id: int, updates: TaskUpdate) -> Task:
    """Update supplied task fields and return the updated task."""

    update_data = updates.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=422, detail="At least one field is required")
    if "title" in update_data and update_data["title"] is None:
        raise HTTPException(status_code=422, detail="Title cannot be null")
    if "status" in update_data and update_data["status"] is None:
        raise HTTPException(status_code=422, detail="Status cannot be null")

    task = task_repository.update_task(task_id, updates)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int) -> None:
    """Delete a task, returning 404 if it does not exist."""

    if not task_repository.delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")
