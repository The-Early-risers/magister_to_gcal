import pytest
from magister_to_gcal.sync.state import StateStore, MappingRow


def test_upsert_and_get_roundtrip(tmp_db_path):
    """Verify that we can insert a row and retrieve it accurately."""
    store = StateStore(str(tmp_db_path))
    uid = "magister-event-123"
    gcal_id = "gcal-abc-789"
    content_hash = "hash-v1"

    store.upsert(uid, gcal_id, content_hash)
    row = store.get(uid)

    assert row is not None
    assert row.uid == uid
    assert row.gcal_event_id == gcal_id
    assert row.last_hash == content_hash


def test_upsert_updates_existing(tmp_db_path):
    """Verify that upserting an existing UID updates the fields (idempotency)."""
    store = StateStore(str(tmp_db_path))
    uid = "magister-event-123"

    # First version
    store.upsert(uid, "id-1", "hash-1")

    # Update version
    store.upsert(uid, "id-2", "hash-2")

    row = store.get(uid)
    assert row.gcal_event_id == "id-2"
    assert row.last_hash == "hash-2"


def test_delete_removes_row(tmp_db_path):
    """Verify that delete actually removes the record."""
    store = StateStore(str(tmp_db_path))
    uid = "magister-event-123"

    store.upsert(uid, "gcal-id", "hash")
    assert store.get(uid) is not None

    store.delete(uid)
    assert store.get(uid) is None


def test_list_uids_returns_set(tmp_db_path):
    """Verify that list_uids returns the correct set of UIDs."""
    store = StateStore(str(tmp_db_path))
    uids = {"uid-1", "uid-2", "uid-3"}

    for uid in uids:
        store.upsert(uid, f"gcal-{uid}", "hash")

    captured_uids = store.list_uids()
    assert captured_uids == uids
    assert isinstance(captured_uids, set)