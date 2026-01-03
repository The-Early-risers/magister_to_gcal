import pytest
from datetime import datetime
from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource


@pytest.fixture
def source():
    """Provides a MagisterBrowserSource instance with dummy credentials for mapping tests."""
    # Note: We bypass the FileNotFoundError in __init__ by mocking os.path.exists
    # or just ensuring the file exists. Since we only call private mapping methods,
    # we don't need a real session.
    return MagisterBrowserSource("https://dummy.net", 123, storage_state_path="storage_state.json")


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
        "Vakken": [{"Naam": "wi"}]
    }

    ev = source._map_item_to_event(item)

    assert ev.uid == "1001"
    assert ev.title == "Wiskunde"
    assert ev.location == "Kamer 12"

    # Check timezone (UTC 'Z' to Europe/Amsterdam '+01:00')
    assert ev.start.hour == 9
    assert ev.start.tzinfo == tz

    # Description should contain header and JSON
    assert "wi | Bakker, J. | pc1a | Kamer 12" in ev.description
    assert "Full Data:" in ev.description


def test_map_edge_case_minimal(source, tz):
    """Verify mapping when optional fields like location or description are missing."""
    item = {
        "AfspraakId": "AF-999",
        "Begin": "2026-01-06T10:00:00",  # Naive
        "Eind": "2026-01-06T11:00:00",
        "Titel": "Special Meeting"
    }

    ev = source._map_item_to_event(item)

    assert ev.uid == "AF-999"
    assert ev.title == "Special Meeting"
    assert ev.location is None

    # Naive should be tagged with local timezone
    assert ev.start.tzinfo == tz
    import pytest
    from datetime import datetime
    from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource

    @pytest.fixture
    def source():
        """Provides a MagisterBrowserSource instance with dummy credentials for mapping tests."""
        # Note: We bypass the FileNotFoundError in __init__ by mocking os.path.exists
        # or just ensuring the file exists. Since we only call private mapping methods,
        # we don't need a real session.
        return MagisterBrowserSource("https://dummy.net", 123, storage_state_path="storage_state.json")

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
            "Vakken": [{"Naam": "wi"}]
        }

        ev = source._map_item_to_event(item)

        assert ev.uid == "1001"
        assert ev.title == "Wiskunde"
        assert ev.location == "Kamer 12"

        # Check timezone (UTC 'Z' to Europe/Amsterdam '+01:00')
        assert ev.start.hour == 9
        assert ev.start.utcoffset().total_seconds() == 3600

        # Description should contain header and JSON
        assert "wi | Bakker, J. | pc1a | Kamer 12" in ev.description
        assert "Full Data:" in ev.description

    def test_map_edge_case_minimal(source, tz):
        """Verify mapping when optional fields like location or description are missing."""
        item = {
            "AfspraakId": "AF-999",
            "Begin": "2026-01-06T10:00:00",  # Naive
            "Eind": "2026-01-06T11:00:00",
            "Titel": "Special Meeting"
        }

        ev = source._map_item_to_event(item)

        assert ev.uid == "AF-999"
        assert ev.title == "Special Meeting"
        assert ev.location is None

        # Naive should be tagged with local timezone
        assert ev.start.utcoffset().total_seconds() == 3600
        assert ev.start.hour == 10

        # Description should still have a header line
        assert ev.start.hour == 10

        # Description should still have a header line
        assert "Les | ?" in ev.description

    def test_map_hash_fallback(source):
        """Verify that a UID is generated even if 'Id' keys are missing."""
        item = {
            "Start": "2026-01-01T10:00:00Z",
            "Einde": "2026-01-01T11:00:00Z",
            "Omschrijving": "No ID Event"
        }

        ev = source._map_item_to_event(item)
        assert ev.uid is not None
        assert len(ev.uid) > 5  # Should be a hash string