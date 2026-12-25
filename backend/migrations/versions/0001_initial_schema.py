"""Create initial operational schema.

Revision ID: 0001_initial
Revises:
"""

import sqlalchemy as sa
from alembic import op

from veriforge.persistence.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    initial_tables = (
        "datasets",
        "contracts",
        "uploads",
        "runs",
        "jobs",
        "proposals",
        "approvals",
        "resume_intents",
        "run_events",
        "idempotency_keys",
        "sessions",
        "schedules",
    )
    Base.metadata.create_all(
        bind=op.get_bind(),
        tables=[Base.metadata.tables[name] for name in initial_tables],
    )
    op.create_table(
        "publications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("operation_id", sa.String(length=128), nullable=False),
        sa.Column("table_identifier", sa.String(length=256), nullable=False),
        sa.Column("expected_base_snapshot", sa.String(length=32), nullable=True),
        sa.Column("candidate_hash", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=24), server_default="INTENT", nullable=False),
        sa.Column("snapshot_id", sa.String(length=32), nullable=True),
        sa.Column("snapshot_sequence_json", sa.Text(), nullable=True),
        sa.Column("committed_at", sa.String(length=32), nullable=True),
        sa.CheckConstraint(
            "state IN ('INTENT','COMMITTED','RECOVERY_REQUIRED')",
            name="ck_publications_state",
        ),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("operation_id", name="uq_publications_operation"),
        sa.UniqueConstraint("run_id", name="uq_publications_run"),
    )
    op.create_index(
        "ix_publications_table_state",
        "publications",
        ["table_identifier", "state"],
    )


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
