"""US-1.11: timezone helpers + Israel DST boundary coverage."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from jarvis.core.datetime import (
    format_for_prompt,
    now_local,
    now_utc,
    to_local,
    to_utc,
)

JERUSALEM = ZoneInfo("Asia/Jerusalem")


def test_now_utc_is_aware_and_utc() -> None:
    dt = now_utc()
    assert dt.tzinfo is UTC


def test_now_local_is_aware_and_jerusalem(settings_env: object) -> None:
    dt = now_local()
    assert dt.tzinfo is not None
    # tzname is IST or IDT depending on the season; both contain "I"+"T"
    assert dt.tzname() in {"IST", "IDT"}


def test_to_local_rejects_naive(settings_env: object) -> None:
    with pytest.raises(ValueError, match="naive"):
        to_local(datetime(2026, 5, 17, 12, 0))


def test_to_utc_rejects_naive(settings_env: object) -> None:
    with pytest.raises(ValueError, match="naive"):
        to_utc(datetime(2026, 5, 17, 12, 0))


def test_round_trip_utc_local_utc(settings_env: object) -> None:
    original = datetime(2026, 5, 17, 12, 0, tzinfo=UTC)
    assert to_utc(to_local(original)) == original


def test_dst_before_spring_transition_is_ist(settings_env: object) -> None:
    """Israel DST 2026: starts Friday 2026-03-27. Before that, IST (UTC+2)."""
    dt = datetime(2026, 3, 26, 12, 0, tzinfo=JERUSALEM)
    assert dt.utcoffset().total_seconds() == 2 * 3600  # type: ignore[union-attr]
    assert dt.tzname() == "IST"


def test_dst_after_spring_transition_is_idt(settings_env: object) -> None:
    """Israel DST 2026: after 2026-03-27, IDT (UTC+3)."""
    dt = datetime(2026, 3, 28, 12, 0, tzinfo=JERUSALEM)
    assert dt.utcoffset().total_seconds() == 3 * 3600  # type: ignore[union-attr]
    assert dt.tzname() == "IDT"


def test_dst_before_fall_transition_is_idt(settings_env: object) -> None:
    """Israel DST 2026: ends last Sunday in October = 2026-10-25. Before that, IDT."""
    dt = datetime(2026, 10, 24, 12, 0, tzinfo=JERUSALEM)
    assert dt.utcoffset().total_seconds() == 3 * 3600  # type: ignore[union-attr]
    assert dt.tzname() == "IDT"


def test_dst_after_fall_transition_is_ist(settings_env: object) -> None:
    """Israel DST 2026: after 2026-10-25, IST (UTC+2)."""
    dt = datetime(2026, 10, 26, 12, 0, tzinfo=JERUSALEM)
    assert dt.utcoffset().total_seconds() == 2 * 3600  # type: ignore[union-attr]
    assert dt.tzname() == "IST"


def test_dst_summer_is_idt(settings_env: object) -> None:
    """Sanity: a clearly-summer date is IDT."""
    dt = datetime(2026, 7, 15, 12, 0, tzinfo=JERUSALEM)
    assert dt.tzname() == "IDT"


def test_dst_winter_is_ist(settings_env: object) -> None:
    """Sanity: a clearly-winter date is IST."""
    dt = datetime(2026, 12, 15, 12, 0, tzinfo=JERUSALEM)
    assert dt.tzname() == "IST"


def test_format_for_prompt_contains_weekday_date_time_tz(settings_env: object) -> None:
    # Sunday, 2026-05-17, summer (IDT)
    dt = datetime(2026, 5, 17, 14, 30, tzinfo=UTC)  # 17:30 IDT
    formatted = format_for_prompt(dt)
    assert "Sunday" in formatted
    assert "2026-05-17" in formatted
    assert "17:30" in formatted
    assert "Asia/Jerusalem" in formatted
    assert "IDT" in formatted
    assert "UTC+03:00" in formatted


def test_format_for_prompt_default_uses_now(settings_env: object) -> None:
    """Calling with no arg formats current local time. Just sanity — no value assertion."""
    formatted = format_for_prompt()
    assert "Asia/Jerusalem" in formatted
