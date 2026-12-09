# WHAT:    SQLite mapping from a Magister uid to its Google event id, content hash and start.
# WHY:     Sync decisions are keyed by uid (DESIGN.md §5). The start is stored so deletion can
#          be limited to the fetch window (brief item 3): without it, every lesson that left
#          the 14-day window was deleted from the calendar. Rejected: asking Google for each
#          stored event's start at sync time (one API call per event, every run).
# ASSUMES: One process at a time uses the database (cron runs once a day).
# BREAKS:  sync/diff.py (window-limited deletion, empty-fetch guard) and the duplicate
#          cleanup (which event the state maps) read this table.

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class MappingRow:
    """One row in the uid->gcal mapping table.

    Args:
        uid: The Magister event id (string).
        gcal_event_id: The Google Calendar event id.
        last_hash: SHA-256 hash of the AgendaEvent fields at last sync.
        event_start: The event's start datetime in TIMEZONE, or None for rows
            written by the old version that lacked this column. None is treated
            as outside any sync window (the event is kept, never deleted).
            Stored as datetime.isoformat() text (with its UTC offset) and read
            back with datetime.fromisoformat().
    """

    uid: str
    gcal_event_id: str
    last_hash: str
    event_start: Optional[datetime] = None


def _to_text(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _from_text(value: Optional[str]) -> Optional[datetime]:
    # FAILS: an unreadable stored start reads as None, which the sync treats as outside the
    # window (kept). Safe by design: a bad value can only stop a deletion, never cause one.
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class StateStore:
    """SQLite-backed mapping from Magister uid to Google Calendar event id.

    The mapping table gains an event_start column via a lazy migration: on
    first connection to a database that lacks the column, ALTER TABLE adds it
    with a NULL default. The migration is idempotent; if the process is killed
    after ALTER TABLE but before any UPDATE, the next run sees NULL starts and
    treats them as outside the window (safe). No separate migration step is
    required before the first sync.
    """

    def __init__(self, db_path: str = "state.db") -> None:
        """Initialise the store and run the lazy migration if needed.

        Args:
            db_path: Filesystem path to the SQLite database file.
                     Created if absent.
        """
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS mapping (
                    uid TEXT PRIMARY KEY,
                    gcal_event_id TEXT NOT NULL,
                    last_hash TEXT NOT NULL
                )
                """
            )
            # DECISION (Luca D-01): lazy, idempotent migration. Rejected: a separate
            # migration step (an ordering constraint with no safety gain, since NULL is safe).
            columns = {row[1] for row in con.execute("PRAGMA table_info(mapping)")}
            if "event_start" not in columns:
                con.execute("ALTER TABLE mapping ADD COLUMN event_start TEXT")

    def get(self, uid: str) -> Optional[MappingRow]:
        """Return the mapping row for a Magister uid, or None if absent.

        Args:
            uid: The Magister event id.

        Returns:
            MappingRow if the uid is in the table, None otherwise.
        """
        with self._connect() as con:
            row = con.execute(
                "SELECT uid, gcal_event_id, last_hash, event_start FROM mapping WHERE uid = ?",
                (uid,),
            ).fetchone()
        if not row:
            return None
        return MappingRow(
            uid=row[0],
            gcal_event_id=row[1],
            last_hash=row[2],
            event_start=_from_text(row[3]),
        )

    def upsert(
        self,
        uid: str,
        gcal_event_id: str,
        last_hash: str,
        event_start: Optional[datetime] = None,
    ) -> None:
        """Insert or update a mapping row.

        Args:
            uid: The Magister event id.
            gcal_event_id: The Google Calendar event id.
            last_hash: Hash of the AgendaEvent at time of upsert.
            event_start: The event's start datetime in TIMEZONE. Pass None
                only when the value is genuinely unknown (should not occur
                for new rows written by the updated sync).
        """
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO mapping (uid, gcal_event_id, last_hash, event_start)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(uid) DO UPDATE SET
                    gcal_event_id=excluded.gcal_event_id,
                    last_hash=excluded.last_hash,
                    event_start=excluded.event_start
                """,
                (uid, gcal_event_id, last_hash, _to_text(event_start)),
            )

    def delete(self, uid: str) -> None:
        """Remove the mapping row for a uid.

        Args:
            uid: The Magister event id to remove.
        """
        with self._connect() as con:
            con.execute("DELETE FROM mapping WHERE uid = ?", (uid,))

    def list_uids(self) -> set[str]:
        """Return the set of all Magister uids currently in the table.

        Returns:
            Set of uid strings.
        """
        with self._connect() as con:
            return {r[0] for r in con.execute("SELECT uid FROM mapping")}

    def list_uids_with_starts(self) -> dict[str, Optional[datetime]]:
        """Return every uid mapped to its stored event_start.

        Used by the sync engine to determine which stored events fall inside
        the fetch window and are therefore eligible for deletion.

        Returns:
            Dict mapping uid -> event_start (datetime in TIMEZONE, or None
            for rows written by the old version). A None start means the
            event is treated as outside any window and will not be deleted.
        """
        with self._connect() as con:
            rows = con.execute("SELECT uid, event_start FROM mapping").fetchall()
        return {uid: _from_text(start) for uid, start in rows}
