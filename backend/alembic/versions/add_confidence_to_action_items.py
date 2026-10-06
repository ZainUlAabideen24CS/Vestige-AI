"""add confidence and confirmation fields to action items

Revision ID: c8e4b2f1a305
Revises: b7f3a1c9d2e4
Create Date: 2026-09-26
"""

import sqlalchemy as sa
from alembic import op


revision = "c8e4b2f1a305"
down_revision = "b7f3a1c9d2e4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "action_items",
        sa.Column("confidence", sa.String(20), nullable=True),
    )
    op.add_column(
        "action_items",
        sa.Column(
            "needs_confirmation",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "action_items",
        sa.Column(
            "assigned_by",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
    )
    op.add_column(
        "action_items",
        sa.Column("deadline", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_column("action_items", "deadline")
    op.drop_column("action_items", "assigned_by")
    op.drop_column("action_items", "needs_confirmation")
    op.drop_column("action_items", "confidence")