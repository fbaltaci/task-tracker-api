"""create tasks table

Revision ID: 16857cd8b73e
Revises:
Create Date: 2026-12-09 20:59:35.235885

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '16857cd8b73e'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the original task table when upgrading a fresh database."""

    if not sa.inspect(op.get_bind()).has_table("tasks"):
        op.create_table(
            "tasks",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.CheckConstraint(
                "length(trim(title)) > 0",
                name="ck_tasks_title_non_empty",
            ),
        )


def downgrade() -> None:
    """Remove the task table."""

    if sa.inspect(op.get_bind()).has_table("tasks"):
        op.drop_table("tasks")
