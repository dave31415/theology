"""Readers' journals: the notes they write on passages of the Bible (data/journal.db).

Every query takes the reader's user_id, so nobody's entries can reach anyone else, the owner
included. Entries are never logged or put in a prompt, and no `st` command reads them. The browser
fetches all of a reader's entries and does the searching and the marks beside the verses itself
(web/src/journal.ts); the routes are in theo.routes.journal."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from theo.store import JournalDb

MAX_ENTRIES = 5000          # a reader, so that the disk can't be filled
COLUMNS = "id, passages, text, created, updated, revision"


class Conflict(Exception):
    """The entry was changed (or deleted: current is None) since the copy being saved was read."""

    def __init__(self, current: dict | None):
        super().__init__("This entry was changed somewhere else.")
        self.current = current


class Full(Exception):
    """The reader has MAX_ENTRIES already."""


def _entry(row: sqlite3.Row) -> dict:
    return dict(row) | {"passages": json.loads(row["passages"])}


def _get(db: sqlite3.Connection, user_id: int, entry_id: str) -> dict | None:
    sql = f"SELECT {COLUMNS} FROM entries WHERE user_id=? AND id=?"
    row = db.execute(sql, (user_id, entry_id)).fetchone()
    return _entry(row) if row else None


def entries(journal: JournalDb, user_id: int) -> list[dict]:
    """All of a reader's entries, newest first."""
    sql = f"SELECT {COLUMNS} FROM entries WHERE user_id=? ORDER BY created DESC, id"
    with journal.connect() as db:
        return [_entry(r) for r in db.execute(sql, (user_id,))]


def save(journal: JournalDb, user_id: int, entry_id: str, passages: list[dict], text: str, revision: int) -> dict:
    """Keep an entry: a new one (revision 0), or a change to the one read at `revision`. Conflict if
    the stored entry isn't at that revision, unless it already holds just this (a save sent twice)."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    begin = "BEGIN IMMEDIATE"            # no other save between reading the revision and writing
    with journal.connect() as db:
        db.execute(begin)
        current = _get(db, user_id, entry_id)
        if current and current["text"] == text and current["passages"] == passages:
            return current
        if (current["revision"] if current else 0) != revision:
            raise Conflict(current)
        if current:
            sql = "UPDATE entries SET passages=?, text=?, updated=?, revision=revision+1 WHERE user_id=? AND id=?"
            db.execute(sql, (json.dumps(passages), text, now, user_id, entry_id))
        else:
            count = "SELECT COUNT(*) FROM entries WHERE user_id=?"
            if db.execute(count, (user_id,)).fetchone()[0] >= MAX_ENTRIES:
                raise Full(f"Your journal is full ({MAX_ENTRIES:,} entries).")
            sql = ("INSERT INTO entries (user_id, id, passages, text, created, updated, revision) "
                   "VALUES (?,?,?,?,?,?,1)")
            db.execute(sql, (user_id, entry_id, json.dumps(passages), text, now, now))
        saved = _get(db, user_id, entry_id)
    assert saved
    return saved


def delete(journal: JournalDb, user_id: int, entry_id: str) -> bool:
    """Delete one entry. False if the reader has no such entry."""
    sql = "DELETE FROM entries WHERE user_id=? AND id=?"
    with journal.connect() as db:
        return bool(db.execute(sql, (user_id, entry_id)).rowcount)


def delete_all(journal: JournalDb, user_id: int) -> int:
    """Delete a reader's whole journal; how many entries it held."""
    sql = "DELETE FROM entries WHERE user_id=?"
    with journal.connect() as db:
        return db.execute(sql, (user_id,)).rowcount


def template(journal: JournalDb, user_id: int) -> str | None:
    """The reader's own template for entries, or None: the standard one."""
    sql = "SELECT text FROM templates WHERE user_id=?"
    with journal.connect() as db:
        row = db.execute(sql, (user_id,)).fetchone()
    return row["text"] if row else None


def set_template(journal: JournalDb, user_id: int, text: str | None) -> None:
    """Keep the reader's own template; None goes back to the standard one."""
    with journal.connect() as db:
        if text is None:
            sql = "DELETE FROM templates WHERE user_id=?"
            db.execute(sql, (user_id,))
        else:
            sql = "INSERT OR REPLACE INTO templates (user_id, text) VALUES (?,?)"
            db.execute(sql, (user_id, text))
