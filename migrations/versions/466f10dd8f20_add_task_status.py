"""add task status

Revision ID: 466f10dd8f20
Revises: 16857cd8b73e
Create Date: 2026-12-09 20:59:35.925092

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '466f10dd8f20'
down_revision: str | Sequence[str] | None = '16857cd8b73e'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add task status, defaulting existing rows to todo."""

    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("tasks")
    }
    if "status" not in columns:
        op.execute(
            """
            ALTER TABLE tasks
            ADD COLUMN status TEXT NOT NULL DEFAULT 'todo'
                CHECK (status IN ('todo', 'in_progress', 'done'))
            """
        )


def downgrade() -> None:
    """Remove the status column."""

    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("tasks")
    }
    if "status" in columns:
        op.drop_column("tasks", "status")
