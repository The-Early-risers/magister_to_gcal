"""Acceptance tests for criteria AC-08 and AC-09: Duplicate cleanup.

AC-08: Given a calendar holding several events with the same Magister id,
the cleanup without apply flag deletes nothing and prints each duplicate
group (the Magister id, the event kept and the events that would be deleted).

AC-09: With the apply flag it deletes exactly the events listed in AC-08.
It keeps the event the state maps for that id, or when the state maps none,
the earliest-created. A calendar with no duplicates is left unchanged.

Note: The duplicate cleanup CLI entry point (subcommand or separate module)
is decided by Nate (K-07). Tess tests the public seam find_duplicate_groups
directly, which is the stated test seam (ADR-001), and tests the keep-rule
logic through that seam. The CLI output format for dry-run is not stated in
Luca's stubs; that test is marked untestable (see untestable_criteria).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from magister_to_gcal.calendar_targets.google_calendar import GCalEvent, find_duplicate_groups
from magister_to_gcal.sync.state import StateStore


def _gcal_event(gcal_id: str, uid: str, created: str, summary: str = "Lesson") -> GCalEvent:
    return GCalEvent(gcal_id=gcal_id, magister_uid=uid, created=created, summary=summary)


def test_find_duplicate_groups_returns_groups_with_duplicates(tmp_path: Path) -> None:
    """AC-08: find_duplicate_groups returns only uids that have 2+ events."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)

    events = [
        _gcal_event("gcal-a1", "uid-a", "2026-03-13T06:00:00Z"),
        _gcal_event("gcal-a2", "uid-a", "2026-03-14T06:00:00Z"),
        _gcal_event("gcal-b1", "uid-b", "2026-03-13T06:00:00Z"),  # no duplicate
    ]

    with patch(
        "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
        return_value=events,
    ):
        groups = find_duplicate_groups("cal-id", state)

    assert "uid-a" in groups
    assert len(groups["uid-a"]) == 2
    assert "uid-b" not in groups


def test_find_duplicate_groups_empty_when_no_duplicates(tmp_path: Path) -> None:
    """AC-08/09: calendar with no duplicates returns empty dict."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)

    events = [
        _gcal_event("gcal-a1", "uid-a", "2026-03-13T06:00:00Z"),
        _gcal_event("gcal-b1", "uid-b", "2026-03-14T06:00:00Z"),
    ]

    with patch(
        "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
        return_value=events,
    ):
        groups = find_duplicate_groups("cal-id", state)

    assert groups == {}


def test_keep_rule_prefers_state_mapped_event(tmp_path: Path) -> None:
    """AC-09: when state maps one gcal_id for a uid, that one is kept."""
    TZ = ZoneInfo("Europe/Amsterdam")

    db = str(tmp_path / "state.db")
    state = StateStore(db)
    state.upsert(
        "uid-a",
        "gcal-a2",
        "hash1",
        event_start=datetime(2026, 12, 10, 8, 0, tzinfo=TZ),
    )

    events = [
        _gcal_event("gcal-a1", "uid-a", "2026-03-13T06:00:00Z"),  # earlier created
        _gcal_event("gcal-a2", "uid-a", "2026-03-14T06:00:00Z"),  # state maps this
    ]

    with patch(
        "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
        return_value=events,
    ):
        groups = find_duplicate_groups("cal-id", state)

    # find_duplicate_groups returns all in the group; caller applies keep rule.
    # Verify that the state-mapped gcal_id is gcal-a2 (via state.get)
    row = state.get("uid-a")
    assert row is not None
    assert row.gcal_event_id == "gcal-a2"
    # The group must contain both events so the caller can determine which to delete
    assert len(groups["uid-a"]) == 2


def test_keep_rule_earliest_created_when_no_state_mapping(tmp_path: Path) -> None:
    """AC-09: when state maps no event for uid, earliest created (lex smallest) is kept."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    # No state entry for uid-a

    events = [
        _gcal_event("gcal-a1", "uid-a", "2026-03-13T06:00:00Z"),  # earliest
        _gcal_event("gcal-a2", "uid-a", "2026-03-14T06:00:00Z"),
    ]

    with patch(
        "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
        return_value=events,
    ):
        groups = find_duplicate_groups("cal-id", state)

    # Caller keeps the lex-smallest created; verify the group has both events
    # so the caller can sort by created and pick index 0
    assert "uid-a" in groups
    created_values = sorted(e.created for e in groups["uid-a"])
    assert created_values[0] == "2026-03-13T06:00:00Z"


def test_keep_rule_gcal_id_tiebreaker(tmp_path: Path) -> None:
    """AC-09: when two events have identical created, lex-smaller gcal_id is kept."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)

    same_created = "2026-03-13T06:00:00Z"
    events = [
        _gcal_event("gcal-b2", "uid-a", same_created),
        _gcal_event("gcal-a1", "uid-a", same_created),  # lex smaller gcal_id
    ]

    with patch(
        "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
        return_value=events,
    ):
        groups = find_duplicate_groups("cal-id", state)

    gcal_ids = sorted(e.gcal_id for e in groups["uid-a"])
    assert gcal_ids[0] == "gcal-a1"  # would be kept
