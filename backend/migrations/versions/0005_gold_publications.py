"""Add a separate durable ledger for physical Gold publications."""

import sqlalchemy as sa
from alembic import op

revision = "0005_gold_publications"
down_revision = "0004_publication_intent_adapter"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "gold_publications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(36),
            sa.ForeignKey("runs.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("operation_id", sa.String(128), nullable=False, unique=True),
        sa.Column("table_identifier", sa.String(256), nullable=False),
        sa.Column("expected_base_snapshot_id", sa.String(32)),
        sa.Column("schema_fingerprint", sa.String(64), nullable=False),
        sa.Column("candidate_hash", sa.String(64), nullable=False),
        sa.Column("candidate_rows", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("write_started_at", sa.String(32)),
        sa.Column("snapshot_id", sa.String(32)),
        sa.Column("snapshot_sequence_json", sa.Text()),
        sa.Column("recovery_reason", sa.String(500)),
        sa.Column("created_at", sa.String(32)),
        sa.Column("committed_at", sa.String(32)),
        sa.CheckConstraint(
            "state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')", name="ck_gold_publications_state"
        ),
    )
    op.create_index(
        "ix_gold_publications_table_state", "gold_publications", ["table_identifier", "state"]
    )


def downgrade() -> None:
    op.drop_index("ix_gold_publications_table_state", table_name="gold_publications")
    op.drop_table("gold_publications")
