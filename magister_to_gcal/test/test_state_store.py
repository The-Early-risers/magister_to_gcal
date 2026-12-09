from magister_to_gcal.sync.state import StateStore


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


def test_old_database_gains_event_start_column(tmp_db_path):
    """A database written by the old version (no event_start) is migrated and still works."""
    import sqlite3

    with sqlite3.connect(tmp_db_path) as con:
        con.execute(
            "CREATE TABLE mapping (uid TEXT PRIMARY KEY, gcal_event_id TEXT NOT NULL,"
            " last_hash TEXT NOT NULL)"
        )
        con.execute("INSERT INTO mapping VALUES ('old-uid', 'gcal-old', 'h')")

    store = StateStore(str(tmp_db_path))
    StateStore(str(tmp_db_path))  # second open: the migration is idempotent

    assert store.get("old-uid").event_start is None
    assert store.list_uids_with_starts() == {"old-uid": None}


def test_event_start_roundtrip(tmp_db_path, tz):
    """event_start is stored and read back as the same aware datetime."""
    from datetime import datetime

    store = StateStore(str(tmp_db_path))
    start = datetime(2026, 12, 10, 8, 5, tzinfo=tz)
    store.upsert("uid-1", "gcal-1", "h", event_start=start)

    assert store.get("uid-1").event_start == start
    assert store.list_uids_with_starts() == {"uid-1": start}
