"""US-1.13 (partial): append-only audit_log writer."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from jarvis.db.audit import write_audit_log
from jarvis.db.models.audit import AuditLog


class _CapturingSession:
    """Stand-in for an AsyncSession that records what gets added."""

    def __init__(self, rows: list[AuditLog]) -> None:
        self._rows = rows

    def add(self, obj: AuditLog) -> None:
        self._rows.append(obj)


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[AuditLog]]:
    """Patch session_scope so writes are captured instead of hitting Postgres."""
    rows: list[AuditLog] = []

    @asynccontextmanager
    async def fake_scope() -> AsyncIterator[_CapturingSession]:
        yield _CapturingSession(rows)

    monkeypatch.setattr("jarvis.db.audit.session_scope", fake_scope)
    yield rows


@pytest.mark.asyncio
async def test_write_audit_log_inserts_row(captured: list[AuditLog]) -> None:
    await write_audit_log(
        user_id=111,
        tool_name="list_calendar_events",
        parameters_json={"day": "today"},
        result_status="success",
        correlation_id="upd-42",
        response_summary="3 events",
    )

    assert len(captured) == 1
    row = captured[0]
    assert row.user_id == 111
    assert row.tool_name == "list_calendar_events"
    assert row.parameters_json == {"day": "today"}
    assert row.result_status == "success"
    assert row.correlation_id == "upd-42"
    assert row.response_summary == "3 events"
    # timestamp is the DB server default — not set in app code.
    assert row.timestamp is None


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["success", "failure", "cancelled", "pending"])
async def test_write_audit_log_each_status(captured: list[AuditLog], status: Any) -> None:
    await write_audit_log(
        user_id=1,
        tool_name="t",
        parameters_json={},
        result_status=status,
    )
    assert captured[0].result_status == status


@pytest.mark.asyncio
async def test_write_audit_log_optional_fields_default_none(captured: list[AuditLog]) -> None:
    await write_audit_log(
        user_id=1,
        tool_name="t",
        parameters_json={},
        result_status="success",
    )
    row = captured[0]
    assert row.correlation_id is None
    assert row.response_summary is None


@pytest.mark.asyncio
async def test_write_audit_log_swallows_db_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A DB failure during audit must never propagate to the caller."""

    class _FailingSession:
        def add(self, obj: AuditLog) -> None:
            raise RuntimeError("db down")

    @asynccontextmanager
    async def failing_scope() -> AsyncIterator[_FailingSession]:
        yield _FailingSession()

    monkeypatch.setattr("jarvis.db.audit.session_scope", failing_scope)

    # Must not raise.
    await write_audit_log(
        user_id=1,
        tool_name="t",
        parameters_json={},
        result_status="failure",
    )
