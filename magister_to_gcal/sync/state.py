from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class MappingRow:
    uid: str
    gcal_event_id: str
    last_hash: str


class StateStore:
    def __init__(self, db_path: str = "state.db") -> None:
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

    def get(self, uid: str) -> Optional[MappingRow]:
        with self._connect() as con:
            cur = con.execute(
                "SELECT uid, gcal_event_id, last_hash FROM mapping WHERE uid = ?",
                (uid,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return MappingRow(uid=row[0], gcal_event_id=row[1], last_hash=row[2])

    def upsert(self, uid: str, gcal_event_id: str, last_hash: str) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO mapping (uid, gcal_event_id, last_hash)
                VALUES (?, ?, ?)
                ON CONFLICT(uid) DO UPDATE SET
                    gcal_event_id=excluded.gcal_event_id,
                    last_hash=excluded.last_hash
                """,
                (uid, gcal_event_id, last_hash),
            )

    def delete(self, uid: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM mapping WHERE uid = ?", (uid,))

    def list_uids(self) -> set[str]:
        with self._connect() as con:
            cur = con.execute("SELECT uid FROM mapping")
            return {r[0] for r in cur.fetchall()}
