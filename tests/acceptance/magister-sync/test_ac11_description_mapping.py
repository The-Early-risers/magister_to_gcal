"""Acceptance tests for criterion AC-11: Description.

Criterion:
- Line 1: subject (no prefix).
- Line 2: teachers joined with ', '. Omitted if none.
- Line 3: room. Omitted if none.
- Then, when Inhoud non-empty: blank line + Inhoud as plain text
  (tags removed, <br>/paragraph ends -> newlines, entities decoded,
  no run of more than one blank line, stripped).
- Description contains no '{', no 'Full Data' and no HTML tag.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource


def _source() -> MagisterBrowserSource:
    src = object.__new__(MagisterBrowserSource)
    src.timezone = ZoneInfo("Europe/Amsterdam")  # type: ignore[attr-defined]
    return src


def _item(
    vakken=None,
    docenten=None,
    lokalen=None,
    inhoud=None,
    omschrijving="ne - xyzz",
    status=1,
    info_type=0,
) -> dict:
    return {
        "Id": 42,
        "Start": "2026-12-10T07:05:00.0000000Z",
        "Einde": "2026-12-10T07:50:00.0000000Z",
        "Vakken": vakken if vakken is not None else [{"Id": 1, "Naam": "Nederlandse taal"}],
        "Omschrijving": omschrijving,
        "Status": status,
        "InfoType": info_type,
        "Inhoud": inhoud,
        "Docenten": (
            docenten
            if docenten is not None
            else [{"Id": 1, "Naam": "A. Example", "Docentcode": "XYZZ"}]
        ),
        "Lokalen": lokalen if lokalen is not None else [{"Naam": "R101"}],
        "DuurtHeleDag": False,
    }


def test_description_line1_is_subject_without_prefix() -> None:
    """AC-11: first line of description is the subject name (no prefix)."""
    src = _source()
    ev = src.map_item_to_event(_item(status=4, info_type=1))  # cancelled + homework
    assert ev is not None
    assert ev.description is not None
    first_line = ev.description.splitlines()[0]
    assert first_line == "Nederlandse taal"


def test_description_line2_is_teachers_joined() -> None:
    """AC-11: second line is teachers joined with ', '."""
    src = _source()
    ev = src.map_item_to_event(
        _item(docenten=[{"Id": 1, "Naam": "A. Example"}, {"Id": 2, "Naam": "B. Other"}])
    )
    assert ev is not None
    assert ev.description is not None
    lines = ev.description.splitlines()
    assert len(lines) >= 2
    assert lines[1] == "A. Example, B. Other"


def test_description_teachers_line_omitted_when_none() -> None:
    """AC-11: teacher line is omitted when Docenten is empty."""
    src = _source()
    ev = src.map_item_to_event(_item(docenten=[], lokalen=[{"Naam": "R101"}], inhoud=None))
    assert ev is not None
    assert ev.description is not None
    lines = ev.description.splitlines()
    # Line 1: subject; next non-blank: room (not a teachers line)
    assert lines[0] == "Nederlandse taal"
    # Second line should be room, not a teacher name
    assert lines[1] == "R101"


def test_description_room_line_omitted_when_none() -> None:
    """AC-11: room line is omitted when Lokalen is empty."""
    src = _source()
    ev = src.map_item_to_event(
        _item(docenten=[{"Id": 1, "Naam": "A. Example"}], lokalen=[], inhoud=None)
    )
    assert ev is not None
    assert ev.description is not None
    non_blank = [line for line in ev.description.splitlines() if line.strip()]
    # Only 2 non-blank lines: subject and teacher
    assert len(non_blank) == 2
    assert non_blank[0] == "Nederlandse taal"
    assert non_blank[1] == "A. Example"


def test_description_inhoud_html_stripped() -> None:
    """AC-11: Inhoud HTML tags are removed; entities decoded."""
    src = _source()
    inhoud = "<p><b>Huiswerk:&nbsp;</b></p><p>Read chapter 2.</p>"
    ev = src.map_item_to_event(_item(inhoud=inhoud))
    assert ev is not None
    assert ev.description is not None
    assert "<" not in ev.description
    assert ">" not in ev.description
    assert "Read chapter 2." in ev.description
    assert "&nbsp;" not in ev.description


def test_description_no_full_data_json() -> None:
    """AC-11: description contains no 'Full Data' or '{' (no JSON dump)."""
    src = _source()
    ev = src.map_item_to_event(_item())
    assert ev is not None
    assert ev.description is not None
    assert "Full Data" not in ev.description
    assert "{" not in ev.description


def test_description_no_consecutive_blank_lines() -> None:
    """AC-11: no run of more than one blank line in description."""
    src = _source()
    inhoud = "<p>Para 1</p><p></p><p></p><p>Para 2</p>"
    ev = src.map_item_to_event(_item(inhoud=inhoud))
    assert ev is not None
    assert ev.description is not None
    assert "\n\n\n" not in ev.description


def test_description_inhoud_omitted_when_empty() -> None:
    """AC-11: when Inhoud is None or empty, no blank line + content is appended."""
    src = _source()
    ev = src.map_item_to_event(_item(inhoud=None))
    assert ev is not None
    # description should not end with a blank line
    if ev.description:
        assert not ev.description.endswith("\n\n")
