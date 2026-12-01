"""Accounts: users, invitations, logins, which user each chat belongs to, and daily quotas.

Everything lives in data/app.db (SQLite), apart from the library index, which `st index`
rebuilds. Roles:

  owner    runs Theo: sees every work, has no quota, can invite people
  friend   invited: sees the works their licences allow others to see, has a daily quota

Passwords are stored as Argon2 hashes. Invitation and login tokens are random and stored only
as SHA-256 hashes, so a copy of the database can't be used to sign in.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from st import paths

ROLES = ("owner", "friend")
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
"""


@dataclass
class User:
    id: int
    username: str
    name: str
    role: str

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


class AccountError(Exception):
    """A problem to show the person: a taken username, a used invitation, a short password."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def connect() -> sqlite3.Connection:
    db_path = paths.DATA / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    if "last_seen" not in {r[1] for r in db.execute("PRAGMA table_info(users)")}:
        db.execute("ALTER TABLE users ADD COLUMN last_seen TEXT")     # added 2026-12: Right now in Usage
    return db


def _user(row) -> User | None:
    return User(row["id"], row["username"], row["name"], row["role"]) if row else None


def _check(username: str, name: str, password: str) -> tuple[str, str]:
    username, name = username.strip(), " ".join(name.split())
    if not 2 <= len(username) <= 80 or any(c.isspace() for c in username):
        raise AccountError("Choose a username (or your email address) without spaces.")
    if not name:
        raise AccountError("Please give your name.")
    if len(password) < 10:
        raise AccountError("Choose a password of at least 10 characters.")
    return username, name


# ---------------------------------------------------------------------- users

def create_user(username: str, name: str, password: str, role: str = "friend") -> User:
    if role not in ROLES:
        raise AccountError(f"Unknown role {role!r}")
    username, name = _check(username, name, password)
    with connect() as db:
        try:
            cur = db.execute("INSERT INTO users (username, name, password, role, created) VALUES (?,?,?,?,?)",
                             (username, name, _hasher.hash(password), role, _now().isoformat()))
        except sqlite3.IntegrityError:
            raise AccountError("That username is taken.") from None
        return User(cur.lastrowid, username, name, role)


def authenticate(username: str, password: str) -> User | None:
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE username=? AND disabled=0", (username.strip(),)).fetchone()
    if not row:
        _hasher.hash(password)               # same time taken whether or not the user exists
        return None
    try:
        _hasher.verify(row["password"], password)
    except (VerifyMismatchError, InvalidHashError):
        return None
    return _user(row)


def set_password(username: str, password: str) -> None:
    """A new password; every device signed in to the account is signed out (a lost phone, say)."""
    if len(password) < 10:
        raise AccountError("Choose a password of at least 10 characters.")
    with connect() as db:
        if not db.execute("UPDATE users SET password=? WHERE username=?",
                          (_hasher.hash(password), username)).rowcount:
            raise AccountError(f"No user {username!r}")
        db.execute("DELETE FROM logins WHERE user_id=(SELECT id FROM users WHERE username=?)", (username,))


def set_disabled(username: str, disabled: bool) -> None:
    with connect() as db:
        if not db.execute("UPDATE users SET disabled=? WHERE username=?", (int(disabled), username)).rowcount:
            raise AccountError(f"No user {username!r}")
        if disabled:
            db.execute("DELETE FROM logins WHERE user_id=(SELECT id FROM users WHERE username=?)", (username,))


def users() -> list[sqlite3.Row]:
    with connect() as db:
        return db.execute("SELECT id, username, name, role, created, disabled, last_seen FROM users ORDER BY id").fetchall()


def recently_active(hours: int = 24) -> list[dict]:
    """Accounts seen in the last `hours`, most recent first, with their questions in that time."""
    since = (_now() - timedelta(hours=hours)).isoformat()
    with connect() as db:
        return [dict(r) for r in db.execute("""
            SELECT u.id, u.username, u.name, u.last_seen,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id AND q.at > ?) AS questions
            FROM users u WHERE u.last_seen > ? ORDER BY u.last_seen DESC""", (since, since))]


def owner() -> User | None:
    with connect() as db:
        return _user(db.execute("SELECT * FROM users WHERE role='owner' AND disabled=0 ORDER BY id").fetchone())


# ---------------------------------------------------------------------- invitations

def _code(token: str) -> str:
    """An invitation code as typed (any case, with or without the dash) -> its stored form."""
    return "".join(token.split()).replace("-", "").upper()


def invite(role: str = "friend", note: str = "", days: int = INVITE_DAYS) -> str:
    """A new invitation; returns its code, e.g. 7KQM-X4TP (shown once: only its hash is kept)."""
    if role not in ROLES:
        raise AccountError(f"Unknown role {role!r}")
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    token = f"{raw[:4]}-{raw[4:]}"
    with connect() as db:
        db.execute("INSERT INTO invites (token, role, note, created, expires) VALUES (?,?,?,?,?)",
                   (_hash(_code(token)), role, note, _now().isoformat(), (_now() + timedelta(days=days)).isoformat()))
    return token


def _invite_row(db, token: str):
    """The invitation for a code; older, longer invitation tokens are matched exactly."""
    return (db.execute("SELECT * FROM invites WHERE token=?", (_hash(_code(token)),)).fetchone()
            or db.execute("SELECT * FROM invites WHERE token=?", (_hash(token),)).fetchone())


def invitation(token: str) -> sqlite3.Row | None:
    """The invitation, if it can still be used."""
    with connect() as db:
        row = _invite_row(db, token)
    if not row or row["used_by"] is not None or row["expires"] < _now().isoformat():
        return None
    return row


def accept(token: str, username: str, name: str, password: str) -> User:
    inv = invitation(token)
    if not inv:
        raise AccountError("This invitation has expired or has already been used.")
    user = create_user(username, name, password, inv["role"])
    with connect() as db:
        db.execute("UPDATE invites SET used_by=? WHERE token=?", (user.id, inv["token"]))
    return user


# ---------------------------------------------------------------------- logins

def login(user: User) -> str:
    """A new login token for the cookie."""
    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute("DELETE FROM logins WHERE expires < ?", (_now().isoformat(),))
        db.execute("INSERT INTO logins VALUES (?,?,?,?)", (_hash(token), user.id, _now().isoformat(),
                                                          (_now() + timedelta(days=LOGIN_DAYS)).isoformat()))
    return token


def user_for(token: str | None) -> User | None:
    """The signed-in user, extending the login to LOGIN_DAYS from now (at most once a day), so
    someone who keeps using Theo stays signed in."""
    if not token:
        return None
    now = _now()
    with connect() as db:
        row = db.execute("SELECT u.*, l.expires AS login_expires FROM logins l JOIN users u ON u.id = l.user_id "
                         "WHERE l.token=? AND l.expires > ? AND u.disabled=0",
                         (_hash(token), now.isoformat())).fetchone()
        if row and row["login_expires"] < (now + timedelta(days=LOGIN_DAYS - 1)).isoformat():
            db.execute("UPDATE logins SET expires=? WHERE token=?",
                       ((now + timedelta(days=LOGIN_DAYS)).isoformat(), _hash(token)))
        if row and (row["last_seen"] or "") < (now - timedelta(minutes=1)).isoformat():
            db.execute("UPDATE users SET last_seen=? WHERE id=?", (now.isoformat(), row["id"]))   # once a minute
    return _user(row)


def logout(token: str | None) -> None:
    if token:
        with connect() as db:
            db.execute("DELETE FROM logins WHERE token=?", (_hash(token),))


# ---------------------------------------------------------------------- chats and quotas

def record_chat(conversation: str, user: User) -> None:
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO chats VALUES (?,?,?)", (conversation, user.id, _now().isoformat()))


def chat_users() -> dict[str, int]:
    """Claude Code session ID -> the user it belongs to."""
    with connect() as db:
        return dict(db.execute("SELECT conversation, user_id FROM chats").fetchall())


def daily_limit(user: User) -> int | None:
    """Questions a day (None: no limit). THEO_DAILY_QUESTIONS sets it for friends (default 15)."""
    return None if user.is_owner else int(os.environ.get("THEO_DAILY_QUESTIONS", "15"))


def questions_today(user: User) -> int:
    return questions_in(user, 1)


def questions_in(user: User, days: int) -> int:
    """Questions (answers, Go deepers, refreshes) the user asked in the last `days` days."""
    since = _now() - timedelta(days=days)
    with connect() as db:
        return db.execute("SELECT count(*) FROM questions WHERE user_id=? AND at > ?",
                          (user.id, since.isoformat())).fetchone()[0]


def use_question(user: User, kind: str) -> None:
    """Count one question (an answer, Go deeper or a refresh) against the user's quota."""
    with connect() as db:
        db.execute("INSERT INTO questions VALUES (?,?,?)", (user.id, _now().isoformat(), kind))
