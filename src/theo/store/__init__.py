"""Theo's own databases: three SQLite files in its data folder.

    app.db         accounts, costs, feedback, public pages, the summaries and explanations kept
    usage.db       what each answer was sent and what it used
    llm_cache.db   the API response cache

Their tables are the .sql files here. open_databases(data_dir) gives the three; a function takes
the one it uses (app: AppDb), so its signature says which database it touches, and the type
checker refuses the wrong one. Queries live with the feature that owns the table."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, NewType


class SqliteFile:
    """One SQLite file. connect() opens it; the first time, it makes the tables and any column a
    table has gained since the file was made.

    schema: the .sql file here that defines the tables (each statement safe to repeat).
    added: {table: {column: definition}}, columns added to a table since it was first made.
    seed: (sql, args) statements run once after that. rows: give rows as sqlite3.Row."""

    def __init__(self, path: Path, schema: str, added: dict[str, dict[str, str]] | None = None,
                 seed: tuple[tuple[str, tuple], ...] = (), rows: bool = False):
        self.path, self.schema, self.added, self.seed, self.rows = path, schema, added or {}, seed, rows
        self._ready = False
        self._lock = threading.Lock()

    def connect(self) -> sqlite3.Connection:
        """A new connection (a connection belongs to the thread that opened it, so none is kept)."""
        if not self._ready or not self.path.exists():
            with self._lock:
                self._prepare()
        return self._open()

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        if self.rows:
            db.row_factory = sqlite3.Row
        return db

    def _prepare(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tables = (Path(__file__).parent / f"{self.schema}.sql").read_text(encoding="utf-8")
        with self._open() as db:
            db.executescript(tables)
            for table, columns in self.added.items():
                columns_of = f"PRAGMA table_info({table})"
                have = {r[1] for r in db.execute(columns_of)}
                for column, definition in columns.items():
                    if column not in have:
                        add_column = f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                        db.execute(add_column)
            for sql, args in self.seed:
                db.execute(sql, args)
        db.close()
        self._ready = True


AppDb = NewType("AppDb", SqliteFile)
UsageDb = NewType("UsageDb", SqliteFile)
CacheDb = NewType("CacheDb", SqliteFile)


class Databases(NamedTuple):
    app: AppDb
    usage: UsageDb
    cache: CacheDb


# Columns added to app.db's tables since each was first made.
APP_ADDED = {
    "users": {"last_seen": "TEXT",                                   # 2026-12: Right now in Usage
              "status": "TEXT NOT NULL DEFAULT 'approved'",          # 2026-12: sign-up
              "daily_limit": "INTEGER",
              "approved_at": "TEXT"},                                # 2026-12: approval starts the day afresh
    # how each answer ended (ok, error, stopped, empty), the error, the Claude Code session, and
    # whether the conversation was saved
    "answer_times": {"outcome": "TEXT", "error": "TEXT", "session": "TEXT", "saved": "INTEGER"},
    "feedback": {"done": "INTEGER NOT NULL DEFAULT 0"},              # 2026-12: admin page
    "public_pages": {"turns": "TEXT",                                # before threads
                     "featured": "INTEGER",                          # before the front page's examples
                     "deleted": "TEXT"},                             # before conversations could be deleted
}
USAGE_ADDED = {"answers": {"report_asked": "INTEGER DEFAULT 1"}}     # logs from before the column existed
CACHE_ADDED = {"responses": {"chat": "TEXT", "conversation": "TEXT"}}   # before responses were tagged with their chat


def open_app(data_dir: Path) -> AppDb:
    # when answer settings moved from the browser to the account (2026-12): an older account
    # takes its browser's settings once (adopts_browser_prefs); a newer one starts from the defaults
    prefs_since = ("INSERT OR IGNORE INTO settings VALUES ('prefs_since', ?)", (datetime.now(timezone.utc).isoformat(),))
    return AppDb(SqliteFile(data_dir / "app.db", "app", APP_ADDED, seed=(prefs_since,), rows=True))


def open_usage(data_dir: Path) -> UsageDb:
    return UsageDb(SqliteFile(data_dir / "usage.db", "usage", USAGE_ADDED))


def open_cache(data_dir: Path) -> CacheDb:
    return CacheDb(SqliteFile(data_dir / "llm_cache.db", "llm_cache", CACHE_ADDED))


def open_databases(data_dir: Path) -> Databases:
    """Theo's databases in this data folder (theo.settings: data). Nothing is opened or made
    until one is used."""
    return Databases(open_app(data_dir), open_usage(data_dir), open_cache(data_dir))
