"""Persist full Iceberg publication reconciliation evidence.

Revision ID: 0003_publication_reconciliation
Revises: 0002_audit_events
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_publication_reconciliation"
down_revision = "0002_audit_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("publications", sa.Column("schema_fingerprint", sa.String(length=64)))
    op.add_column("publications", sa.Column("candidate_rows", sa.Integer()))
    op.add_column("publications", sa.Column("write_started_at", sa.String(length=32)))
    op.add_column("publications", sa.Column("recovery_reason", sa.String(length=500)))


def downgrade() -> None:
    op.drop_column("publications", "recovery_reason")
    op.drop_column("publications", "write_started_at")
    op.drop_column("publications", "candidate_rows")
    op.drop_column("publications", "schema_fingerprint")
