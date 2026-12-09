# WHAT:    The sync engine: creates, updates and deletes calendar events so the calendar matches
#          one fetch, and counts what it did.
# WHY:     Idempotent sync keyed by uid (DESIGN.md §5), with two safety rules from the
#          2026-12-09 review (brief item 3): deletion only inside the fetched window (before,
#          every lesson that left the 14-day window was deleted, so the calendar kept no
#          history), and an empty fetch that would empty the window fails instead of deleting.
# ASSUMES: events were fetched for [window_start, window_end). Aware datetimes throughout.
# BREAKS:  main.py turns SyncResult into the run report and EmptyFetchError into a failed run.

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from magister_to_gcal.agenda_sources.base import AgendaEvent

# DECISION: the target is called through its module (google_calendar.upsert_event), never
# through names bound at import, so the calendar functions are looked up at call time and a
# test or another target can stand in for them. Rejected: `from ... import upsert_event`.
from magister_to_gcal.calendar_targets import google_calendar
from magister_to_gcal.sync.state import StateStore


@dataclass
class SyncResult:
    """Counts from one sync run, used to build the run report.

    Args:
        fetched: Number of items returned by the Magister source before
            mapping (raw API item count).
        created: Number of new Google Calendar events created.
        updated: Number of existing Google Calendar events updated.
        deleted: Number of Google Calendar events deleted.
        skipped: Number of Magister items that could not be mapped due to
            unparsable start or end datetimes.
    """

    fetched: int = 0
    created: int = 0
    updated: int = 0
    deleted: int = 0
    skipped: int = 0


def _inside(
    start: Optional[datetime], window_start: datetime, window_end: datetime
) -> bool:
    """True when a stored start lies in [window_start, window_end); None is never inside."""
    return start is not None and window_start <= start < window_end


def sync_events(
    calendar_id: str,
    events: list[AgendaEvent],
    state: StateStore,
    window_start: datetime,
    window_end: datetime,
    skipped: int = 0,
) -> SyncResult:
    """Idempotent sync of AgendaEvent objects into a Google Calendar.

    This is a public test seam (ADR-001).

    Deletion is window-limited: a stored event is eligible for deletion only
    when its event_start falls in [window_start, window_end). Events whose
    stored start is None (old-version rows) are treated as outside the window
    and are never deleted by this logic.

    Empty-fetch guard: when events is empty and at least one stored event has
    a start inside [window_start, window_end), the sync raises EmptyFetchError
    instead of deleting anything.

    Args:
        calendar_id: The Google Calendar id to sync into.
        events: Mapped AgendaEvent objects from the source. Cancelled lessons
            are present in this list (not filtered out before calling).
        state: The StateStore instance for this run.
        window_start: Start of the fetch window (inclusive). Events outside
            this window are never deleted even if absent from the fetch.
        window_end: End of the fetch window (exclusive). An event whose start
            equals window_end is treated as outside the window (kept).
        skipped: Number of items skipped by the mapper before this call;
            passed through into the returned SyncResult unchanged.

    Returns:
        SyncResult with counts for this run.

    Raises:
        EmptyFetchError: When events is empty and at least one stored event
            has a start inside [window_start, window_end). No calendar
            mutations are made before raising.
    """
    # FAILS: a calendar call that raises stops the sync there and propagates; what was done
    # before it is already in the state, so the next run carries on from there.
    stored_starts = state.list_uids_with_starts()
    expected = [
        uid
        for uid, start in stored_starts.items()
        if _inside(start, window_start, window_end)
    ]
    if not events and expected:
        raise EmptyFetchError(
            f"The fetch was empty, but {len(expected)} stored event(s) start inside the window "
            f"{window_start.isoformat()} to {window_end.isoformat()}. Nothing was deleted: "
            "an empty answer is more likely a Magister problem than an empty timetable."
        )

    result = SyncResult(fetched=len(events) + skipped, skipped=skipped)
    incoming = {e.uid: e for e in events}

    for uid, ev in incoming.items():
        h = google_calendar._event_hash(ev)
        row = state.get(uid)
        if row and row.last_hash == h:
            if row.event_start != ev.start:
                # An old row without its start: record it, no calendar call needed.
                state.upsert(uid, row.gcal_event_id, h, event_start=ev.start)
            continue
        new_id = google_calendar.upsert_event(
            calendar_id, ev, row.gcal_event_id if row else None
        )
        state.upsert(uid, new_id, h, event_start=ev.start)
        if row:
            result.updated += 1
        else:
            result.created += 1

    for uid, start in stored_starts.items():
        if uid in incoming or not _inside(start, window_start, window_end):
            continue
        row = state.get(uid)
        if row:
            google_calendar.delete_event(calendar_id, row.gcal_event_id)
            result.deleted += 1
        state.delete(uid)

    return result


class EmptyFetchError(Exception):
    """Raised when the fetch returned zero events but stored events were expected.

    The message names the window and the number of stored events that were
    inside it, so the run report contains a human-readable explanation.
    """
