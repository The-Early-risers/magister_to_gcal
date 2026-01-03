import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.sync.state import StateStore
from magister_to_gcal.sync.diff import sync_events


@pytest.fixture
def mock_gcal(monkeypatch):
    """Mocks the Google Calendar upsert and delete functions."""
    upsert = MagicMock(side_effect=lambda cal_id, ev, ext_id: f"gcal-{ev.uid}")
    delete = MagicMock()

    monkeypatch.setattr("magister_to_gcal.sync.diff.upsert_event", upsert)
    monkeypatch.setattr("magister_to_gcal.sync.diff.delete_event", delete)

    return {"upsert": upsert, "delete": delete}


@pytest.fixture
def state(tmp_db_path):
    """Provides a fresh StateStore using a temporary database."""
    return StateStore(str(tmp_db_path))


def create_event(uid: str, title: str, tz) -> AgendaEvent:
    start = datetime(2026, 1, 1, 10, 0, tzinfo=tz)
    return AgendaEvent(
        uid=uid,
        title=title,
        start=start,
        end=start + timedelta(hours=1)
    )


def test_creates_new_events(state, mock_gcal, tz):
    """Verify sync creates new events when state is empty."""
    events = [
        create_event("uid-1", "Math", tz),
        create_event("uid-2", "Physics", tz)
    ]

    sync_events("cal-123", events, state)

    # Assert upsert called twice with no existing ID
    assert mock_gcal["upsert"].call_count == 2
    mock_gcal["upsert"].assert_any_call("cal-123", events[0], None)
    mock_gcal["upsert"].assert_any_call("cal-123", events[1], None)

    # Assert state is updated
    assert state.list_uids() == {"uid-1", "uid-2"}
    assert state.get("uid-1").gcal_event_id == "gcal-uid-1"


def test_skips_unchanged_events(state, mock_gcal, tz):
    """Verify sync does not call Google if nothing changed."""
    events = [create_event("uid-1", "Math", tz)]

    # First sync
    sync_events("cal-1", events, state)
    assert mock_gcal["upsert"].call_count == 1

    # Second sync (identical)
    mock_gcal["upsert"].reset_mock()
    sync_events("cal-1", events, state)

    assert mock_gcal["upsert"].call_count == 0


def test_updates_changed_event(state, mock_gcal, tz):
    """Verify sync calls update if event content changes."""
    ev_v1 = create_event("uid-1", "Math", tz)
    sync_events("cal-1", [ev_v1], state)

    # Change title
    ev_v2 = create_event("uid-1", "Advanced Math", tz)
    mock_gcal["upsert"].reset_mock()

    sync_events("cal-1", [ev_v2], state)

    # Assert update called with the existing gcal ID
    mock_gcal["upsert"].assert_called_once_with("cal-1", ev_v2, "gcal-uid-1")


def test_deletes_missing_events(state, mock_gcal, tz):
    """Verify sync deletes events from Google that are no longer in source."""
    ev1 = create_event("uid-1", "Math", tz)
    ev2 = create_event("uid-2", "Physics", tz)

    sync_events("cal-1", [ev1, ev2], state)
    assert state.list_uids() == {"uid-1", "uid-2"}

    # Sync again with only ev1
    sync_events("cal-1", [ev1], state)

    # Assert delete called for uid-2
    mock_gcal["delete"].assert_called_once_with("cal-1", "gcal-uid-2")
    assert state.list_uids() == {"uid-1"}
    assert state.get("uid-2") is None