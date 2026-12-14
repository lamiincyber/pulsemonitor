"""mark demonstration services (is_demo)

Revision ID: 9d4b2e6f1a3c
Revises: 7c1e5a9d2b4f
Create Date: 2026-12-13

Adds a nullable-free boolean with server default ``false``: every existing service is
real data and stays untouched.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9d4b2e6f1a3c"
down_revision: str | None = "7c1e5a9d2b4f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "monitored_services",
        sa.Column("is_demo", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("monitored_services", "is_demo")
