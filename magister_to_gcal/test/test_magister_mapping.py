import pytest

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource


@pytest.fixture
def source():
    """Provides a MagisterBrowserSource instance with dummy credentials for mapping tests."""
    return MagisterBrowserSource(
        base_url="https://dummy.net",
        person_id=123,
        school="Test School",
        username="testuser",
        password="testpass",
        storage_state_path="storage_state.json",
    )


def test_map_normal_lesson(source, tz):
    """Verify mapping of a standard lesson with subjects, teachers, and location."""
    item = {
        "Id": 1001,
        "Start": "2026-01-05T08:30:00Z",
        "Einde": "2026-01-05T09:15:00Z",
        "Omschrijving": "Wiskunde",
        "Lokatie": "Kamer 12",
        "Docenten": [{"Naam": "Bakker, J."}],
        "Groepen": [{"Naam": "pc1a"}],
        "Vakken": [{"Naam": "wi"}],
    }

    ev = source._map_item_to_event(item)

    assert ev.uid == "1001"
    assert ev.title == "Wiskunde"
    assert ev.location == "Kamer 12"

    # UTC 'Z' converted to Europe/Amsterdam (+01:00 in January)
    assert ev.start.hour == 9
    assert ev.start.tzinfo == tz

    assert "wi | Bakker, J. | pc1a | Kamer 12" in ev.description
    assert "Full Data:" in ev.description


def test_map_edge_case_minimal(source, tz):
    """Verify mapping when optional fields like location or description are missing."""
    item = {
        "AfspraakId": "AF-999",
        "Begin": "2026-01-06T10:00:00",  # Naive datetime
        "Eind": "2026-01-06T11:00:00",
        "Titel": "Special Meeting",
    }

    ev = source._map_item_to_event(item)

    assert ev.uid == "AF-999"
    assert ev.title == "Special Meeting"
    assert ev.location is None

    # Naive datetime should be tagged with the local timezone
    assert ev.start.tzinfo == tz
    assert ev.start.hour == 10

    assert "Les | ?" in ev.description


def test_map_hash_fallback(source):
    """Verify that a UID is generated via hash when 'Id' keys are missing."""
    item = {
        "Start": "2026-01-01T10:00:00Z",
        "Einde": "2026-01-01T11:00:00Z",
        "Omschrijving": "No ID Event",
    }

    ev = source._map_item_to_event(item)
    assert ev.uid is not None
    assert len(ev.uid) > 5  # should be an MD5 hex string
