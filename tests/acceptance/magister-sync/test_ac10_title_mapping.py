"""Acceptance tests for criterion AC-10: Title.

Criterion:
- Title is Vakken[0].Naam; fallback to Omschrijving; fallback to 'Lesson'.
- Prefixes in order: 'Cancelled: ' (Status 4 or 5), then 'Homework: '
  (InfoType 1) or 'Test: ' (InfoType 2,3,4,5).
- Cancelled+Homework -> 'Cancelled: Homework: <subject>'
- Cancelled+Test -> 'Cancelled: Test: <subject>'
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource


def _item(
    uid: int = 1,
    start: str = "2026-12-10T07:05:00.0000000Z",
    einde: str = "2026-12-10T07:50:00.0000000Z",
    vakken: list | None = None,
    omschrijving: str = "ne - xyzz",
    status: int = 1,
    info_type: int = 0,
    inhoud: str | None = None,
    docenten: list | None = None,
    lokalen: list | None = None,
) -> dict:
    return {
        "Id": uid,
        "Start": start,
        "Einde": einde,
        "Vakken": vakken if vakken is not None else [{"Id": 1, "Naam": "Nederlandse taal"}],
        "Omschrijving": omschrijving,
        "Status": status,
        "InfoType": info_type,
        "Inhoud": inhoud,
        "Docenten": docenten if docenten is not None else [],
        "Lokalen": lokalen if lokalen is not None else [],
        "DuurtHeleDag": False,
    }


# MagisterBrowserSource needs a timezone; pass it as a constructor argument
# per Luca's design decision (K-14). The stub does not declare __init__ params
# beyond what Playwright needs, but the test seam map_item_to_event is public.
# We instantiate with a minimal fake to avoid Playwright startup.
def _source() -> MagisterBrowserSource:
    src = object.__new__(MagisterBrowserSource)
    # Provide the timezone attribute the mapping method reads
    src.timezone = ZoneInfo("Europe/Amsterdam")  # type: ignore[attr-defined]
    return src


def test_title_uses_vakken_naam() -> None:
    """AC-10: title is Vakken[0].Naam when present."""
    src = _source()
    ev = src.map_item_to_event(_item(vakken=[{"Id": 1, "Naam": "Nederlandse taal"}]))
    assert ev is not None
    assert "Nederlandse taal" in ev.title


def test_title_falls_back_to_omschrijving() -> None:
    """AC-10: title falls back to Omschrijving when Vakken is empty."""
    src = _source()
    ev = src.map_item_to_event(_item(vakken=[], omschrijving="ne - xyzz"))
    assert ev is not None
    assert "ne - xyzz" in ev.title


def test_title_falls_back_to_lesson_when_all_missing() -> None:
    """AC-10: title falls back to 'Lesson' when both Vakken and Omschrijving are absent."""
    src = _source()
    item = _item(vakken=[], omschrijving="")
    ev = src.map_item_to_event(item)
    assert ev is not None
    assert ev.title.endswith("Lesson") or "Lesson" in ev.title


def test_prefix_cancelled_status_4() -> None:
    """AC-10: Status=4 produces 'Cancelled: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=4))
    assert ev is not None
    assert ev.title.startswith("Cancelled: ")


def test_prefix_cancelled_status_5() -> None:
    """AC-10: Status=5 produces 'Cancelled: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=5))
    assert ev is not None
    assert ev.title.startswith("Cancelled: ")


def test_prefix_homework_info_type_1() -> None:
    """AC-10: InfoType=1 produces 'Homework: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=1))
    assert ev is not None
    assert "Homework: " in ev.title
    assert not ev.title.startswith("Cancelled: ")


def test_prefix_test_info_type_2() -> None:
    """AC-10: InfoType=2 produces 'Test: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=2))
    assert ev is not None
    assert "Test: " in ev.title


def test_prefix_test_info_type_3() -> None:
    """AC-10: InfoType=3 produces 'Test: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=3))
    assert ev is not None
    assert "Test: " in ev.title


def test_prefix_test_info_type_4() -> None:
    """AC-10: InfoType=4 produces 'Test: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=4))
    assert ev is not None
    assert "Test: " in ev.title


def test_prefix_test_info_type_5() -> None:
    """AC-10: InfoType=5 produces 'Test: ' prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=5))
    assert ev is not None
    assert "Test: " in ev.title


def test_prefix_cancelled_plus_homework() -> None:
    """AC-10: Cancelled+Homework -> 'Cancelled: Homework: <subject>'."""
    src = _source()
    ev = src.map_item_to_event(_item(status=4, info_type=1))
    assert ev is not None
    assert ev.title.startswith("Cancelled: Homework: ")


def test_prefix_cancelled_plus_test() -> None:
    """AC-10: Cancelled+Test -> 'Cancelled: Test: <subject>'."""
    src = _source()
    ev = src.map_item_to_event(_item(status=5, info_type=2))
    assert ev is not None
    assert ev.title.startswith("Cancelled: Test: ")


def test_no_prefix_for_normal_lesson() -> None:
    """AC-10: Status=1, InfoType=0 -> no prefix."""
    src = _source()
    ev = src.map_item_to_event(_item(status=1, info_type=0))
    assert ev is not None
    assert not ev.title.startswith("Cancelled: ")
    assert not ev.title.startswith("Homework: ")
    assert not ev.title.startswith("Test: ")
