"""Signing in: login and logout, signing up, accepting an invitation, who is signed in, and (for
the owner) making invitations. Every other endpoint requires a signed-in user (current_user)."""

from __future__ import annotations

import os
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from theo import accounts
from theo.accounts import AccountError, User

router = APIRouter()
COOKIE = "theo_login"
LOCAL_OWNER = User(0, "local", "Local", "owner")
_failures: dict[str, list[float]] = defaultdict(list)     # client address -> recent failed logins
MAX_FAILURES, WINDOW = 10, 15 * 60


def auth_off() -> bool:
    """`theo serve --no-auth` (THEO_AUTH=off): one local user, the owner, no sign-in."""
    return os.environ.get("THEO_AUTH", "on") == "off"


def current_user(request: Request) -> User:
    if auth_off():
        return LOCAL_OWNER
    user = accounts.user_for(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


def hidden_for(user: User) -> frozenset[str]:
    """The works this user doesn't see (st.licence)."""
    from st import licence
    return frozenset(licence.hidden(user.is_owner))


def owner_only(user: User = Depends(current_user)) -> User:
    if not user.is_owner:
        raise HTTPException(403, "Only the owner can do that.")
    return user


def _me(user: User) -> dict:
    me = {"username": user.username, "name": user.name, "role": user.role,
          "quota": accounts.allowance(user), "auth": not auth_off()}
    if user.is_owner and not auth_off():
        me["waiting"] = sum(p["waiting"] for p in accounts.people())    # for the Admin button
    # answer settings: the account's, or None (then adopt_browser: take the browser's, once)
    me["prefs"] = accounts.prefs(user.id)
    if me["prefs"] is None:
        me["adopt_browser"] = accounts.adopts_browser_prefs(user.id)
    return me


def _sign_in(response: Response, request: Request, user: User) -> dict:
    response.set_cookie(COOKIE, accounts.login(user), max_age=accounts.LOGIN_DAYS * 86400, httponly=True,
                        samesite="lax", secure=request.url.scheme == "https", path="/")
    return _me(user)


class Prefs(BaseModel):
    answer: dict
    profile: dict


@router.put("/api/prefs")
def save_prefs(req: Prefs, user: User = Depends(current_user)):
    """The reader's answer settings (Settings › Answers and About you), kept with the account."""
    try:
        accounts.set_prefs(user.id, req.model_dump())
    except AccountError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


class Login(BaseModel):
    username: str = Field(max_length=200)
    password: str = Field(max_length=500)


class Accept(BaseModel):
    username: str = Field(max_length=200)
    name: str = Field(max_length=200)
    password: str = Field(max_length=500)


class SignUp(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field(max_length=200)
    password: str = Field(max_length=500)
    answer: str = Field(max_length=200)


class NewInvite(BaseModel):
    note: str = Field(default="", max_length=200)      # who it's for, to recognise it later
    role: str = "friend"


@router.get("/api/me")
def me(request: Request, response: Response, user: User = Depends(current_user)):
    token = request.cookies.get(COOKIE)
    if token:                          # renew the cookie too, as user_for renewed the login
        response.set_cookie(COOKIE, token, max_age=accounts.LOGIN_DAYS * 86400, httponly=True,
                            samesite="lax", secure=request.url.scheme == "https", path="/")
    return _me(user)


def _client(request: Request) -> str:
    return request.client.host if request.client else "?"


def _check_attempts(request: Request, who: str = "") -> None:
    """Refuse after MAX_FAILURES failed sign-ins, sign-ups or invitation codes from one address in
    WINDOW (and log the first refusal of each run, for the admin page)."""
    address = _client(request)
    _failures[address] = [t for t in _failures[address] if t > time.time() - WINDOW]
    if len(_failures[address]) >= MAX_FAILURES:
        if len(_failures[address]) == MAX_FAILURES:
            accounts.record_event("blocked", address, who, f"{MAX_FAILURES} failures in {WINDOW // 60} minutes")
            _failures[address].append(time.time())       # log a block once, not each refused try
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")


def _failed(request: Request) -> None:
    _failures[_client(request)].append(time.time())


@router.post("/api/login")
def login(req: Login, request: Request, response: Response):
    _check_attempts(request, req.username)
    user = accounts.authenticate(req.username, req.password)
    if not user:
        _failed(request)
        known = any(p["username"].lower() == req.username.strip().lower() for p in accounts.people())
        accounts.record_event("login_failed", _client(request), req.username,
                              "wrong password" if known else "no such account")
        raise HTTPException(401, "That username and password don't match.")
    _failures.pop(_client(request), None)
    return _sign_in(response, request, user)


@router.post("/api/logout")
def logout(request: Request, response: Response):
    accounts.logout(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/api/signup")
def signup_open():
    """Whether anyone may sign up, and the question they must answer (not the answer)."""
    question, answer = accounts.signup_question()
    return {"open": bool(answer), "question": question, "trial": accounts.trial_questions()}


@router.post("/api/signup")
def sign_up(req: SignUp, request: Request, response: Response):
    who = f"{' '.join(req.name.split())} <{req.email.strip()}>"
    _check_attempts(request, who)
    try:
        user = accounts.sign_up(req.email, req.name, req.password, req.answer)
    except AccountError as e:
        msg = str(e)
        wrong = "isn't the answer" in msg
        if wrong:
            _failed(request)                  # guesses at the answer count like failed sign-ins
        reason = (f"wrong answer: \u201c{req.answer.strip()[:80]}\u201d" if wrong
                  else "sign-up closed" if "isn't open" in msg
                  else "email already has an account" if "already" in msg
                  else msg)
        accounts.record_event("signup_failed", _client(request), who, reason)
        raise HTTPException(400, msg)
    accounts.record_event("signup", _client(request), who)
    return _sign_in(response, request, user)


@router.get("/api/invitations/{token}")
def invitation(token: str, request: Request):
    _check_attempts(request)
    if not accounts.invitation(token):
        _failed(request)
        accounts.record_event("invite_failed", _client(request), "", "expired, used or unknown code")
        raise HTTPException(404, "This invitation has expired or has already been used.")
    return {"ok": True}


@router.post("/api/invitations/{token}")
def accept(token: str, req: Accept, request: Request, response: Response):
    _check_attempts(request)
    if not accounts.invitation(token):
        _failed(request)
        raise HTTPException(400, "This invitation has expired or has already been used.")
    try:
        user = accounts.accept(token, req.username, req.name, req.password)
    except AccountError as e:
        raise HTTPException(400, str(e))
    return _sign_in(response, request, user)


@router.post("/api/invitations")
def new_invitation(req: NewInvite, request: Request, _: User = Depends(owner_only)):
    try:
        token = accounts.invite(req.role, req.note)
    except AccountError as e:
        raise HTTPException(400, str(e))
    # the browser builds the link from its own address (path); link is for anything else
    base = accounts.site_url() or str(request.base_url).rstrip("/")
    friend = User(-1, "", "", req.role)
    return {"link": f"{base}/join/{token}", "path": f"/join/{token}", "days": accounts.INVITE_DAYS,
            "daily_questions": accounts.daily_limit(friend)}


@router.get("/api/admin/costs")
def admin_costs(days: int = 7, _: User = Depends(owner_only)):
    """The owner's Usage dialog: API cost by user, purpose, model and day (theo.costs)."""
    from theo import costs
    return costs.report(max(1, min(days, 365)))


@router.get("/api/costs")
def my_costs(days: int = 30, user: User = Depends(current_user)):
    """A reader's own usage: what their questions cost (the owner pays), and today's quota."""
    from theo import costs
    r = costs.report(max(1, min(days, 365)), user_id=user.id)
    mine = r["users"][0] if r["users"] else {"cost": 0.0, "calls": 0}
    return {"days": r["days"], "cost": mine["cost"], "questions": accounts.questions_in(user, r["days"]),
            "kinds": [{"label": k["label"], "cost": k["cost"]} for k in r["kinds"]],
            "daily": [{"day": d["day"], "cost": d["cost"]} for d in r["daily"]],
            "quota": accounts.allowance(user)}


@router.get("/api/typical-times")
def typical_times(_: User = Depends(current_user)):
    """How long answers usually take, so the page can tell readers what to expect."""
    from theo import costs
    return costs.typical_times()


@router.get("/api/admin/now")
def right_now(_: User = Depends(owner_only)):
    """Who is using Theo: answers being written, chats open, and accounts active in the last day."""
    from theo.routes.chat import sessions
    return sessions.snapshot() | {"recent": accounts.recently_active(24)}
