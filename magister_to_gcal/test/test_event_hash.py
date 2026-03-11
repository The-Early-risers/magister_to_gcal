import pytest
from datetime import datetime, timedelta
from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.calendar_targets.google_calendar import _event_hash


@pytest.fixture
def base_ev(tz):
    """Provides a baseline event for comparison."""
    return AgendaEvent(
        uid="123",
        title="Math",
        start=datetime(2026, 1, 1, 10, 0, tzinfo=tz),
        end=datetime(2026, 1, 1, 11, 0, tzinfo=tz),
        location="Room A",
        description="Homework: page 10",
    )


def test_same_event_same_hash(base_ev):
    """Verify that identical events produce identical hashes."""
    h1 = _event_hash(base_ev)
    h2 = _event_hash(base_ev)
    assert h1 == h2


def test_hash_sensitivity(base_ev, tz):
    """Verify that changing any relevant field changes the hash."""
    baseline = _event_hash(base_ev)

    # Title change
    assert (
        _event_hash(base_ev.__class__(**{**base_ev.__dict__, "title": "New Title"}))
        != baseline
    )

    # Start change
    assert (
        _event_hash(
            base_ev.__class__(
                **{**base_ev.__dict__, "start": base_ev.start + timedelta(minutes=1)}
            )
        )
        != baseline
    )

    # End change
    assert (
        _event_hash(
            base_ev.__class__(
                **{**base_ev.__dict__, "end": base_ev.end + timedelta(minutes=1)}
            )
        )
        != baseline
    )

    # Location change
    assert (
        _event_hash(base_ev.__class__(**{**base_ev.__dict__, "location": "Room B"}))
        != baseline
    )

    # Description change
    assert (
        _event_hash(
            base_ev.__class__(**{**base_ev.__dict__, "description": "New notes"})
        )
        != baseline
    )


def test_uid_sensitivity(base_ev):
    """Verify that changing the UID also changes the hash (prevents collision across events)."""
    h1 = _event_hash(base_ev)
    ev2 = base_ev.__class__(**{**base_ev.__dict__, "uid": "456"})
    assert _event_hash(ev2) != h1
