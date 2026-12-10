from enum import Enum


class TaskStatus(str, Enum):
    """Supported lifecycle states for a task."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
