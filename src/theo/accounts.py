"""Accounts: users, sign-up, invitations, logins, which user each chat belongs to, and quotas.

Everything lives in data/app.db (SQLite), apart from the library index, which `st index`
rebuilds. Roles:

  owner    runs Theo: sees every work, has no quota, can invite and approve people
  friend   everyone else: sees the works their licences allow others to see, has a quota

A friend's status is "trial" (signed up: the admin page's Free questions in all, then they
wait for the owner's approval) or "approved" (invited, or approved: a daily quota, the owner's
choice per person or the admin page's Questions a day). Sign-up is open only once the owner has set the
answer to the sign-up question (a question only the church would know); the answer is kept in
the settings table here, never in the repository.

Passwords are stored as Argon2 hashes. Invitation and login tokens are random and stored only
as SHA-256 hashes, so a copy of the database can't be used to sign in.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError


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


# ---------------------------------------------------------------------- users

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


# ---------------------------------------------------------------------- invitations

def _code(token: str) -> str:
    """An invitation code as typed (any case, with or without the dash) -> its stored form."""
    return "".join(token.split()).replace("-", "").upper()


def invite(data_dir: Path, role: str = "friend", note: str = "", days: int = INVITE_DAYS) -> str:
    """A new invitation; returns its code, e.g. 7KQM-X4TP (shown once: only its hash is kept)."""
    if role not in ROLES:
        raise AccountError(f"Unknown role {role!r}")
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    token = f"{raw[:4]}-{raw[4:]}"
    with connect(data_dir) as db:
        db.execute("INSERT INTO invites (token, role, note, created, expires) VALUES (?,?,?,?,?)",
                   (_hash(_code(token)), role, note, _now().isoformat(), (_now() + timedelta(days=days)).isoformat()))
    return token


def _invite_row(db, token: str):
    """The invitation for a code; older, longer invitation tokens are matched exactly."""
    return (db.execute("SELECT * FROM invites WHERE token=?", (_hash(_code(token)),)).fetchone()
            or db.execute("SELECT * FROM invites WHERE token=?", (_hash(token),)).fetchone())


def invitation(data_dir: Path, token: str) -> sqlite3.Row | None:
    """The invitation, if it can still be used."""
    with connect(data_dir) as db:
        row = _invite_row(db, token)
    if not row or row["used_by"] is not None or row["expires"] < _now().isoformat():
        return None
    return row


def accept(data_dir: Path, token: str, username: str, name: str, password: str) -> User:
    """A new account from an invitation: approved from the start (no trial)."""
    inv = invitation(data_dir, token)
    if not inv:
        raise AccountError("This invitation has expired or has already been used.")
    user = create_user(data_dir, username, name, password, inv["role"], "approved")
    with connect(data_dir) as db:
        db.execute("UPDATE invites SET used_by=? WHERE token=?", (user.id, inv["token"]))
    return user


# ---------------------------------------------------------------------- sign-up

DEFAULT_QUESTION = "What street is the church on?"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Words that name a kind of street, ignored when checking an answer ("Main St" = "main street" = "Main").
STREET_WORDS = {"street", "st", "str", "avenue", "ave", "av", "road", "rd", "lane", "ln", "drive", "dr",
                "boulevard", "blvd", "way", "place", "pl", "court", "ct", "terrace", "ter"}


def setting(data_dir: Path, key: str, default: str = "") -> str:
    with connect(data_dir) as db:
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(data_dir: Path, key: str, value: str) -> None:
    with connect(data_dir) as db:
        db.execute("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (key, value))


def signup_question(data_dir: Path) -> tuple[str, str]:
    """(question, answer); sign-up is open only when there is an answer."""
    return setting(data_dir, "signup_question") or DEFAULT_QUESTION, setting(data_dir, "signup_answer")


# Limits the owner sets on the admin page (Settings), kept in the settings table; these are the
# defaults, ranges and wording. Never environment variables: one place to see and change them.
LIMITS: dict[str, dict] = {
    "daily_questions": {
        "default": 10, "min": 0, "max": 1000, "label": "Questions a day",
        "help": "For each approved reader, unless set for them under People. You have no limit."},
    "trial_questions": {
        "default": 10, "min": 0, "max": 1000, "label": "Free questions",
        "help": "What someone who signs up may ask before you approve them."},
    "lookups_per_day": {
        "default": 50, "min": 0, "max": 10000, "label": "Bible-reader lookups a day",
        "help": "Passages found from a description (\"the prodigal son\"), for each reader. Cheap, not free."},
    "explains_per_day": {
        "default": 20, "min": 0, "max": 1000, "label": "Quick explanations a day",
        "help": "Ask Theo on verses chosen in the Bible reader: a short explanation from the commentaries "
                "(a few cents each). Separate from the questions a day; ones already written for the same "
                "verses are free."},
    "summaries_per_day": {
        "default": 10, "min": 0, "max": 1000, "label": "New summaries a day",
        "help": "AI summaries of a chapter's commentaries each reader may have written (about 10–15 cents "
                "each). Ones already written are free for everyone to read."},
    "max_active": {
        "default": 5, "min": 1, "max": 50, "label": "Answers at once",
        "help": "Answers written at the same moment; more get \"Theo is busy\". Each takes up to about "
                "0.5 GB of memory: about 4 on a 4 GB server, 8 on 8 GB."},
}


def limit(data_dir: Path, key: str) -> int:
    """A limit's current value (LIMITS)."""
    spec = LIMITS[key]
    try:
        return int(setting(data_dir, key) or spec["default"])
    except ValueError:
        return spec["default"]


def set_limits(data_dir: Path, values: dict[str, int]) -> None:
    for key, value in values.items():
        spec = LIMITS.get(key)
        if not spec:
            raise AccountError(f"There's no setting {key!r}.")
        if not spec["min"] <= int(value) <= spec["max"]:
            raise AccountError(f"{spec['label']} must be between {spec['min']} and {spec['max']}.")
    for key, value in values.items():
        set_setting(data_dir, key, str(int(value)))


def limits(data_dir: Path) -> list[dict]:
    """Every limit with its value, for the admin page."""
    return [{"key": k, **spec, "value": limit(data_dir, k)} for k, spec in LIMITS.items()]


def site_url(data_dir: Path) -> str:
    """Theo's own address, for invitation links made outside a browser (`theo invite`); set on the
    admin page (filled in from the browser the first time the owner opens it)."""
    return setting(data_dir, "site_url").rstrip("/")


def _plain(answer: str) -> str:
    words = re.sub(r"[^\w\s]", " ", answer.lower()).split()
    while len(words) > 1 and words[-1] in STREET_WORDS:
        words.pop()
    return " ".join(words)


def answer_matches(given: str, expected: str) -> bool:
    """Any case, punctuation and spacing, with or without "Street", "St." and the like."""
    return bool(_plain(expected)) and _plain(given) == _plain(expected)


def sign_up(data_dir: Path, email: str, name: str, password: str, answer: str) -> User:
    """A new account on the trial; the email address is its username."""
    question, expected = signup_question(data_dir)
    if not expected:
        raise AccountError("Sign-up isn't open. Ask for an invitation instead.")
    if not answer_matches(answer, expected):
        raise AccountError("That isn't the answer to the question. Ask someone at church if you're not sure.")
    email = email.strip().lower()
    if not EMAIL.match(email):
        raise AccountError("Please give your email address.")
    try:
        return create_user(data_dir, email, name, password, "friend", "trial")
    except AccountError as e:
        if "taken" in str(e):
            raise AccountError("There's already an account with that email address. Sign in instead.") from None
        raise


# ---------------------------------------------------------------------- answer settings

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


# ---------------------------------------------------------------------- sign-up and sign-in events

# What the admin page shows of sign-ups and sign-in problems; kept for EVENT_DAYS. Never a password.
EVENT_KINDS = {
    "signup": "Signed up",
    "signup_failed": "Sign-up refused",
    "login_failed": "Sign-in failed",
    "invite_failed": "Invitation code refused",
    "blocked": "Too many failures: blocked for a while",
}
EVENT_DAYS = 90


def record_event(data_dir: Path, kind: str, address: str = "", who: str = "", detail: str = "") -> None:
    """Log a sign-up, a refused sign-up (detail: why, and a wrong answer as given), a failed
    sign-in or invitation code, or an address blocked for too many failures."""
    with connect(data_dir) as db:
        db.execute("DELETE FROM auth_events WHERE at < ?", ((_now() - timedelta(days=EVENT_DAYS)).isoformat(),))
        db.execute("INSERT INTO auth_events VALUES (?,?,?,?,?)",
                   (_now().isoformat(), kind, address[:64], who.strip()[:200], detail[:300]))


def events(data_dir: Path, days: int = 30, most: int = 200) -> list[dict]:
    """The latest sign-up and sign-in events, newest first."""
    since = (_now() - timedelta(days=days)).isoformat()
    with connect(data_dir) as db:
        rows = db.execute("SELECT * FROM auth_events WHERE at > ? ORDER BY at DESC LIMIT ?", (since, most)).fetchall()
    return [dict(r) | {"label": EVENT_KINDS.get(r["kind"], r["kind"])} for r in rows]


# ---------------------------------------------------------------------- logins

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


# ---------------------------------------------------------------------- chats and quotas

def record_chat(data_dir: Path, conversation: str, user: User) -> None:
    with connect(data_dir) as db:
        db.execute("INSERT OR IGNORE INTO chats VALUES (?,?,?)", (conversation, user.id, _now().isoformat()))


def chat_users(data_dir: Path) -> dict[str, int]:
    """Claude Code session ID -> the user it belongs to."""
    with connect(data_dir) as db:
        return dict(db.execute("SELECT conversation, user_id FROM chats").fetchall())


def trial_questions(data_dir: Path) -> int:
    """Free questions for someone who signed up, before the owner approves them."""
    return limit(data_dir, "trial_questions")


def daily_limit(data_dir: Path, user: User) -> int | None:
    """Questions a day once approved (None: no limit): the person's own limit, or else the
    default set on the admin page. The owner has none."""
    if user.is_owner:
        return None
    return user.own_limit if user.own_limit is not None else limit(data_dir, "daily_questions")


def allowance(data_dir: Path, user: User) -> dict:
    """What the user may still ask: {"kind": "none" | "trial" | "daily", "used", "limit"}. On the
    trial, questions are counted over all time; once approved, over the last 24 hours, but not
    from before the approval (the free questions don't use up the first day)."""
    if user.is_owner:
        return {"kind": "none", "used": questions_today(data_dir, user), "limit": None}
    if user.status == "trial":
        return {"kind": "trial", "used": questions_in(data_dir, user, 36500), "limit": trial_questions(data_dir)}
    return {"kind": "daily", "used": _questions_toward_today(data_dir, user), "limit": daily_limit(data_dir, user)}


def people(data_dir: Path) -> list[dict]:
    """Every account for the admin page, with its questions and whether it waits for approval."""
    day, trial = (_now() - timedelta(days=1)).isoformat(), trial_questions(data_dir)
    with connect(data_dir) as db:
        rows = db.execute("""
            SELECT u.id, u.username, u.name, u.role, u.status, u.disabled, u.created, u.last_seen,
                   u.daily_limit,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id AND q.at > ?) AS today,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id) AS total
            FROM users u ORDER BY u.id""", (day,)).fetchall()
    return [dict(r) | {"waiting": r["status"] == "trial" and r["total"] >= trial and not r["disabled"]}
            for r in rows]


def questions_today(data_dir: Path, user: User) -> int:
    return questions_in(data_dir, user, 1)


def _questions_toward_today(data_dir: Path, user: User) -> int:
    """Questions in the last 24 hours since the account was approved (all of them, for an account
    approved from the start)."""
    since = (_now() - timedelta(days=1)).isoformat()
    with connect(data_dir) as db:
        row = db.execute("SELECT approved_at FROM users WHERE id=?", (user.id,)).fetchone()
        if row and row["approved_at"] and row["approved_at"] > since:
            since = row["approved_at"]
        return db.execute("SELECT count(*) FROM questions WHERE user_id=? AND at > ?",
                          (user.id, since)).fetchone()[0]


def questions_in(data_dir: Path, user: User, days: int) -> int:
    """Questions (answers, Go deepers, refreshes) the user asked in the last `days` days."""
    since = _now() - timedelta(days=days)
    with connect(data_dir) as db:
        return db.execute("SELECT count(*) FROM questions WHERE user_id=? AND at > ?",
                          (user.id, since.isoformat())).fetchone()[0]


def use_question(data_dir: Path, user: User, kind: str) -> None:
    """Count one question (an answer, Go deeper or a refresh) against the user's quota."""
    with connect(data_dir) as db:
        db.execute("INSERT INTO questions VALUES (?,?,?)", (user.id, _now().isoformat(), kind))
