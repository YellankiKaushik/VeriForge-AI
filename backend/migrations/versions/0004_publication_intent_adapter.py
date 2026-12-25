"""Align the operational publication ledger with the Iceberg intent adapter.

Revision ID: 0004_publication_intent_adapter
Revises: 0003_publication_reconciliation
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_publication_intent_adapter"
down_revision = "0003_publication_reconciliation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("publications") as batch_op:
        batch_op.alter_column(
            "expected_base_snapshot",
            new_column_name="expected_base_snapshot_id",
            existing_type=sa.String(length=32),
            existing_nullable=True,
        )
        batch_op.add_column(sa.Column("created_at", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("publications") as batch_op:
        batch_op.drop_column("created_at")
        batch_op.alter_column(
            "expected_base_snapshot_id",
            new_column_name="expected_base_snapshot",
            existing_type=sa.String(length=32),
            existing_nullable=True,
        )
