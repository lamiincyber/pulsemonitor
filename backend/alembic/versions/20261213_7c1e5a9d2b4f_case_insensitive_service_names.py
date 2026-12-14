"""case-insensitive unique service names per owner

The application already treated "API" and "api" as the same name, but the database
constraint was case-sensitive, so two concurrent requests could create both. A unique
index on (owner_id, lower(name)) makes the database enforce the same rule.

Revision ID: 7c1e5a9d2b4f
Revises: 23ca26270ea7
Create Date: 2026-12-13 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7c1e5a9d2b4f"
down_revision: str | None = "23ca26270ea7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_monitored_services_owner_name", "monitored_services", type_="unique")
    op.create_index(
        "uq_monitored_services_owner_lower_name",
        "monitored_services",
        ["owner_id", sa.text("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_monitored_services_owner_lower_name", table_name="monitored_services")
    op.create_unique_constraint(
        "uq_monitored_services_owner_name", "monitored_services", ["owner_id", "name"]
    )
