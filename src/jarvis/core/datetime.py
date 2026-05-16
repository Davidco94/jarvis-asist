"""Timezone helpers — store UTC, present operator-local. See SPEC US-1.11."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from jarvis.core.settings import get_settings


def _operator_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().tz)


def now_utc() -> datetime:
    """Aware UTC datetime."""
    return datetime.now(UTC)


def now_local() -> datetime:
    """Aware datetime in the operator's configured timezone."""
    return now_utc().astimezone(_operator_tz())


def to_local(dt: datetime) -> datetime:
    """Convert any aware datetime to the operator's timezone. Naive input is rejected."""
    if dt.tzinfo is None:
        raise ValueError("Refusing naive datetime; call sites must pass aware datetimes")
    return dt.astimezone(_operator_tz())


def to_utc(dt: datetime) -> datetime:
    """Convert any aware datetime to UTC. Naive input is rejected."""
    if dt.tzinfo is None:
        raise ValueError("Refusing naive datetime; call sites must pass aware datetimes")
    return dt.astimezone(UTC)


def format_for_prompt(dt: datetime | None = None) -> str:
    """Human-readable local-timezone string for system-prompt injection.

    Example: "Sunday, 2026-05-17 14:30 Asia/Jerusalem (IDT, UTC+03:00)".
    Designed to give the LLM enough context to resolve "מחר", "next Tuesday", etc.
    """
    local = to_local(dt) if dt is not None else now_local()
    weekday = local.strftime("%A")
    ymd = local.strftime("%Y-%m-%d")
    hm = local.strftime("%H:%M")
    tzname = local.tzname() or ""
    offset = local.strftime("%z")
    offset_fmt = f"UTC{offset[:3]}:{offset[3:]}" if offset else ""
    parts = [f"{weekday}, {ymd} {hm}", get_settings().tz, f"({tzname}, {offset_fmt})"]
    return " ".join(parts)
