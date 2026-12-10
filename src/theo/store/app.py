"""data/app.db: accounts, costs, feedback, public pages, and the summaries and explanations kept.
Its tables are in app.sql; connect() is the one way to open it."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from theo.store import schema

# Columns added to a table since it was first made: {table: {column: definition}}. A database
# made before one existed gets it the next time it is opened.
ADDED = {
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


def _migrate(db: sqlite3.Connection) -> None:
    for table, columns in ADDED.items():
        sql = f"PRAGMA table_info({table})"
        have = {r[1] for r in db.execute(sql)}
        for column, definition in columns.items():
            if column not in have:
                sql = f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                db.execute(sql)
    # when answer settings moved from the browser to the account (2026-12): an older account
    # takes its browser's settings once (adopts_browser_prefs); a newer one starts from the defaults
    sql = "INSERT OR IGNORE INTO settings VALUES ('prefs_since', ?)"
    db.execute(sql, (datetime.now(timezone.utc).isoformat(),))


def connect(data_dir: Path) -> sqlite3.Connection:
    """Open app.db (making it, and any table or column it lacks). Rows are sqlite3.Row."""
    db_path = data_dir / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.executescript(schema("app"))
    _migrate(db)
    return db
