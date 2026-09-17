"""service completed_steps checklist

Revision ID: 0011_service_completed_steps
Revises: 0010_kitchen_layouts_mise
Create Date: 2026-09-17

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011_service_completed_steps"
down_revision: Union[str, Sequence[str], None] = "0010_kitchen_layouts_mise"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "services",
        sa.Column(
            "completed_steps",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("services", "completed_steps")
