"""Sign-ups and sign-in problems, recorded for the admin page."""

from __future__ import annotations

from pathlib import Path
from datetime import timedelta


from theo.accounts.db import _now, connect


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
