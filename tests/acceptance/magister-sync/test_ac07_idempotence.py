"""Acceptance tests for criterion AC-07: Idempotence.

Criterion: Two consecutive syncs with the same fetch produce zero creates,
updates and deletes on the second run.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.sync.diff import sync_events
from magister_to_gcal.sync.state import StateStore

TZ = ZoneInfo("Europe/Amsterdam")


def _window():
    base = datetime(2026, 12, 10, 0, 0, 0, tzinfo=TZ)
    return base, base + timedelta(days=14)


def _event(uid: str, offset_hours: int = 1) -> AgendaEvent:
    base = datetime(2026, 12, 10, 0, 0, 0, tzinfo=TZ)
    start = base + timedelta(hours=offset_hours)
    return AgendaEvent(uid=uid, title="Lesson", start=start, end=start + timedelta(hours=1))


def test_second_sync_creates_nothing(tmp_path: Path) -> None:
    """AC-07: second sync with same events creates zero events."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    events = [_event("uid-1", 1), _event("uid-2", 2)]

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        return f"gcal-{ev.uid}"

    # First sync: both events are new
    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
        patch("magister_to_gcal.calendar_targets.google_calendar.delete_event"),
    ):
        r1 = sync_events("cal-id", events, state, window_start, window_end)

    assert r1.created == 2

    # Second sync: same events, state already populated
    upsert_calls = []

    def fake_upsert2(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        upsert_calls.append((ev.uid, existing_id))
        return existing_id or f"gcal-{ev.uid}"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert2,
        ),
        patch("magister_to_gcal.calendar_targets.google_calendar.delete_event") as mock_del,
    ):
        r2 = sync_events("cal-id", events, state, window_start, window_end)

    assert r2.created == 0
    assert r2.updated == 0
    assert r2.deleted == 0
    mock_del.assert_not_called()
