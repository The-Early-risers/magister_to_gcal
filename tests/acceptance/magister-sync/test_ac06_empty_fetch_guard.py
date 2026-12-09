"""Acceptance tests for criterion AC-06: Empty-fetch guard.

Criterion: A fetch returning zero events while the state holds at least one
event inside the window deletes nothing and creates nothing, and fails the
run with an error that says the fetch was empty while events were expected.
A fetch returning zero events with no stored events in the window succeeds
and changes nothing.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from magister_to_gcal.sync.diff import EmptyFetchError, sync_events
from magister_to_gcal.sync.state import StateStore

TZ = ZoneInfo("Europe/Amsterdam")


def _window():
    base = datetime(2026, 12, 10, 0, 0, 0, tzinfo=TZ)
    return base, base + timedelta(days=14)


def test_empty_fetch_with_inside_window_event_raises(tmp_path: Path) -> None:
    """AC-06: empty fetch while state has inside-window event raises EmptyFetchError."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    state.upsert("uid-1", "gcal-1", "hash1", event_start=window_start + timedelta(hours=1))

    with pytest.raises(EmptyFetchError):
        with patch("magister_to_gcal.calendar_targets.google_calendar.delete_event"):
            with patch("magister_to_gcal.calendar_targets.google_calendar.upsert_event"):
                sync_events("cal-id", [], state, window_start, window_end)


def test_empty_fetch_guard_deletes_nothing(tmp_path: Path) -> None:
    """AC-06: when EmptyFetchError fires, no deletion or creation occurs."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    state.upsert("uid-1", "gcal-1", "hash1", event_start=window_start + timedelta(hours=1))

    deleted = []
    created = []

    def fake_delete(cal_id: str, eid: str) -> None:
        deleted.append(eid)

    def fake_upsert(cal_id: str, ev, existing) -> str:
        created.append(ev)
        return "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=fake_delete,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
        pytest.raises(EmptyFetchError),
    ):
        sync_events("cal-id", [], state, window_start, window_end)

    assert deleted == []
    assert created == []


def test_empty_fetch_error_message_mentions_empty(tmp_path: Path) -> None:
    """AC-06: EmptyFetchError message describes why the run failed."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    state.upsert("uid-1", "gcal-1", "hash1", event_start=window_start + timedelta(hours=1))

    with pytest.raises(EmptyFetchError) as exc_info:
        with patch("magister_to_gcal.calendar_targets.google_calendar.delete_event"):
            with patch("magister_to_gcal.calendar_targets.google_calendar.upsert_event"):
                sync_events("cal-id", [], state, window_start, window_end)

    msg = str(exc_info.value).lower()
    assert "empty" in msg or "zero" in msg or "no event" in msg


def test_empty_fetch_with_no_inside_window_events_succeeds(tmp_path: Path) -> None:
    """AC-06: empty fetch with no inside-window stored events succeeds silently."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    # Store only an event outside the window
    past_start = window_start - timedelta(days=1)
    state.upsert("uid-past", "gcal-past", "hash-past", event_start=past_start)

    deleted = []
    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=lambda c, e: deleted.append(e),
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            return_value="gcal-new",
        ),
    ):
        result = sync_events("cal-id", [], state, window_start, window_end)

    assert deleted == []
    assert result.created == 0
    assert result.deleted == 0
