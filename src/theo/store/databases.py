"""Theo's three databases, each a Database with its own type name, and how they are opened.

    app.db         accounts, costs, feedback, public pages, the summaries and explanations kept
    usage.db       what each answer was sent and what it used
    llm_cache.db   the API response cache

A function takes the one it uses (app: AppDb): its signature says which database it touches, and
the type checker refuses the wrong one. At run time all three are plain Database objects."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, NewType

from theo.store.database import Database

AppDb = NewType("AppDb", Database)
UsageDb = NewType("UsageDb", Database)
CacheDb = NewType("CacheDb", Database)


class Databases(NamedTuple):
    app: AppDb
    usage: UsageDb
    cache: CacheDb


def _app(data_dir: Path) -> AppDb:
    full_path = data_dir / "app.db"
    schema = "app.sql"
    # columns added to its tables since each was first made
    columns_added = {
        "users": {"last_seen": "TEXT",                               # 2026-12: Right now in Usage
                  "status": "TEXT NOT NULL DEFAULT 'approved'",      # 2026-12: sign-up
                  "daily_limit": "INTEGER",
                  "approved_at": "TEXT"},                            # 2026-12: approval starts the day afresh
        # how each answer ended (ok, error, stopped, empty), the error, the Claude Code session,
        # and whether the conversation was saved
        "answer_times": {"outcome": "TEXT", "error": "TEXT", "session": "TEXT", "saved": "INTEGER"},
        "feedback": {"done": "INTEGER NOT NULL DEFAULT 0"},          # 2026-12: admin page
        "public_pages": {"turns": "TEXT",                            # before threads
                         "featured": "INTEGER",                      # before the front page's examples
                         "deleted": "TEXT"},                         # before conversations could be deleted
    }
    # when answer settings moved from the browser to the account (2026-12): an older account
    # takes its browser's settings once (adopts_browser_prefs); a newer one starts from the defaults
    prefs_since = ("INSERT OR IGNORE INTO settings VALUES ('prefs_since', ?)",
                   (datetime.now(timezone.utc).isoformat(),))

    return AppDb(Database(full_path, schema, columns_added, seed=(prefs_since,), rows=True))


def _usage(data_dir: Path) -> UsageDb:
    full_path = data_dir / "usage.db"
    schema = "usage.sql"
    # added since the table was first made: logs from before the column existed lack it
    columns_added = {"answers": {"report_asked": "INTEGER DEFAULT 1"}}
    return UsageDb(Database(full_path, schema, columns_added))


def _cache(data_dir: Path) -> CacheDb:
    full_path = data_dir / "llm_cache.db"
    schema = "llm_cache.sql"
    # added since the table was first made: before responses were tagged with their chat
    columns_added = {"responses": {"chat": "TEXT", "conversation": "TEXT"}}
    return CacheDb(Database(full_path, schema, columns_added))


def open_databases(data_dir: Path) -> Databases:
    """Theo's databases in this data folder (theo.settings: data). Nothing is opened or made
    until one is used."""
    return Databases(_app(data_dir), _usage(data_dir), _cache(data_dir))
