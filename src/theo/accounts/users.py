"""Users and their logins: creating and changing accounts, signing in and out, and the answer
settings kept with an account."""

from __future__ import annotations

import json
import secrets
import sqlite3
from pathlib import Path
from datetime import timedelta

from argon2.exceptions import InvalidHashError, VerifyMismatchError

from theo.accounts.db import AccountError, CODE_ALPHABET, LOGIN_DAYS, ROLES, STATUSES, User, _check, _hash, _hasher, _now, _user, connect


def create_user(data_dir: Path, username: str, name: str, password: str, role: str = "friend",
                status: str = "approved") -> User:
    if role not in ROLES or status not in STATUSES:
        raise AccountError(f"Unknown role {role!r} or status {status!r}")
    username, name = _check(username, name, password)
    with connect(data_dir) as db:
        try:
            cur = db.execute("INSERT INTO users (username, name, password, role, created, status) "
                             "VALUES (?,?,?,?,?,?)",
                             (username, name, _hasher.hash(password), role, _now().isoformat(), status))
        except sqlite3.IntegrityError:
            raise AccountError("That username is taken.") from None
        assert cur.lastrowid is not None
        return User(cur.lastrowid, username, name, role, status)


def authenticate(data_dir: Path, username: str, password: str) -> User | None:
    with connect(data_dir) as db:
        row = db.execute("SELECT * FROM users WHERE username=? AND disabled=0", (username.strip(),)).fetchone()
    if not row:
        _hasher.hash(password)               # same time taken whether or not the user exists
        return None
    try:
        _hasher.verify(row["password"], password)
    except (VerifyMismatchError, InvalidHashError):
        return None
    return _user(row)


def set_password(data_dir: Path, username: str, password: str) -> None:
    """A new password; every device signed in to the account is signed out (a lost phone, say)."""
    if len(password) < 10:
        raise AccountError("Choose a password of at least 10 characters.")
    with connect(data_dir) as db:
        if not db.execute("UPDATE users SET password=? WHERE username=?",
                          (_hasher.hash(password), username)).rowcount:
            raise AccountError(f"No user {username!r}")
        db.execute("DELETE FROM logins WHERE user_id=(SELECT id FROM users WHERE username=?)", (username,))


def set_disabled(data_dir: Path, username: str, disabled: bool) -> None:
    with connect(data_dir) as db:
        if not db.execute("UPDATE users SET disabled=? WHERE username=?", (int(disabled), username)).rowcount:
            raise AccountError(f"No user {username!r}")
        if disabled:
            db.execute("DELETE FROM logins WHERE user_id=(SELECT id FROM users WHERE username=?)", (username,))


def username_of(data_dir: Path, user_id: int) -> str:
    with connect(data_dir) as db:
        row = db.execute("SELECT username FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise AccountError(f"No user {user_id}")
    return row["username"]


def set_status(data_dir: Path, user_id: int, status: str) -> None:
    """Approve someone ("approved"), or put them back on the trial ("trial")."""
    if status not in STATUSES:
        raise AccountError(f"Unknown status {status!r}")
    # approving starts the daily allowance afresh: free questions don't count against the first day
    approved_at = _now().isoformat() if status == "approved" else None
    with connect(data_dir) as db:
        if not db.execute("UPDATE users SET status=?, approved_at=? WHERE id=?",
                          (status, approved_at, user_id)).rowcount:
            raise AccountError(f"No user {user_id}")


def set_limit(data_dir: Path, user_id: int, limit: int | None) -> None:
    """Questions a day for this person once approved (None: the default, the admin page's Questions a day)."""
    if limit is not None and not 0 <= limit <= 1000:
        raise AccountError("A daily limit is between 0 and 1000 questions.")
    with connect(data_dir) as db:
        if not db.execute("UPDATE users SET daily_limit=? WHERE id=?", (limit, user_id)).rowcount:
            raise AccountError(f"No user {user_id}")


def new_password() -> str:
    """A password to give someone (a reset): four groups of letters and digits."""
    return "-".join("".join(secrets.choice(CODE_ALPHABET.lower()) for _ in range(4)) for _ in range(4))


def users(data_dir: Path) -> list[sqlite3.Row]:
    with connect(data_dir) as db:
        return db.execute("SELECT id, username, name, role, created, disabled, last_seen FROM users ORDER BY id").fetchall()


def recently_active(data_dir: Path, hours: int = 24) -> list[dict]:
    """Accounts seen in the last `hours`, most recent first, with their questions in that time."""
    since = (_now() - timedelta(hours=hours)).isoformat()
    with connect(data_dir) as db:
        return [dict(r) for r in db.execute("""
            SELECT u.id, u.username, u.name, u.last_seen,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id AND q.at > ?) AS questions
            FROM users u WHERE u.last_seen > ? ORDER BY u.last_seen DESC""", (since, since))]


def owner(data_dir: Path) -> User | None:
    with connect(data_dir) as db:
        return _user(db.execute("SELECT * FROM users WHERE role='owner' AND disabled=0 ORDER BY id").fetchone())


def login(data_dir: Path, user: User) -> str:
    """A new login token for the cookie."""
    token = secrets.token_urlsafe(32)
    with connect(data_dir) as db:
        db.execute("DELETE FROM logins WHERE expires < ?", (_now().isoformat(),))
        db.execute("INSERT INTO logins VALUES (?,?,?,?)", (_hash(token), user.id, _now().isoformat(),
                                                          (_now() + timedelta(days=LOGIN_DAYS)).isoformat()))
    return token


def user_for(data_dir: Path, token: str | None) -> User | None:
    """The signed-in user, extending the login to LOGIN_DAYS from now (at most once a day), so
    someone who keeps using Theo stays signed in."""
    if not token:
        return None
    now = _now()
    with connect(data_dir) as db:
        row = db.execute("SELECT u.*, l.expires AS login_expires FROM logins l JOIN users u ON u.id = l.user_id "
                         "WHERE l.token=? AND l.expires > ? AND u.disabled=0",
                         (_hash(token), now.isoformat())).fetchone()
        if row and row["login_expires"] < (now + timedelta(days=LOGIN_DAYS - 1)).isoformat():
            db.execute("UPDATE logins SET expires=? WHERE token=?",
                       ((now + timedelta(days=LOGIN_DAYS)).isoformat(), _hash(token)))
        if row and (row["last_seen"] or "") < (now - timedelta(minutes=1)).isoformat():
            db.execute("UPDATE users SET last_seen=? WHERE id=?", (now.isoformat(), row["id"]))   # once a minute
    return _user(row)


def logout(data_dir: Path, token: str | None) -> None:
    if token:
        with connect(data_dir) as db:
            db.execute("DELETE FROM logins WHERE token=?", (_hash(token),))


# What answers are shaped by (Settings › Answers and About you), kept with the account so they
# follow the reader to any device and aren't shared by people using one browser. Display settings
# (theme, text size…) stay in the browser.
PREF_KEYS = ("answer", "profile")
PREFS_MAX = 4000                         # bytes of JSON: a few choices, never free text


def prefs(data_dir: Path, user_id: int) -> dict | None:
    """This reader's saved answer settings, or None if they haven't any yet."""
    with connect(data_dir) as db:
        row = db.execute("SELECT value FROM prefs WHERE user_id=?", (user_id,)).fetchone()
    return json.loads(row["value"]) if row else None


def set_prefs(data_dir: Path, user_id: int, value: dict) -> None:
    kept = {k: value[k] for k in PREF_KEYS if isinstance(value.get(k), dict)}
    text = json.dumps(kept, ensure_ascii=False)
    if len(text.encode()) > PREFS_MAX:
        raise AccountError("Those settings are too large.")
    with connect(data_dir) as db:
        db.execute("INSERT INTO prefs VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET value=excluded.value, "
                   "updated=excluded.updated", (user_id, text, _now().isoformat()))


def adopts_browser_prefs(data_dir: Path, user_id: int) -> bool:
    """An account from before answer settings moved to the server, with none saved yet: it takes
    the ones its browser has (once). A newer account starts from the defaults."""
    with connect(data_dir) as db:
        if db.execute("SELECT 1 FROM prefs WHERE user_id=?", (user_id,)).fetchone():
            return False
        row = db.execute("SELECT created FROM users WHERE id=?", (user_id,)).fetchone()
        since = db.execute("SELECT value FROM settings WHERE key='prefs_since'").fetchone()
    return bool(row is None or (since and row["created"] < since["value"]))   # None: no-auth's owner
