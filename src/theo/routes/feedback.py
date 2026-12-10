"""Feedback from readers: general messages (the Feedback dialog) and notes on one answer (the row
under each answer: helpful or not, and comments). Each is stored in data/app.db (table feedback),
so readers can see what they sent, and appended to a Markdown file for triage in dev mode: improvements/feedback.md here, feedback.md in
the data folder on a server (`deploy/feedback.sh` fetches it)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from theo.paths import IMPROVEMENTS, REPO_DATA
from theo.accounts import User
from theo.routes.auth import app_data_dir, current_user

router = APIRouter(dependencies=[Depends(current_user)])

FEEDBACK_KINDS = {"suggestion": "suggestion", "feature": "feature request", "problem": "something went wrong",
                  "content": "wrong or missing content", "other": "other"}
# How useful an answer was, 1-5 ("up"/"down" were the first, short-lived scale).
RATINGS = {"1": "1/5, not useful", "2": "2/5, a little useful", "3": "3/5, somewhat useful",
           "4": "4/5, useful", "5": "5/5, very useful", "up": "helpful", "down": "not helpful"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, user_id INTEGER, kind TEXT NOT NULL,
  rating TEXT, text TEXT NOT NULL DEFAULT '', question TEXT, answer TEXT, conversation TEXT
);
CREATE INDEX IF NOT EXISTS feedback_user ON feedback(user_id, at);
"""


def feedback_file(data_dir: Path) -> Path:
    """The Markdown copy of what readers send: in the repository's improvements/ when working here;
    in the data folder (the volume) on a server."""
    return IMPROVEMENTS / "feedback.md" if data_dir == REPO_DATA else data_dir / "feedback.md"


def connect(data_dir: Path) -> sqlite3.Connection:
    db_path = data_dir / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    if "done" not in {r[1] for r in db.execute("PRAGMA table_info(feedback)")}:
        db.execute("ALTER TABLE feedback ADD COLUMN done INTEGER NOT NULL DEFAULT 0")   # 2026-12: admin page
    return db


class FeedbackContext(BaseModel):
    question: str = Field(default="", max_length=2000)
    answer: str = Field(default="", max_length=4000)
    conversation: str | None = None


class Feedback(BaseModel):
    kind: str = "suggestion"
    text: str = Field(min_length=1, max_length=4000)
    context: FeedbackContext | None = None


class AnswerFeedback(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(default="", max_length=4000)
    conversation: str | None = Field(default=None, max_length=100)
    rating: str | None = None                      # "1" to "5"
    text: str = Field(default="", max_length=4000)


def _one(t: str) -> str:
    return " ".join(t.split())


def _snippet(t: str) -> str:
    s = _one(t)
    return f"{s[:600]}{'…' if len(s) > 600 else ''}"


def _append(data_dir: Path, heading: str, user: User, lines: list[str]) -> None:
    """Add an entry to the triage file, in the improvement log's entry style."""
    feedback_file(data_dir).parent.mkdir(parents=True, exist_ok=True)
    if not feedback_file(data_dir).exists():
        feedback_file(data_dir).write_text("# Feedback from Theo\n\nSent from the app's Feedback dialog and the row under each "
                                 "answer; triaged in dev mode alongside improvements/log.md.\n", encoding="utf-8")
    entry = [f"\n### {date.today().isoformat()} · {heading} · open", f"**From:** {user.name} ({user.username})", *lines]
    with feedback_file(data_dir).open("a", encoding="utf-8") as f:
        f.write("\n".join(entry) + "\n")


def _store(data_dir: Path, user: User, kind: str, text: str, rating=None, question=None, answer=None,
           conversation=None) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with connect(data_dir) as db:
        cur = db.execute("INSERT INTO feedback (at, user_id, kind, rating, text, question, answer, conversation) "
                         "VALUES (?,?,?,?,?,?,?,?)", (now, user.id, kind, rating, text, question, answer, conversation))
    return {"id": cur.lastrowid, "at": now, "kind": kind, "rating": rating, "text": text, "question": question}


@router.post("/api/feedback")
def feedback(req: Feedback, user: User = Depends(current_user), data_dir: Path = Depends(app_data_dir)):
    """A general message from the Feedback dialog."""
    kind = req.kind if req.kind in FEEDBACK_KINDS else "other"
    c = req.context
    lines = [f"**Feedback:** {_one(req.text)}"]
    if c and (c.question or c.answer):
        lines.append(f"**Question:** {_one(c.question)}")
        if c.answer:
            lines.append(f"**Answer (start):** {_snippet(c.answer)}")
        if c.conversation:
            lines.append(f"**Conversation:** {c.conversation}")
    _append(data_dir, kind, user, lines)
    _store(data_dir, user, kind, _one(req.text), question=(_one(c.question) or None) if c else None,
           answer=(c.answer or None) if c else None, conversation=c.conversation if c else None)
    return {"ok": True}


@router.post("/api/answer-feedback")
def answer_feedback(req: AnswerFeedback, user: User = Depends(current_user), data_dir: Path = Depends(app_data_dir)):
    """A note on one answer: how useful it was (1-5), a comment, or both."""
    rating = req.rating if req.rating in {"1", "2", "3", "4", "5"} else None
    text = _one(req.text)
    if not rating and not text:
        raise HTTPException(400, "Choose how useful it was, or write a comment.")
    lines = [f"**Question:** {_one(req.question)}"]
    if rating:
        lines.append(f"**Rating:** {RATINGS[rating]}")
    if text:
        lines.append(f"**Comment:** {text}")
    if req.answer:
        lines.append(f"**Answer (start):** {_snippet(req.answer)}")
    if req.conversation:
        lines.append(f"**Conversation:** {req.conversation}")
    _append(data_dir, "answer", user, lines)
    return _store(data_dir, user, "answer", text, rating, _one(req.question), req.answer or None, req.conversation)


@router.get("/api/answer-feedback")
def answer_feedback_list(question: str, conversation: str | None = None, user: User = Depends(current_user),
                         data_dir: Path = Depends(app_data_dir)):
    """What this reader has said about one answer (a question in a conversation), oldest first."""
    q = "SELECT id, at, kind, rating, text, question FROM feedback WHERE user_id=? AND kind='answer' AND question=?"
    args: list = [user.id, _one(question)]
    if conversation:
        q += " AND conversation=?"
        args.append(conversation)
    with connect(data_dir) as db:
        return [dict(r) for r in db.execute(q + " ORDER BY at", args)]


def everyone(data_dir: Path, days: int = 365, include_done: bool = True) -> list[dict]:
    """All readers' feedback for the admin page, newest first, with who sent it."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with connect(data_dir) as db:
        rows = db.execute(
            "SELECT f.id, f.at, f.kind, f.rating, f.text, f.question, f.answer, f.conversation, f.done, "
            "u.name, u.username FROM feedback f LEFT JOIN users u ON u.id = f.user_id "
            f"WHERE f.at > ? {'' if include_done else 'AND f.done = 0'} ORDER BY f.at DESC LIMIT 1000",
            (since,)).fetchall()
    return [dict(r) | {"done": bool(r["done"])} for r in rows]


def set_done(data_dir: Path, feedback_id: int, done: bool) -> None:
    with connect(data_dir) as db:
        if not db.execute("UPDATE feedback SET done=? WHERE id=?", (int(done), feedback_id)).rowcount:
            raise HTTPException(404, "No such feedback.")


@router.get("/api/my-feedback")
def my_feedback(user: User = Depends(current_user), data_dir: Path = Depends(app_data_dir)):
    """Everything this reader has sent, newest first."""
    with connect(data_dir) as db:
        return [dict(r) for r in db.execute(
            "SELECT id, at, kind, rating, text, question FROM feedback WHERE user_id=? ORDER BY at DESC LIMIT 500",
            (user.id,))]
