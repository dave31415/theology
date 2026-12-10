"""The Bible reader's AI summaries of the commentaries on a chapter (theo.scripture.summaries)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from st.bible import parse
from st.errors import NotReady
from st.index import query as Q
from theo import accounts
from theo.scripture import explain, summaries
from theo.accounts import User
from theo.reader.prefs import Prefs
from theo.routes.auth import app_data_dir, app_index_db, app_state, current_user, hidden_for
from theo.state import AppState

router = APIRouter(dependencies=[Depends(current_user)])


def _chapter(ref: str) -> tuple[str, int]:
    """'Isaiah 53', 'isa 53:4-6' -> ('Isaiah', 53): a summary is of a whole chapter."""
    try:
        r = parse(ref)[0]
    except (ValueError, IndexError):
        raise HTTPException(400, f"Not a Bible chapter: {ref!r}")
    return r.book, r.ch1


@router.get("/api/summary")
def summary(ref: str, state: AppState = Depends(app_state), data_dir: Path = Depends(app_data_dir)):
    """Whether this chapter has a summary: saved (with it), writing, hidden, or none yet."""
    book, chapter = _chapter(ref)
    s = summaries.saved(data_dir, book, chapter)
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
                data_dir: Path = Depends(app_data_dir), index_db: Path = Depends(app_index_db)):
    """The chapter's summary as NDJSON: the saved one at once, or one being written as it grows
    (a new one counts against the reader's summaries a day). Leaving doesn't stop it being saved."""
    book, chapter = _chapter(req.ref)
    s = summaries.saved(data_dir, book, chapter)
    if s and s["hidden"]:
        raise HTTPException(403, "The summary of this chapter has been withdrawn.")
    if s:
        events = _once(s)
    else:
        job = state.jobs.by_key.get(("summary", book, chapter))
        if not job:
            per_day = accounts.limit(data_dir, "summaries_per_day")
            if not user.is_owner and user.id and summaries.written_today(data_dir, state.jobs, user.id) >= per_day:
                raise HTTPException(429, f"You've asked for {per_day} new summaries today. Ones already "
                                         "written are still there to read; try a new one tomorrow.")
            try:
                job = summaries.start(data_dir, state.jobs, Q.connect(index_db, hidden_for(user)), book, chapter, user.id or None)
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
                         data_dir: Path = Depends(app_data_dir), index_db: Path = Depends(app_index_db)):
    """A quick explanation of verses chosen in the reader, as NDJSON (text as it's written, then
    done with the commentaries it drew on). "What do they mean?" is kept and shared; a new one
    counts against the reader's quick explanations a day, not their questions."""
    p = req.prefs or Prefs()
    ref, question = req.ref.strip(), req.question.strip()
    s = None if question else explain.saved(data_dir, ref, p)
    if s:
        events = _once(s)
    else:
        per_day = accounts.limit(data_dir, "explains_per_day")
        if not user.is_owner and user.id and explain.written_today(data_dir, user.id) >= per_day:
            raise HTTPException(429, f"You've had {per_day} quick explanations today. You can still ask Theo "
                                     "in depth, or try again tomorrow.")
        try:
            job = explain.start(data_dir, state.jobs, Q.connect(index_db, hidden_for(user)), ref, question, p, user.id or None)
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
