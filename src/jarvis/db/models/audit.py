"""audit_log — append-only record of every tool execution. See SPEC US-1.13, US-X.8.

The physical table is **declaratively partitioned by month** on `timestamp`; the
SQL for that lives in the initial Alembic migration (see `migrations/versions/`).
The ORM mapping below treats it as a single logical table.

App-role DELETE / UPDATE permissions are revoked in production — append-only.
Operationally, the worker writes via `INSERT INTO audit_log ...`; the `/audit`
slash-command reads via `SELECT`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from jarvis.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        primary_key=True,  # part of PK because table is partitioned on it
        index=True,
        server_default=func.now(),
    )
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    tool_name: Mapped[str] = mapped_column(Text)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSONB)
    result_status: Mapped[str] = mapped_column(Text)  # success | failure | cancelled | pending
    response_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
