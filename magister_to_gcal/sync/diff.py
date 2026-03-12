from __future__ import annotations

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.calendar_targets.google_calendar import (
    upsert_event,
    delete_event,
    _event_hash,
)
from magister_to_gcal.sync.state import StateStore


def sync_events(calendar_id: str, events: list[AgendaEvent], state: StateStore) -> None:
    """
    Idempotent sync:
    - create/update events in the incoming list
    - delete events previously created that are no longer present
    """
    incoming_by_uid = {e.uid: e for e in events}

    # Upserts
    for uid, ev in incoming_by_uid.items():
        h = _event_hash(ev)
        row = state.get(uid)

        if row and row.last_hash == h:
            continue  # no changes

        existing_event_id = row.gcal_event_id if row else None
        new_event_id = upsert_event(calendar_id, ev, existing_event_id)
        state.upsert(uid, new_event_id, h)

    # Deletions
    previous_uids = state.list_uids()
    missing = previous_uids - set(incoming_by_uid.keys())
    for uid in missing:
        row = state.get(uid)
        if row:
            delete_event(calendar_id, row.gcal_event_id)
        state.delete(uid)
