"""kitchen layouts + recipe mise_items + service kitchen_layout_id

Revision ID: 0010_kitchen_layouts_mise
Revises: 0009_service_datetime
Create Date: 2026-09-14

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010_kitchen_layouts_mise"
down_revision: Union[str, Sequence[str], None] = "0009_service_datetime"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kitchen_layouts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("canvas", sa.JSON(), nullable=False),
        sa.Column("stations", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_kitchen_layouts_owner_id"),
        "kitchen_layouts",
        ["owner_id"],
        unique=False,
    )

    op.add_column(
        "recipes",
        sa.Column(
            "mise_items",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )

    op.add_column(
        "services",
        sa.Column("kitchen_layout_id", sa.Uuid(), nullable=True),
    )
    op.create_index(
        op.f("ix_services_kitchen_layout_id"),
        "services",
        ["kitchen_layout_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_services_kitchen_layout_id",
        "services",
        "kitchen_layouts",
        ["kitchen_layout_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_services_kitchen_layout_id", "services", type_="foreignkey")
    op.drop_index(op.f("ix_services_kitchen_layout_id"), table_name="services")
    op.drop_column("services", "kitchen_layout_id")
    op.drop_column("recipes", "mise_items")
    op.drop_index(op.f("ix_kitchen_layouts_owner_id"), table_name="kitchen_layouts")
    op.drop_table("kitchen_layouts")
