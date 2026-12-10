"""The accounts database (data/app.db): its tables, the User a row becomes, and the checks on a
new username and password. The other modules of theo.accounts open it with connect()."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone

from argon2 import PasswordHasher



ROLES = ("owner", "friend")
STATUSES = ("trial", "approved")
LOGIN_DAYS = 30
INVITE_DAYS = 14
# Invitation codes: 8 characters without look-alikes (no 0/O, 1/I/L), shown as XXXX-XXXX and read
# without regard to case or dashes. 31^8 is about 850 billion; with failed guesses limited per
# address (theo.routes.auth), a live invitation can't be found by guessing.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_hasher = PasswordHasher()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL,
  password TEXT NOT NULL, role TEXT NOT NULL, created TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS invites (
  token TEXT PRIMARY KEY, role TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created TEXT NOT NULL,
  expires TEXT NOT NULL, used_by INTEGER
);
CREATE TABLE IF NOT EXISTS logins (
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created TEXT NOT NULL, expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chats (
  conversation TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
  user_id INTEGER NOT NULL, at TEXT NOT NULL, kind TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS questions_user ON questions(user_id, at);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prefs (user_id INTEGER PRIMARY KEY, value TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS auth_events (
  at TEXT NOT NULL, kind TEXT NOT NULL, address TEXT NOT NULL DEFAULT '', who TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS auth_events_at ON auth_events(at);
"""


@dataclass
class User:
    id: int
    username: str
    name: str
    role: str
    status: str = "approved"
    own_limit: int | None = None          # questions a day for this person (None: the default)

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


class AccountError(Exception):
    """A problem to show the person: a taken username, a used invitation, a short password."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def connect(data_dir: Path) -> sqlite3.Connection:
    db_path = data_dir / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    columns = {r[1] for r in db.execute("PRAGMA table_info(users)")}
    if "last_seen" not in columns:
        db.execute("ALTER TABLE users ADD COLUMN last_seen TEXT")     # added 2026-12: Right now in Usage
    if "status" not in columns:                                       # added 2026-12: sign-up
        db.execute("ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'approved'")
        db.execute("ALTER TABLE users ADD COLUMN daily_limit INTEGER")
    if "approved_at" not in columns:                                  # added 2026-12: approval starts the day afresh
        db.execute("ALTER TABLE users ADD COLUMN approved_at TEXT")
    # when answer settings moved from the browser to the account (2026-12): an older account
    # takes its browser's settings once (adopts_browser_prefs); a newer one starts from the defaults
    db.execute("INSERT OR IGNORE INTO settings VALUES ('prefs_since', ?)", (_now().isoformat(),))
    return db


def _user(row) -> User | None:
    return User(row["id"], row["username"], row["name"], row["role"], row["status"], row["daily_limit"]) \
        if row else None


def _check(username: str, name: str, password: str) -> tuple[str, str]:
    username, name = username.strip(), " ".join(name.split())
    if not 2 <= len(username) <= 80 or any(c.isspace() for c in username):
        raise AccountError("Choose a username (or your email address) without spaces.")
    if not name:
        raise AccountError("Please give your name.")
    if len(password) < 10:
        raise AccountError("Choose a password of at least 10 characters.")
    return username, name
