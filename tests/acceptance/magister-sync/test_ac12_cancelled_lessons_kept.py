"""Acceptance tests for criterion AC-12: Cancelled lessons kept.

Criterion: A cancelled lesson in the fetch is created or updated like any
other (with its prefix), not skipped or deleted.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource
from magister_to_gcal.sync.diff import sync_events
from magister_to_gcal.sync.state import StateStore

TZ = ZoneInfo("Europe/Amsterdam")


def _source() -> MagisterBrowserSource:
    src = object.__new__(MagisterBrowserSource)
    src.timezone = TZ  # type: ignore[attr-defined]
    return src


def test_cancelled_lesson_is_mapped_not_none() -> None:
    """AC-12: map_item_to_event does not return None for a cancelled item."""
    src = _source()
    item = {
        "Id": 999,
        "Start": "2026-12-10T07:05:00.0000000Z",
        "Einde": "2026-12-10T07:50:00.0000000Z",
        "Status": 4,
        "InfoType": 0,
        "Vakken": [{"Id": 1, "Naam": "Wiskunde"}],
        "Omschrijving": "wi - abc",
        "Inhoud": None,
        "Docenten": [],
        "Lokalen": [],
        "DuurtHeleDag": False,
    }
    ev = src.map_item_to_event(item)
    assert ev is not None
    assert ev.title.startswith("Cancelled: ")


def test_cancelled_lesson_synced_as_create(tmp_path: Path) -> None:
    """AC-12: a cancelled lesson absent from state is created in the calendar."""
    db = str(tmp_path / "state.db")
    state = StateStore(db)
    window_start = datetime(2026, 12, 10, 0, 0, 0, tzinfo=TZ)
    window_end = window_start + timedelta(days=14)
    start = window_start + timedelta(hours=7)

    cancelled_ev = AgendaEvent(
        uid="uid-cancelled",
        title="Cancelled: Wiskunde",
        start=start,
        end=start + timedelta(hours=1),
    )

    upserted = []

    def fake_upsert(cal_id: str, ev: AgendaEvent, existing_id) -> str:
        upserted.append(ev.uid)
        return "gcal-new"

    with (
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            side_effect=fake_upsert,
        ),
        patch("magister_to_gcal.calendar_targets.google_calendar.delete_event"),
    ):
        result = sync_events("cal-id", [cancelled_ev], state, window_start, window_end)

    assert "uid-cancelled" in upserted
    assert result.created == 1
