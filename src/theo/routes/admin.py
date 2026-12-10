"""The owner's admin page: the people who use Theo (approving those who signed up, daily limits,
disabling, password resets) and the sign-up question. Every endpoint is the owner's only."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from theo import accounts, public
from theo.llm import costs
from theo.scripture import summaries
from theo.accounts import AccountError, User
from theo.chat.conversations import conversations_dir, saved_sessions
from theo.routes import feedback as fb
from theo.routes.auth import app_data_dir, app_state, owner_only
from theo.routes.chat import _title
from theo.state import AppState

router = APIRouter(prefix="/api/admin", dependencies=[Depends(owner_only)])


def _titles(data_dir: Path, user_id: int, most: int = 5) -> list[str]:
    """The titles of a person's latest conversations, so the owner can see what they ask."""
    d = conversations_dir()
    if not d.exists():
        return []
    owners = accounts.chat_users(data_dir)
    mine = {name for sid, name in saved_sessions().items() if owners.get(sid) == user_id}
    files = sorted((p for p in d.glob("*.md") if p.name in mine), key=lambda p: p.stat().st_mtime, reverse=True)
    return [_title(p) for p in files[:most]]


@router.get("/now")
def right_now(state: AppState = Depends(app_state), data_dir: Path = Depends(app_data_dir)):
    """Who is using Theo: answers being written, chats open, and accounts active in the last day."""
    return state.sessions.snapshot() | {"recent": accounts.recently_active(data_dir, 24)}


@router.get("/people")
def people(data_dir: Path = Depends(app_data_dir)):
    """Every account: status, questions today and in all, cost over 30 days, last seen. Those
    waiting for approval come with what they have been asking."""
    spent = {u["user_id"]: u["cost"] for u in costs.report(data_dir, 30)["users"]}
    out = []
    for p in accounts.people(data_dir):
        p = p | {"cost_30d": spent.get(p["id"], 0.0), "disabled": bool(p["disabled"]),
                 "default_limit": accounts.daily_limit(data_dir, accounts.User(p["id"], "", "", p["role"]))}
        if p["status"] == "trial":
            p["asked"] = _titles(data_dir, p["id"])
        out.append(p)
    return {"people": out, "trial_questions": accounts.trial_questions(data_dir)}


class Change(BaseModel):
    approved: bool | None = None          # approve, or put back on the trial
    disabled: bool | None = None
    limit: int | None = Field(default=None, ge=0, le=1000)
    default_limit: bool = False           # back to the default daily limit


@router.post("/people/{user_id}")
def change(user_id: int, req: Change, me: User = Depends(owner_only), data_dir: Path = Depends(app_data_dir)):
    if user_id == me.id and (req.disabled or req.approved is False):
        raise HTTPException(400, "You can't disable or demote your own account.")
    try:
        if req.approved is not None:
            accounts.set_status(data_dir, user_id, "approved" if req.approved else "trial")
        if req.disabled is not None:
            accounts.set_disabled(data_dir, accounts.username_of(data_dir, user_id), req.disabled)
        if req.default_limit:
            accounts.set_limit(data_dir, user_id, None)
        elif req.limit is not None:
            accounts.set_limit(data_dir, user_id, req.limit)
    except AccountError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@router.post("/people/{user_id}/password")
def reset_password(user_id: int, data_dir: Path = Depends(app_data_dir)):
    """A new password for someone who forgot theirs (shown once, to pass on); signs them out."""
    password = accounts.new_password()
    try:
        accounts.set_password(data_dir, accounts.username_of(data_dir, user_id), password)
    except AccountError as e:
        raise HTTPException(400, str(e))
    return {"password": password}


@router.get("/events")
def events(days: int = 30, data_dir: Path = Depends(app_data_dir)):
    """Sign-ups and sign-in problems (failed sign-ups with the reason, failed sign-ins, refused
    invitation codes, addresses blocked for too many failures), newest first."""
    return {"days": days, "events": accounts.events(data_dir, max(1, min(days, accounts.EVENT_DAYS)))}


@router.get("/answers")
def answers(days: int = 7, data_dir: Path = Depends(app_data_dir)):
    """How the answers of the last `days` days ended, and those that went wrong: errors, no answer
    written, conversations that weren't saved (theo.llm.costs.problems)."""
    return costs.problems(data_dir, max(1, min(days, 90)))


@router.get("/feedback")
def feedback(days: int = 365, data_dir: Path = Depends(app_data_dir)):
    """Everything readers have sent: Feedback-dialog messages and notes on answers (rating,
    comment, the question and the start of the answer), newest first; done: marked handled."""
    items = fb.everyone(data_dir, max(1, min(days, 3650)))
    return {"items": items, "open": sum(not i["done"] for i in items)}


class Done(BaseModel):
    done: bool


@router.post("/feedback/{feedback_id}")
def feedback_done(feedback_id: int, req: Done, data_dir: Path = Depends(app_data_dir)):
    fb.set_done(data_dir, feedback_id, req.done)
    return {"ok": True}


class Settings(BaseModel):
    limits: dict[str, int] = {}
    site_url: str | None = Field(default=None, max_length=200)


@router.get("/settings")
def settings(data_dir: Path = Depends(app_data_dir)):
    """What the owner may change while Theo runs: the limits, and the site's address."""
    return {"limits": accounts.limits(data_dir), "site_url": accounts.site_url(data_dir)}


@router.put("/settings")
def set_settings(req: Settings, data_dir: Path = Depends(app_data_dir)):
    try:
        accounts.set_limits(data_dir, req.limits)
    except AccountError as e:
        raise HTTPException(400, str(e))
    if req.site_url is not None:
        url = req.site_url.strip().rstrip("/")
        if url and not url.startswith(("http://", "https://")):
            raise HTTPException(400, "The site address starts with https:// (or http://).")
        accounts.set_setting(data_dir, "site_url", url)
    return settings(data_dir)


@router.get("/summaries")
def summaries_list(data_dir: Path = Depends(app_data_dir)):
    """Every AI summary of a chapter's commentaries, newest first, with who asked for it."""
    return {"summaries": summaries.all_saved(data_dir)}


class SummaryChange(BaseModel):
    book: str = Field(max_length=40)
    chapter: int
    hidden: bool | None = None            # withdraw it from readers, or bring it back
    again: bool = False                   # delete it: the next reader to ask has it written again


@router.post("/summaries")
def summary_change(req: SummaryChange, data_dir: Path = Depends(app_data_dir)):
    found = summaries.forget(data_dir, req.book, req.chapter) if req.again else \
        summaries.set_hidden(data_dir, req.book, req.chapter, bool(req.hidden))
    if not found:
        raise HTTPException(404, "No such summary.")
    return {"ok": True}


@router.get("/public")
def public_list(data_dir: Path = Depends(app_data_dir)):
    """Every public link, newest first, with who made it and how often it was opened."""
    return {"pages": public.everyone(data_dir)}


class Featured(BaseModel):
    on: bool


@router.put("/public/{key}/featured")
def public_featured(key: str, req: Featured, data_dir: Path = Depends(app_data_dir)):
    """Show a public page among the front page's examples, or stop showing it."""
    if not public.set_featured(data_dir, key, req.on):
        raise HTTPException(404, "No such public link.")
    return {"ok": True}


class Signup(BaseModel):
    question: str = Field(max_length=200)
    answer: str = Field(max_length=200)   # empty: sign-up is closed


@router.get("/signup")
def signup_settings(data_dir: Path = Depends(app_data_dir)):
    question, answer = accounts.signup_question(data_dir)
    return {"question": question, "answer": answer, "open": bool(answer)}


@router.put("/signup")
def set_signup(req: Signup, data_dir: Path = Depends(app_data_dir)):
    accounts.set_setting(data_dir, "signup_question", " ".join(req.question.split()) or accounts.DEFAULT_QUESTION)
    accounts.set_setting(data_dir, "signup_answer", " ".join(req.answer.split()))
    return signup_settings(data_dir)
