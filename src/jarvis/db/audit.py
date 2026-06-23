"""Append-only writer for the audit_log table. See SPEC US-1.13, US-X.8.

Every tool execution is recorded here regardless of outcome. The table is
append-only — the production app role has DELETE/UPDATE revoked — so this module
only ever INSERTs. Reads (the `/audit` slash-command, Slice 5) use a separate path.

Audit writing is best-effort observability: a failure to record an audit row must
never break the user-facing flow that triggered it. Errors are logged and swallowed.
"""

from __future__ import annotations

from typing import Any, Literal

from jarvis.core.logging import get_logger
from jarvis.db.models.audit import AuditLog
from jarvis.db.session import session_scope

log = get_logger(__name__)

ResultStatus = Literal["success", "failure", "cancelled", "pending"]


async def write_audit_log(
    *,
    user_id: int,
    tool_name: str,
    parameters_json: dict[str, Any],
    result_status: ResultStatus,
    correlation_id: str | None = None,
    response_summary: str | None = None,
) -> None:
    """Append one row to audit_log. Best-effort — never raises to the caller.

    `timestamp` is left to the DB server default (``func.now()`` on the model);
    do not set it in app code.
    """
    try:
        async with session_scope() as session:
            session.add(
                AuditLog(
                    user_id=user_id,
                    correlation_id=correlation_id,
                    tool_name=tool_name,
                    parameters_json=parameters_json,
                    result_status=result_status,
                    response_summary=response_summary,
                )
            )
    except Exception:
        # Auditing must not break the action it records. Log and move on.
        log.exception(
            "audit_write_failed",
            tool_name=tool_name,
            result_status=result_status,
        )
