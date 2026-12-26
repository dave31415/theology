"""Sign-ups, sign-in problems, accounts locked for trying to exploit Theo and readers who keep sending
what isn't for Theo, recorded for the admin page."""

from __future__ import annotations

from datetime import datetime, timedelta


from theo.accounts.db import User, _now
from theo.accounts.site import limit
from theo.store import AppDb


# What the admin page shows of sign-ups and sign-in problems; kept for EVENT_DAYS. Never a password.
EVENT_KINDS = {
    "signup": "Signed up",
    "signup_failed": "Sign-up refused",
    "login_failed": "Sign-in failed",
    "invite_failed": "Invitation code refused",
    "blocked": "Too many failures: blocked for a while",
    "locked": "Account locked: tried to exploit Theo",
    "refused": "Question refused: looked like an attack",
    "flagged": "Several messages in a day that aren't for Theo",
    "paused": "Paused for an hour: many messages that aren't for Theo",
}
# One message each, only counted (off_subject), not listed: something off the subject, or a question
# about how Theo is made. The second never pauses anyone.
ASIDE, TECHNICAL = "aside", "technical"
PAUSE = timedelta(hours=1)
LONG = {"locked", "refused", "flagged", ASIDE, TECHNICAL}      # kinds whose detail is a reader's message
EVENT_DAYS = 90


def record_event(app: AppDb, kind: str, address: str = "", who: str = "", detail: str = "") -> None:
    """Log a sign-up, a refused sign-up (detail: why, and a wrong answer as given), a failed
    sign-in or invitation code, or an address blocked for too many failures."""
    with app.connect() as db:
        delete_auth_events = "DELETE FROM auth_events WHERE at < ?"
        db.execute(delete_auth_events, ((_now() - timedelta(days=EVENT_DAYS)).isoformat(),))
        insert_auth_events = "INSERT INTO auth_events VALUES (?,?,?,?,?)"
        db.execute(insert_auth_events, (_now().isoformat(), kind, address[:64], who.strip()[:200],
                                        detail[:2000 if kind in LONG else 300]))


def sign_ups_today(app: AppDb, address: str) -> tuple[int, int]:
    """Accounts made by signing up in the last 24 hours: from this address, and in all."""
    since = (_now() - timedelta(days=1)).isoformat()
    sql = "SELECT count(*) AS every, coalesce(sum(address=?), 0) AS here FROM auth_events WHERE kind='signup' AND at > ?"
    with app.connect() as db:
        row = db.execute(sql, (address[:64], since)).fetchone()
    return row["here"], row["every"]


def _today(app: AppDb, user: User, kinds: tuple[str, ...], since: str = "") -> list[str]:
    """The user's messages of these kinds in the last 24 hours (and after `since`), oldest first."""
    day = max((_now() - timedelta(days=1)).isoformat(), since)
    sql = f"SELECT detail FROM auth_events WHERE who=? AND at > ? AND kind IN ({','.join('?' * len(kinds))}) ORDER BY at"
    with app.connect() as db:
        return [r["detail"] for r in db.execute(sql, (user.username, day, *kinds))]


def _last(app: AppDb, user: User, kind: str) -> str:
    sql = "SELECT coalesce(max(at), '') FROM auth_events WHERE who=? AND kind=?"
    with app.connect() as db:
        return db.execute(sql, (user.username, kind)).fetchone()[0]


def off_subject(app: AppDb, user: User, kind: str, message: str, address: str) -> bool:
    """Count a message that isn't for Theo (kind: ASIDE or TECHNICAL). A few in a day flag the
    reader for the owner; more asides pause their questions (paused). Returns whether this one did."""
    record_event(app, kind, address, user.username, message)
    few, many = limit(app, "asides_flag"), limit(app, "asides_pause")
    recent = _today(app, user, (ASIDE, TECHNICAL), since=_last(app, user, "flagged"))
    if few and len(recent) >= few:
        record_event(app, "flagged", address, user.username, " | ".join(m[:300] for m in recent))
    asides = len(_today(app, user, (ASIDE,)))
    if kind != ASIDE or not many or asides < many:
        return False
    record_event(app, "paused", address, user.username, f"{asides} in 24 hours")
    return True


def paused(app: AppDb, user: User) -> int:
    """How many minutes more the user may ask nothing (0: they may)."""
    last = _last(app, user, "paused")
    left = datetime.fromisoformat(last) + PAUSE - _now() if last else timedelta(0)
    return max(0, -(-int(left.total_seconds()) // 60))


def events(app: AppDb, days: int = 30, most: int = 200) -> list[dict]:
    """The latest sign-up and sign-in events, newest first."""
    since = (_now() - timedelta(days=days)).isoformat()
    with app.connect() as db:
        sql = "SELECT * FROM auth_events WHERE at > ? AND kind NOT IN (?,?) ORDER BY at DESC LIMIT ?"
        rows = db.execute(sql, (since, ASIDE, TECHNICAL, most)).fetchall()
    return [dict(r) | {"label": EVENT_KINDS.get(r["kind"], r["kind"])} for r in rows]
