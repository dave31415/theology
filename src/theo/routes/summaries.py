"""The Bible reader's AI summaries of the commentaries on a chapter (theo.summaries)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from st.index import query as Q
from st.errors import NotReady
from theo import accounts, summaries
from theo.accounts import User
from theo.routes.auth import current_user, hidden_for

router = APIRouter(dependencies=[Depends(current_user)])


def _chapter(ref: str) -> tuple[str, int]:
    """'Isaiah 53', 'isa 53:4-6' -> ('Isaiah', 53): a summary is of a whole chapter."""
    from st.bible import parse
    try:
        r = parse(ref)[0]
    except (ValueError, IndexError):
        raise HTTPException(400, f"Not a Bible chapter: {ref!r}")
    return r.book, r.ch1


@router.get("/api/summary")
def summary(ref: str):
    """Whether this chapter has a summary: saved (with it), writing, hidden, or none yet."""
    book, chapter = _chapter(ref)
    s = summaries.saved(book, chapter)
    if s and s["hidden"]:
        return {"status": "hidden", "book": book, "chapter": chapter}
    if s:
        return {"status": "saved", **s}
    return {"status": "writing" if (book, chapter) in summaries.jobs else "none", "book": book, "chapter": chapter}


class Ask(BaseModel):
    ref: str = Field(max_length=100)


@router.post("/api/summary")
async def write(req: Ask, user: User = Depends(current_user)):
    """The chapter's summary as NDJSON: the saved one at once, or one being written as it grows
    (a new one counts against the reader's summaries a day). Leaving doesn't stop it being saved."""
    book, chapter = _chapter(req.ref)
    s = summaries.saved(book, chapter)
    if s and s["hidden"]:
        raise HTTPException(403, "The summary of this chapter has been withdrawn.")
    if s:
        events = _once(s)
    else:
        job = summaries.jobs.get((book, chapter))
        if not job:
            per_day = accounts.limit("summaries_per_day")
            if not user.is_owner and user.id and summaries.written_today(user.id) >= per_day:
                raise HTTPException(429, f"You've asked for {per_day} new summaries today. Ones already "
                                         "written are still there to read; try a new one tomorrow.")
            try:
                job = summaries.start(Q.connect(hidden_for(user)), book, chapter, user.id or None)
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
