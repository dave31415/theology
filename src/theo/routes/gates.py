"""The security gates (theo.chat.guard) for whatever else a reader types that a model will read: a
quick explanation's question, a passage described in the Bible reader, text to shorten, feedback
(read later by an agent working on Theo, one that has tools). A chat's messages go through
Guard.answer instead (theo.routes.chat). Any new route that hands a reader's words to a model
calls this first (tests/test_gatekeeper.py tries the ones that do)."""

from __future__ import annotations

from fastapi import HTTPException, Request

from theo import accounts
from theo.accounts import User
from theo.chat.guard import Guard
from theo.routes.auth import app_db, app_state, client_address


async def screen(request: Request, user: User, *texts: str) -> None:
    """Refuse (403) what is an attack on Theo, once its writer's account has been locked. texts: all
    that was sent, judged together."""
    text = "\n\n".join(t for t in texts if t.strip())
    if not user.id or not text:                          # the local user of `theo serve --no-auth`
        return
    app, state = app_db(request), app_state(request)
    refusal = await Guard(app, state.gate, state.sessions, user, client_address(request), text, [],
                          accounts.is_new(app, user)).screen()
    if refusal:
        raise HTTPException(403, refusal)
