"""Whose chat is whose, and how many questions each reader has left."""

from __future__ import annotations

from pathlib import Path
from datetime import timedelta


from theo.accounts.db import User, _now, connect
from theo.accounts.site import limit


def record_chat(data_dir: Path, conversation: str, user: User) -> None:
    with connect(data_dir) as db:
        sql = "INSERT OR IGNORE INTO chats VALUES (?,?,?)"
        db.execute(sql, (conversation, user.id, _now().isoformat()))


def forget_chat(data_dir: Path, conversation: str) -> int:
    """Drop the record of whose conversation this was (it is being deleted). Returns how many rows."""
    sql = "DELETE FROM chats WHERE conversation=?"
    with connect(data_dir) as db:
        return db.execute(sql, (conversation,)).rowcount


def chat_users(data_dir: Path) -> dict[str, int]:
    """Claude Code session ID -> the user it belongs to."""
    with connect(data_dir) as db:
        sql = "SELECT conversation, user_id FROM chats"
        return dict(db.execute(sql).fetchall())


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
        sql = """
            SELECT u.id, u.username, u.name, u.role, u.status, u.disabled, u.created, u.last_seen,
                   u.daily_limit,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id AND q.at > ?) AS today,
                   (SELECT count(*) FROM questions q WHERE q.user_id = u.id) AS total
            FROM users u ORDER BY u.id"""
        rows = db.execute(sql, (day,)).fetchall()
    return [dict(r) | {"waiting": r["status"] == "trial" and r["total"] >= trial and not r["disabled"]}
            for r in rows]


def questions_today(data_dir: Path, user: User) -> int:
    return questions_in(data_dir, user, 1)


def _questions_toward_today(data_dir: Path, user: User) -> int:
    """Questions in the last 24 hours since the account was approved (all of them, for an account
    approved from the start)."""
    since = (_now() - timedelta(days=1)).isoformat()
    with connect(data_dir) as db:
        select_users = "SELECT approved_at FROM users WHERE id=?"
        row = db.execute(select_users, (user.id,)).fetchone()
        if row and row["approved_at"] and row["approved_at"] > since:
            since = row["approved_at"]
        select_questions = "SELECT count(*) FROM questions WHERE user_id=? AND at > ?"
        return db.execute(select_questions, (user.id, since)).fetchone()[0]


def questions_in(data_dir: Path, user: User, days: int) -> int:
    """Questions (answers, Go deepers, refreshes) the user asked in the last `days` days."""
    since = _now() - timedelta(days=days)
    with connect(data_dir) as db:
        sql = "SELECT count(*) FROM questions WHERE user_id=? AND at > ?"
        return db.execute(sql, (user.id, since.isoformat())).fetchone()[0]


def use_question(data_dir: Path, user: User, kind: str) -> None:
    """Count one question (an answer, Go deeper or a refresh) against the user's quota."""
    with connect(data_dir) as db:
        sql = "INSERT INTO questions VALUES (?,?,?)"
        db.execute(sql, (user.id, _now().isoformat(), kind))
