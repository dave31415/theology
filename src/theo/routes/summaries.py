"""The Bible reader's AI summaries of the commentaries on a chapter (theo.scripture.summaries),
quick explanations of verses (theo.scripture.explain) and notes on how a passage was read through
the centuries (theo.scripture.history)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from st.bible import parse
from st import licence
from st.index.database import IndexDb
from st.errors import NotReady
from theo import accounts
from theo.scripture import explain, history, summaries
from theo.accounts import User
from theo.reader.prefs import Prefs
from theo.routes.auth import app_db, app_index_db, app_state, current_user, hidden_for
from theo.state import AppState
from theo.store import AppDb

router = APIRouter(dependencies=[Depends(current_user)])


def _chapter(ref: str) -> tuple[str, int]:
    """'Isaiah 53', 'isa 53:4-6' -> ('Isaiah', 53): a summary is of a whole chapter."""
    try:
        r = parse(ref)[0]
    except (ValueError, IndexError):
        raise HTTPException(400, f"Not a Bible chapter: {ref!r}")
    return r.book, r.ch1


@router.get("/api/summary")
def summary(ref: str, state: AppState = Depends(app_state), app: AppDb = Depends(app_db)):
    """Whether this chapter has a summary: saved (with it), writing, hidden, or none yet."""
    book, chapter = _chapter(ref)
    s = summaries.saved(app, book, chapter)
    if s and s["hidden"]:
        return {"status": "hidden", "book": book, "chapter": chapter}
    if s:
        return {"status": "saved", **s}
    return {"status": "writing" if ("summary", book, chapter) in state.jobs.by_key else "none", "book": book,
            "chapter": chapter}


class Ask(BaseModel):
    ref: str = Field(max_length=100)


@router.post("/api/summary")
async def write(req: Ask, user: User = Depends(current_user), state: AppState = Depends(app_state),
                app: AppDb = Depends(app_db), index_db: IndexDb = Depends(app_index_db)):
    """The chapter's summary as NDJSON: the saved one at once, or one being written as it grows
    (a new one counts against the reader's summaries a day). Leaving doesn't stop it being saved."""
    book, chapter = _chapter(req.ref)
    s = summaries.saved(app, book, chapter)
    if s and s["hidden"]:
        raise HTTPException(403, "The summary of this chapter has been withdrawn.")
    if s:
        events = _once(s)
    else:
        job = state.jobs.by_key.get(("summary", book, chapter))
        if not job:
            per_day = accounts.limit(app, "summaries_per_day")
            if (not user.is_owner and user.id
                    and summaries.written_today(app, state.jobs, user.id) + history.written_today(app, user.id) >= per_day):
                raise HTTPException(429, f"You've asked for {per_day} new summaries today. Ones already "
                                         "written are still there to read; try a new one tomorrow.")
            try:
                job = summaries.start(app, state.jobs, index_db.connect(hidden_for(user)), book, chapter, user.id or None)
            except NotReady as e:
                raise HTTPException(503, str(e))
        events = summaries.follow(job)

    async def stream():
        async for ev in events:
            yield json.dumps(ev) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")


def _passage(ref: str) -> str:
    """The passage a note is kept under: 'john 6:44' -> 'John 6:44'."""
    try:
        return history.passage(parse(ref))
    except ValueError:
        raise HTTPException(400, f"Not a Bible reference: {ref!r}")


@router.get("/api/history-note")
def history_note(ref: str, state: AppState = Depends(app_state), app: AppDb = Depends(app_db)):
    """Whether this passage has a Through the centuries note: saved (with it), writing, hidden, or
    none yet."""
    key = _passage(ref)
    s = history.saved(app, key)
    if s and s["hidden"]:
        return {"status": "hidden", "ref": key}
    if s:
        return {"status": "saved", **s}
    return {"status": "writing" if ("history", key) in state.jobs.by_key else "none", "ref": key}


@router.post("/api/history-note")
async def write_history_note(req: Ask, user: User = Depends(current_user), state: AppState = Depends(app_state),
                             app: AppDb = Depends(app_db), index_db: IndexDb = Depends(app_index_db)):
    """The passage's note as NDJSON, like /api/summary: the saved one at once, or one being written
    as it grows. A new one counts against the reader's summaries a day."""
    key = _passage(req.ref)
    s = history.saved(app, key)
    if s and s["hidden"]:
        raise HTTPException(403, "The note on this passage has been withdrawn.")
    if s:
        events = _once(s)
    else:
        job = state.jobs.by_key.get(("history", key))
        if not job:
            per_day = accounts.limit(app, "summaries_per_day")
            if (not user.is_owner and user.id
                    and summaries.written_today(app, state.jobs, user.id) + history.written_today(app, user.id) >= per_day):
                raise HTTPException(429, f"You've asked for {per_day} new summaries and notes today. Ones already "
                                         "written are still there to read; try a new one tomorrow.")
            try:
                # from what every reader may see: the note is shared with them all
                job = history.start(app, state.jobs, index_db.connect(licence.hidden(owner=False)), key,
                                    user.id or None)
            except NotReady as e:
                raise HTTPException(503, str(e))
        events = summaries.follow(job)

    async def stream():
        async for ev in events:
            yield json.dumps(ev) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")


class Explain(BaseModel):
    ref: str = Field(max_length=100)
    question: str = Field("", max_length=500)
    prefs: Prefs | None = None


@router.post("/api/explain")
async def explain_verses(req: Explain, user: User = Depends(current_user), state: AppState = Depends(app_state),
                         app: AppDb = Depends(app_db), index_db: IndexDb = Depends(app_index_db)):
    """A quick explanation of verses chosen in the reader, as NDJSON (text as it's written, then
    done with the commentaries it drew on). "What do they mean?" is kept and shared; a new one
    counts against the reader's quick explanations a day, not their questions."""
    p = req.prefs or Prefs()
    ref, question = req.ref.strip(), req.question.strip()
    s = None if question else explain.saved(app, ref, p)
    if s:
        events = _once(s)
    else:
        per_day = accounts.limit(app, "explains_per_day")
        if not user.is_owner and user.id and explain.written_today(app, user.id) >= per_day:
            raise HTTPException(429, f"You've had {per_day} quick explanations today. You can still ask Theo "
                                     "in depth, or try again tomorrow.")
        try:
            job = explain.start(app, state.jobs, index_db.connect(hidden_for(user)), ref, question, p, user.id or None)
        except ValueError:
            raise HTTPException(400, f"Not a Bible reference: {ref!r}")
        except NotReady as e:
            raise HTTPException(503, str(e))
        events = summaries.follow(job)

    async def stream():
        async for ev in events:
            yield json.dumps(ev) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")


async def _once(s: dict):
    yield {"type": "text", "text": s["text"]}
    yield {"type": "done", "error": None, "sources": s["sources"]}
