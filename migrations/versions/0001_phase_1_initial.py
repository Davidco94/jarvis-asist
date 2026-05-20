"""Phase 1 initial schema: audit_log (partitioned), oauth_credentials, messages.

Revision ID: 0001_phase_1_initial
Revises:
Create Date: 2026-05-17

`audit_log` is declaratively partitioned by month on `timestamp` (US-X.8).
Twelve monthly partitions are pre-created (2026-05 .. 2027-04); a Phase 4 Beat
job rolls future partitions. Old partitions are moved to cold storage, never
dropped (compliance posture).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_phase_1_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# ── audit_log: monthly partitions to pre-create (inclusive..exclusive) ─────
_AUDIT_PARTITIONS = [
    ("2026_05", "2026-05-01", "2026-06-01"),
    ("2026_06", "2026-06-01", "2026-07-01"),
    ("2026_07", "2026-07-01", "2026-08-01"),
    ("2026_08", "2026-08-01", "2026-09-01"),
    ("2026_09", "2026-09-01", "2026-10-01"),
    ("2026_10", "2026-10-01", "2026-11-01"),
    ("2026_11", "2026-11-01", "2026-12-01"),
    ("2026_12", "2026-12-01", "2027-01-01"),
    ("2027_01", "2027-01-01", "2027-02-01"),
    ("2027_02", "2027-02-01", "2027-03-01"),
    ("2027_03", "2027-03-01", "2027-04-01"),
    ("2027_04", "2027-04-01", "2027-05-01"),
]


def upgrade() -> None:
    # ── oauth_credentials ─────────────────────────────────────────────────
    op.create_table(
        "oauth_credentials",
        sa.Column("id", sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("scopes", sa.Text(), nullable=False),
        sa.Column("encrypted_refresh_token", sa.LargeBinary(), nullable=False),
        sa.Column("encrypted_access_token", sa.LargeBinary(), nullable=True),
        sa.Column("access_token_expires_at", sa.DateTime(), nullable=True),
        sa.Column("last_refreshed_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_oauth_credentials"),
        sa.UniqueConstraint("provider", name="uq_oauth_credentials_provider"),
    )

    # ── messages ──────────────────────────────────────────────────────────
    op.create_table(
        "messages",
        sa.Column("id", sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column("thread_id", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tokens", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_messages"),
    )
    op.create_index("ix_messages_thread_id", "messages", ["thread_id"])
    op.create_index("ix_messages_created_at", "messages", ["created_at"])

    # ── audit_log: declaratively partitioned by RANGE(timestamp) ──────────
    # SQLAlchemy's create_table doesn't speak PARTITION BY, so we use raw SQL.
    op.execute(
        """
        CREATE TABLE audit_log (
            id                BIGSERIAL,
            timestamp         TIMESTAMP NOT NULL DEFAULT NOW(),
            user_id           BIGINT NOT NULL,
            correlation_id    TEXT,
            tool_name         TEXT NOT NULL,
            parameters_json   JSONB NOT NULL,
            result_status     TEXT NOT NULL,
            response_summary  TEXT,
            PRIMARY KEY (id, timestamp)
        ) PARTITION BY RANGE (timestamp);
        """
    )
    op.execute(
        "CREATE INDEX ix_audit_log_timestamp ON audit_log (timestamp);"
    )
    op.execute(
        "CREATE INDEX ix_audit_log_user_id ON audit_log (user_id);"
    )
    op.execute(
        "CREATE INDEX ix_audit_log_correlation_id ON audit_log (correlation_id);"
    )

    for suffix, start, end in _AUDIT_PARTITIONS:
        op.execute(
            f"""
            CREATE TABLE audit_log_{suffix}
            PARTITION OF audit_log
            FOR VALUES FROM ('{start}') TO ('{end}');
            """
        )

    # Append-only enforcement note:
    #   The app role (e.g. `jarvis_app`) should have INSERT and SELECT but NOT
    #   UPDATE/DELETE on audit_log. Granting this is a one-time DBA action; not
    #   done here because the role name + ownership pattern depends on the
    #   deploy environment. Runbook lands with the production role setup.


def downgrade() -> None:
    for suffix, _start, _end in reversed(_AUDIT_PARTITIONS):
        op.execute(f"DROP TABLE IF EXISTS audit_log_{suffix};")
    op.execute("DROP TABLE IF EXISTS audit_log;")
    op.drop_index("ix_messages_created_at", table_name="messages")
    op.drop_index("ix_messages_thread_id", table_name="messages")
    op.drop_table("messages")
    op.drop_table("oauth_credentials")


# Silence pyflakes for unused imports kept available for future migration edits.
_ = postgresql
