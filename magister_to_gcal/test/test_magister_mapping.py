# WHAT:    Unit tests for MagisterBrowserSource.map_item_to_event (the public mapping seam).
# WHY:     The mapping decides what Ella's calendar says: titles, prefixes, the plain-text
#          description, and which items are skipped rather than failing the run.
# ASSUMES: Synthetic items only (no real names, rooms or lesson content).
# BREAKS:  Nothing; tests only.

import pytest

from magister_to_gcal.agenda_sources.magister_browser import (
    MagisterBrowserSource,
    html_to_text,
)


@pytest.fixture
def source():
    return MagisterBrowserSource(
        base_url="https://dummy.net",
        person_id=123,
        school="Test School",
        username="testuser",
        password="testpass",
        storage_state_path="storage_state.json",
    )


def _item(**overrides):
    item = {
        "Id": 1001,
        "Start": "2026-01-05T08:30:00.0000000Z",
        "Einde": "2026-01-05T09:15:00.0000000Z",
        "Omschrijving": "wi - xyzz - pc1a",
        "Lokatie": "R12",
        "Status": 1,
        "InfoType": 0,
        "Inhoud": None,
        "Vakken": [{"Id": 1, "Naam": "Wiskunde"}],
        "Docenten": [{"Id": 1, "Naam": "A. Example", "Docentcode": "XYZZ"}],
        "Lokalen": [{"Naam": "R12"}],
    }
    item.update(overrides)
    return item


def test_normal_lesson(source, tz):
    ev = source.map_item_to_event(_item())
    assert ev.uid == "1001"
    assert ev.title == "Wiskunde"
    assert ev.location == "R12"
    assert ev.start.tzinfo == tz
    assert ev.start.hour == 9  # 08:30Z is 09:30 in January
    assert ev.description == "Wiskunde\nA. Example\nR12"


def test_room_falls_back_to_lokatie(source):
    ev = source.map_item_to_event(_item(Lokalen=[], Lokatie="Gym"))
    assert ev.location == "Gym"
    assert ev.description.splitlines()[-1] == "Gym"


def test_cancelled_homework_title_and_content(source):
    ev = source.map_item_to_event(
        _item(
            Status=5,
            InfoType=1,
            Inhoud="<p><b>Huiswerk:&nbsp;</b></p><p>Page 4<br>Page 5</p>",
        )
    )
    assert ev.title == "Cancelled: Homework: Wiskunde"
    assert ev.description == "Wiskunde\nA. Example\nR12\n\nHuiswerk:\nPage 4\nPage 5"


def test_unknown_info_type_has_no_prefix(source):
    assert source.map_item_to_event(_item(InfoType=6)).title == "Wiskunde"


def test_naive_datetime_is_local(source, tz):
    ev = source.map_item_to_event(
        _item(Start="2026-01-06T10:00:00", Einde="2026-01-06T11:00:00")
    )
    assert ev.start.tzinfo == tz
    assert ev.start.hour == 10


def test_missing_id_uses_hash(source):
    ev = source.map_item_to_event(_item(Id=None))
    assert len(ev.uid) == 32


def test_unparsable_end_is_skipped_not_raised(source):
    assert source.map_item_to_event(_item(Einde=None)) is None


def test_constructor_timezone(tz):
    src = MagisterBrowserSource("https://d", 1, "s", "u", "p", timezone="Europe/London")
    assert src.map_item_to_event(_item()).start.hour == 8


def test_html_to_text_canonical_form():
    assert html_to_text("<p>a</p><p></p><p></p><p>b &amp; c</p>") == "a\n\nb & c"
    assert html_to_text("x < y") == "x  y"


class _Resp:
    def __init__(self, ok, payload, status=200):
        self.ok, self._payload, self.status = ok, payload, status

    def json(self):
        return self._payload


class _Ctx:
    def __init__(self, resp):
        self.resp = resp

    def get(self, url, headers):
        return self.resp


def test_api_call_counts_skipped_items(source):
    good = _item()
    bad = _item(Id=2, Start="not-a-date")
    events, skipped = source._try_api_call(
        "u", "tok", _Ctx(_Resp(True, {"Items": [good, bad]}))
    )
    assert [e.uid for e in events] == ["1001"]
    assert skipped == 1


def test_api_error_raises(source):
    with pytest.raises(RuntimeError, match="503"):
        source._try_api_call("u", "tok", _Ctx(_Resp(False, None, status=503)))
