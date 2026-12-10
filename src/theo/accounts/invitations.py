"""Invitations: a code the owner gives someone, which they accept to make their account."""

from __future__ import annotations

import secrets
import sqlite3
from pathlib import Path
from datetime import timedelta


from theo.accounts.db import AccountError, CODE_ALPHABET, INVITE_DAYS, ROLES, User, _hash, _now, connect
from theo.accounts.users import create_user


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
        sql = "INSERT INTO invites (token, role, note, created, expires) VALUES (?,?,?,?,?)"
        db.execute(sql,
                   (_hash(_code(token)), role, note, _now().isoformat(), (_now() + timedelta(days=days)).isoformat()))
    return token


def _invite_row(db: sqlite3.Connection, token: str):
    """The invitation for a code; older, longer invitation tokens are matched exactly."""
    select_invites = "SELECT * FROM invites WHERE token=?"
    return (db.execute(select_invites, (_hash(_code(token)),)).fetchone()
            or db.execute(select_invites, (_hash(token),)).fetchone())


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
        sql = "UPDATE invites SET used_by=? WHERE token=?"
        db.execute(sql, (user.id, inv["token"]))
    return user
