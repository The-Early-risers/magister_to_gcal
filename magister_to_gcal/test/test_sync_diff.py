# WHAT:    Unit tests for sync_events: create/update/skip counts, window-limited deletion across
#          a mixed state, the empty-fetch guard and the start backfill for old rows.
# WHY:     The sync is the only code that deletes from Ella's calendar; its safety rules
#          (brief item 3) are tested end to end here as well as in the frozen tests.
# ASSUMES: The calendar target is patched at the module (google_calendar); no network.
# BREAKS:  Nothing; tests only.

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.sync.diff import EmptyFetchError, sync_events
from magister_to_gcal.sync.state import StateStore


@pytest.fixture
def gcal(monkeypatch):
    upsert = MagicMock(
        side_effect=lambda cal_id, ev, ext_id: ext_id or f"gcal-{ev.uid}"
    )
    delete = MagicMock()
    monkeypatch.setattr(
        "magister_to_gcal.calendar_targets.google_calendar.upsert_event", upsert
    )
    monkeypatch.setattr(
        "magister_to_gcal.calendar_targets.google_calendar.delete_event", delete
    )
    return {"upsert": upsert, "delete": delete}


@pytest.fixture
def state(tmp_db_path):
    return StateStore(str(tmp_db_path))


@pytest.fixture
def window(tz):
    start = datetime(2026, 1, 5, 0, 0, tzinfo=tz)
    return start, start + timedelta(days=14)


def ev(uid, title, start):
    return AgendaEvent(
        uid=uid, title=title, start=start, end=start + timedelta(hours=1)
    )


def test_creates_then_updates_then_skips(state, gcal, window):
    t = window[0] + timedelta(hours=9)
    r1 = sync_events("cal", [ev("u1", "Math", t)], state, *window)
    r2 = sync_events("cal", [ev("u1", "Advanced Math", t)], state, *window)
    r3 = sync_events("cal", [ev("u1", "Advanced Math", t)], state, *window)
    assert (r1.created, r1.updated) == (1, 0)
    assert (r2.created, r2.updated) == (0, 1)
    assert (r3.created, r3.updated, r3.deleted) == (0, 0, 0)
    gcal["upsert"].assert_called_with("cal", ev("u1", "Advanced Math", t), "gcal-u1")


def test_deletion_only_inside_window_across_mixed_state(state, gcal, window):
    """Kai K-12 / Luca D-11: only the inside-window missing event is deleted."""
    ws, we = window
    state.upsert("kept", "g-kept", "h", event_start=ws + timedelta(hours=1))
    state.upsert("missing", "g-missing", "h", event_start=ws + timedelta(hours=2))
    state.upsert("past", "g-past", "h", event_start=ws - timedelta(days=1))
    state.upsert("legacy", "g-legacy", "h", event_start=None)

    result = sync_events(
        "cal", [ev("kept", "L", ws + timedelta(hours=1))], state, ws, we
    )

    gcal["delete"].assert_called_once_with("cal", "g-missing")
    assert result.deleted == 1
    assert state.list_uids() == {"kept", "past", "legacy"}


def test_empty_fetch_guard_changes_nothing(state, gcal, window):
    state.upsert("u1", "g1", "h", event_start=window[0] + timedelta(hours=1))
    with pytest.raises(EmptyFetchError, match="empty"):
        sync_events("cal", [], state, *window)
    gcal["upsert"].assert_not_called()
    gcal["delete"].assert_not_called()
    assert state.list_uids() == {"u1"}


def test_unchanged_old_row_gets_its_start_without_a_calendar_call(state, gcal, window):
    from magister_to_gcal.calendar_targets.google_calendar import _event_hash

    t = window[0] + timedelta(hours=9)
    event = ev("u1", "Math", t)
    state.upsert("u1", "g1", _event_hash(event), event_start=None)
    sync_events("cal", [event], state, *window)
    gcal["upsert"].assert_not_called()
    assert state.get("u1").event_start == t


def test_counts_fetched_and_skipped(state, gcal, window):
    result = sync_events("cal", [ev("u1", "M", window[0])], state, *window, skipped=2)
    assert (result.fetched, result.skipped) == (3, 2)
