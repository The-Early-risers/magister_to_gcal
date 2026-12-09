"""Acceptance tests for criterion AC-05: Window-limited deletion.

Criterion: A stored event that is absent from the fetch is deleted if its
start is inside [window_start, window_end), and kept if its start is before
the window. Old rows without a start are treated as outside the window (kept).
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
    """Return (window_start, window_end) = [base, base+14 days)."""
    base = datetime(2026, 12, 10, 0, 0, 0, tzinfo=TZ)
    return base, base + timedelta(days=14)


def _make_event(uid: str, start: datetime) -> AgendaEvent:
    return AgendaEvent(
        uid=uid,
        title=f"Lesson {uid}",
        start=start,
        end=start + timedelta(hours=1),
    )


def test_inside_window_absent_event_deleted_when_other_present(tmp_path: Path) -> None:
    """AC-05: absent inside-window event deleted; present inside-window event kept."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    start_kept = window_start + timedelta(hours=1)
    start_missing = window_start + timedelta(hours=2)

    state.upsert("uid-kept", "gcal-kept-001", "hash1", event_start=start_kept)
    state.upsert("uid-missing", "gcal-missing-001", "hash2", event_start=start_missing)

    ev_kept = _make_event("uid-kept", start_kept)

    deleted_ids = []
    upserted = []

    def fake_delete(cal_id: str, event_id: str) -> None:
        deleted_ids.append(event_id)

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        upserted.append(ev.uid)
        return existing_id or "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=fake_delete,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
    ):
        sync_events("cal-id", [ev_kept], state, window_start, window_end)

    assert "gcal-missing-001" in deleted_ids
    assert "gcal-kept-001" not in deleted_ids


def test_outside_window_absent_event_is_kept(tmp_path: Path) -> None:
    """AC-05: event before window start is not deleted even if absent from fetch."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    before_start = window_start - timedelta(days=1)
    inside_start = window_start + timedelta(hours=1)

    state.upsert("uid-past", "gcal-past-001", "hash-past", event_start=before_start)
    state.upsert("uid-inside", "gcal-inside-001", "hash-inside", event_start=inside_start)

    ev_inside = _make_event("uid-inside", inside_start)

    deleted_ids = []

    def fake_delete(cal_id: str, event_id: str) -> None:
        deleted_ids.append(event_id)

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        return existing_id or "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=fake_delete,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
    ):
        sync_events("cal-id", [ev_inside], state, window_start, window_end)

    assert "gcal-past-001" not in deleted_ids


def test_null_start_row_is_kept(tmp_path: Path) -> None:
    """AC-05: old-version row with NULL start is treated as outside window (kept)."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()
    inside_start = window_start + timedelta(hours=1)

    # Row with no event_start (old version)
    state.upsert("uid-legacy", "gcal-legacy-001", "hash-legacy", event_start=None)
    state.upsert("uid-inside", "gcal-inside-001", "hash-inside", event_start=inside_start)

    ev_inside = _make_event("uid-inside", inside_start)

    deleted_ids = []

    def fake_delete(cal_id: str, event_id: str) -> None:
        deleted_ids.append(event_id)

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        return existing_id or "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=fake_delete,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
    ):
        sync_events("cal-id", [ev_inside], state, window_start, window_end)

    assert "gcal-legacy-001" not in deleted_ids


def test_window_end_is_exclusive(tmp_path: Path) -> None:
    """AC-05: an event whose start equals window_end is kept (exclusive boundary)."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start, window_end = _window()

    # Event starts exactly at window_end
    state.upsert("uid-at-end", "gcal-at-end-001", "hash-end", event_start=window_end)
    # One inside event so empty-fetch guard doesn't fire
    inside_start = window_start + timedelta(hours=1)
    state.upsert("uid-inside", "gcal-inside-001", "hash-inside", event_start=inside_start)

    ev_inside = _make_event("uid-inside", inside_start)

    deleted_ids = []

    def fake_delete(cal_id: str, event_id: str) -> None:
        deleted_ids.append(event_id)

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        return existing_id or "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event",
            side_effect=fake_delete,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
    ):
        sync_events("cal-id", [ev_inside], state, window_start, window_end)

    assert "gcal-at-end-001" not in deleted_ids
