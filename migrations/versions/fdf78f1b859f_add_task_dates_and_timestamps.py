"""add task dates and timestamps

Revision ID: fdf78f1b859f
Revises: 466f10dd8f20
Create Date: 2026-12-09 20:59:36.796287

"""
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'fdf78f1b859f'
down_revision: str | Sequence[str] | None = '466f10dd8f20'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add due dates and backfill timestamps for existing tasks."""

    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("tasks")
    }
    if "due_date" not in columns:
        op.add_column("tasks", sa.Column("due_date", sa.Text(), nullable=True))
    if "created_at" not in columns:
        op.add_column("tasks", sa.Column("created_at", sa.Text(), nullable=True))
    if "updated_at" not in columns:
        op.add_column("tasks", sa.Column("updated_at", sa.Text(), nullable=True))

    migration_timestamp = datetime.now(UTC).isoformat()
    connection = op.get_bind()
    connection.execute(
        sa.text("UPDATE tasks SET created_at = :timestamp WHERE created_at IS NULL"),
        {"timestamp": migration_timestamp},
    )
    connection.execute(
        sa.text("UPDATE tasks SET updated_at = :timestamp WHERE updated_at IS NULL"),
        {"timestamp": migration_timestamp},
    )


def downgrade() -> None:
    """Remove due-date and timestamp columns."""

    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("tasks")
    }
    for column in ("updated_at", "created_at", "due_date"):
        if column in columns:
            op.drop_column("tasks", column)
