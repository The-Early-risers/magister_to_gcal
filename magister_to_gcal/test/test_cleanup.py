# WHAT:    Tests for the duplicate cleanup command: the dry-run listing, apply, and a calendar
#          without duplicates (brief criteria 8 and 9, Tess's AC-08 output question).
# WHY:     This is the only command that deletes in bulk from the family calendar.
# ASSUMES: The calendar is faked at the google_calendar module; no network.
# BREAKS:  Nothing; tests only.

from unittest.mock import patch

import pytest

from magister_to_gcal import cleanup
from magister_to_gcal.calendar_targets.google_calendar import GCalEvent
from magister_to_gcal.sync.state import StateStore

EVENTS = [
    GCalEvent("g-a1", "uid-a", "2026-03-13T21:51:00Z", "L"),
    GCalEvent("g-a2", "uid-a", "2026-03-16T05:00:00Z", "L"),
    GCalEvent("g-a3", "uid-a", "2026-03-17T05:00:00Z", "L"),
    GCalEvent("g-b1", "uid-b", "2026-03-13T21:51:00Z", "L"),
    GCalEvent("g-b2", "uid-b", "2026-03-16T05:00:00Z", "L"),
    GCalEvent("g-c1", "uid-c", "2026-03-13T21:51:00Z", "L"),
]


@pytest.fixture
def state(tmp_path):
    s = StateStore(str(tmp_path / "state.db"))
    s.upsert("uid-b", "g-b2", "h")  # the state maps the later copy of uid-b
    return s


def _run(state, apply, events=EVENTS):
    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.list_events_with_magister_uid",
            return_value=events,
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.delete_event"
        ) as delete,
    ):
        deleted = cleanup.run("cal", state, apply)
    return deleted, delete


def test_dry_run_lists_groups_and_deletes_nothing(state, capsys):
    deleted, delete = _run(state, apply=False)
    out = capsys.readouterr().out.splitlines()
    assert deleted == 0
    delete.assert_not_called()
    assert (
        out[0]
        == "uid uid-a: keep g-a1 (created 2026-03-13T21:51:00Z), delete g-a2 g-a3"
    )
    assert out[1] == "uid uid-b: keep g-b2 (created 2026-03-16T05:00:00Z), delete g-b1"
    assert "2 duplicate group(s), 3 event(s) would be deleted" in out[2]


def test_apply_deletes_exactly_the_listed_events(state):
    deleted, delete = _run(state, apply=True)
    assert deleted == 3
    assert sorted(c.args[1] for c in delete.call_args_list) == ["g-a2", "g-a3", "g-b1"]


def test_no_duplicates_changes_nothing(state, capsys):
    deleted, delete = _run(state, apply=True, events=[EVENTS[0], EVENTS[3]])
    assert deleted == 0
    delete.assert_not_called()
