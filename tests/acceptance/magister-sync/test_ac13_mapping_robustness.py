"""Acceptance tests for criterion AC-13: Mapping robustness.

Criterion:
- An item without a parsable start or end is skipped (returns None) and
  counted as skipped. The rest of the fetch still syncs.
- A UTC Start (ending in Z) is converted to TIMEZONE.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource

TZ = ZoneInfo("Europe/Amsterdam")


def _source() -> MagisterBrowserSource:
    src = object.__new__(MagisterBrowserSource)
    src.timezone = TZ  # type: ignore[attr-defined]
    return src


def _good_item(uid: int = 1) -> dict:
    return {
        "Id": uid,
        "Start": "2026-12-10T07:05:00.0000000Z",
        "Einde": "2026-12-10T07:50:00.0000000Z",
        "Status": 1,
        "InfoType": 0,
        "Vakken": [{"Id": 1, "Naam": "Wiskunde"}],
        "Omschrijving": "wi",
        "Inhoud": None,
        "Docenten": [],
        "Lokalen": [],
        "DuurtHeleDag": False,
    }


def test_bad_start_returns_none() -> None:
    """AC-13: item with unparsable Start returns None."""
    src = _source()
    item = _good_item()
    item["Start"] = "not-a-date"
    result = src.map_item_to_event(item)
    assert result is None


def test_bad_end_returns_none() -> None:
    """AC-13: item with unparsable Einde returns None."""
    src = _source()
    item = _good_item()
    item["Einde"] = "not-a-date"
    result = src.map_item_to_event(item)
    assert result is None


def test_missing_start_returns_none() -> None:
    """AC-13: item with missing Start key returns None."""
    src = _source()
    item = _good_item()
    del item["Start"]
    result = src.map_item_to_event(item)
    assert result is None


def test_good_item_is_not_none() -> None:
    """AC-13: a valid item is mapped without returning None."""
    src = _source()
    result = src.map_item_to_event(_good_item())
    assert result is not None


def test_utc_start_converted_to_timezone() -> None:
    """AC-13: UTC Start (Z) is converted to TIMEZONE (not stored as UTC)."""
    src = _source()
    # 2026-12-10T07:05:00Z is 08:05 in Europe/Amsterdam (UTC+1 in December)
    result = src.map_item_to_event(_good_item())
    assert result is not None
    assert result.start.tzinfo is not None
    # The start must not be in UTC (tzinfo must be local zone, not UTC)
    # In December, Europe/Amsterdam is UTC+1, so hour should be 8
    assert result.start.hour == 8
    assert str(result.start.tzinfo) != "UTC"
