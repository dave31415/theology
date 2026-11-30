"""Theo's HTTP API. The browser only renders; everything it does maps to one of these calls.

  POST /api/sessions                       {"resume"?, "prefs"?} new chat, or continue a saved one
  GET  /api/shelves                        the shelves a reader can favour (theo.prefs)
  GET  /api/bible?ref=&version=            the chapter a reference falls in, for the Bible reader
  GET  /api/bible/books                    book names and abbreviations, for linking references
  GET  /api/commentary?ref=                commentary sections and sermons on a passage
  POST /api/sessions/{id}/messages         {"text"} -> streamed NDJSON events (see theo.agent)
  POST /api/sessions/{id}/interrupt        stop the reply in progress
  POST /api/sessions/{id}/deeper           {"question"} -> a thorough answer, as a follow-up
  POST /api/summarize                      {"text"} -> a terse version of an answer
  POST /api/sessions/{id}/refresh          {"turn", "question"} -> that turn again, without the cache
  GET  /api/node/{node_id}                 a passage for the side panel
  GET  /api/conversations                  saved conversations, newest first
  GET  /api/conversations/{name}           one saved conversation (Markdown)

The built front end (web/dist) is served at /.
"""

from __future__ import annotations

import asyncio
import contextlib
import sqlite3

import anyio
import json
import re

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from st.books import ROOT
from st.index import query as Q
from st.render import node_markdown
from theo import llmproxy, summarize as summarizer
from theo.prefs import SHELVES, Prefs
from theo.agent import Sessions, conversations_dir, resumable, saved_sessions

WEB_DIST = ROOT / "web" / "dist"
CONV_NAME = re.compile(r"^[\w.-]+\.md$")

sessions = Sessions()


async def _reaper():
    while True:
        await asyncio.sleep(300)
        await sessions.reap()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_reaper())
    try:
        yield
    finally:
        task.cancel()
        await sessions.close_all()
        await llmproxy.close()


app = FastAPI(title="Theo", lifespan=lifespan)
app.include_router(llmproxy.router)


class Message(BaseModel):
    text: str


class NewSession(BaseModel):
    resume: str | None = None     # a saved conversation's session ID
    prefs: Prefs | None = None    # answer preferences, applied for the whole chat


class Deeper(BaseModel):
    question: str


class Summarize(BaseModel):
    text: str = Field(max_length=60_000)


class Refresh(BaseModel):
    turn: int
    question: str        # must match that turn, so a stale page can't refresh the wrong one


def _session(sid: str):
    s = sessions.get(sid)
    if not s:
        raise HTTPException(404, "No such chat session (it may have expired). Start a new chat.")
    return s


@app.post("/api/sessions")
async def new_session(req: NewSession | None = None):
    resume = req.resume if req else None
    if resume and not resumable(resume):
        raise HTTPException(404, "That conversation can't be continued (its transcript is missing).")
    return {"id": sessions.new(resume, req.prefs if req else None).id}


@app.get("/api/shelves")
def shelves():
    return [{"id": k, "name": v} for k, v in SHELVES.items()]


@app.post("/api/sessions/{sid}/messages")
async def send(sid: str, msg: Message):
    s = _session(sid)
    if not msg.text.strip():
        raise HTTPException(400, "Empty message")
    if s.busy or s.lock.locked():
        raise HTTPException(409, "Still answering the last question")
    s.busy = True                                # claimed now, so a double submit gets 409
    return _ndjson(s.ask(msg.text), s.interrupt)


def _ndjson(events, on_abort):
    """Stream events as NDJSON; errors become a final 'done' event; on_abort if the browser leaves."""
    async def stream():
        finished = False
        try:
            async for ev in events:
                yield json.dumps(ev) + "\n"
            finished = True
        except Exception as e:                       # report it to the browser, keep the server up
            yield json.dumps({"type": "done", "answer": "", "read": [], "cost_usd": None, "cached": "none",
                              "error": f"{type(e).__name__}: {e}"}) + "\n"
            finished = True
        finally:
            if not finished:                         # browser went away mid-reply
                # The stream is being cancelled; shield the interrupt so it still reaches the agent.
                with anyio.CancelScope(shield=True), contextlib.suppress(Exception):
                    await on_abort()
    return StreamingResponse(stream(), media_type="application/x-ndjson")


DEEPER = ("Go deeper on my question: \"{q}\". Give it a thorough look across the library (use the "
          "research-question skill), building on what you have already read, and write the full answer.")


@app.post("/api/sessions/{sid}/deeper")
async def deeper(sid: str, req: Deeper):
    """The thorough answer to a question already answered, asked as a follow-up in the same chat
    so it builds on what was read. Slower and dearer, so only on request."""
    s = _session(sid)
    if s.busy or s.lock.locked():
        raise HTTPException(409, "Still answering the last question")
    s.busy = True
    return _ndjson(s.ask(DEEPER.format(q=req.question.strip()[:500])), s.interrupt)


@app.post("/api/summarize")
async def summarize(req: Summarize):
    if not req.text.strip():
        raise HTTPException(400, "Nothing to summarize")
    return await summarizer.summarize(req.text)


@app.post("/api/sessions/{sid}/refresh")
async def refresh(sid: str, req: Refresh):
    """Answer turn `turn` again, fresh. A new chat replays the earlier questions (from the cache,
    so quickly and at no cost) and then asks that one without the cache. Later turns are dropped."""
    old = _session(sid)
    if old.resumed:
        raise HTTPException(409, "Answers in a continued conversation can't be refreshed yet.")
    if old.busy or old.lock.locked():
        raise HTTPException(409, "Still answering the last question")
    if not 0 <= req.turn < len(old.questions) or old.questions[req.turn] != req.question:
        raise HTTPException(409, "This chat has changed on the server, so that answer can't be refreshed. "
                                 "Ask the question again in a new chat.")
    questions = old.questions[:req.turn + 1]
    new = sessions.new(prefs=old.prefs)        # the same preferences as the chat it replaces
    new.busy = True
    await sessions.drop(sid)

    async def events():
        yield {"type": "session", "id": new.id}
        for i, q in enumerate(questions[:-1]):
            yield {"type": "activity", "tool": "", "detail": q,
                   "label": f"Restoring the conversation ({i + 1} of {len(questions) - 1})"}
            async for ev in new.ask(q):
                if ev["type"] == "done" and ev.get("error"):
                    raise RuntimeError(f"while restoring the conversation: {ev['error']}")
            if new.interrupted:                  # Stop pressed: don't go on to a fresh, paid answer
                yield {"type": "done", "answer": "", "read": [], "cost_usd": None, "cached": "none",
                       "error": "Stopped before the answer was refreshed."}
                return
            new.busy = True                      # ask() releases it after each turn
        async for ev in new.ask(questions[-1], refresh=True):
            yield ev

    return _ndjson(events(), new.interrupt)


@app.post("/api/sessions/{sid}/interrupt")
async def interrupt(sid: str):
    await _session(sid).interrupt()
    return {"ok": True}


@app.get("/api/bible/books")
def bible_books():
    """Every name and abbreviation st.bible accepts, normalized ("1 cor", "romans"). The client
    links references written with any of them; the server parses on click."""
    from st.bible import _ALIASES, BOOKS, DISPLAY
    full = {k for name, _ in BOOKS for k in (name.lower(), DISPLAY[name].lower())}
    return {"aliases": sorted(_ALIASES), "full": sorted(full)}


@app.get("/api/bible")
def bible(ref: str, version: str = "kjv"):
    """The chapter `ref` starts in, with the verses it names highlighted, and the chapters
    before and after it (across book boundaries) for paging."""
    from st.bible import BOOKS, DISPLAY, VERSIONS, Ref, parse
    if version not in {v for v, *_ in VERSIONS}:
        raise HTTPException(400, f"Unknown version: {version}")
    try:
        refs = parse(ref)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        db = Q.connect()
    except SystemExit as e:
        raise HTTPException(503, str(e))
    first = refs[0]
    book, ch = first.book, first.ch1
    rows = Q.verses(db, Ref(book, ch, None, ch, None), version)
    if not rows:
        raise HTTPException(404, f"{DISPLAY[book]} {ch} isn't in this Bible")
    highlight = sorted({r["verse"] for x in refs for r in Q.verses(db, x, version)
                        if x.v1 is not None and r["chapter"] == ch})
    names = [n for n, _ in BOOKS]
    last = {o: m for o, m in db.execute("SELECT book_ord, MAX(chapter) FROM verses WHERE version=? "
                                        "GROUP BY book_ord", (version,))}
    i = names.index(book)

    def chapter_ref(bi: int, c: int) -> str | None:
        return f"{DISPLAY[names[bi]]} {c}" if 0 <= bi < len(names) and (bi + 1) in last else None
    prev = chapter_ref(i, ch - 1) if ch > 1 else (chapter_ref(i - 1, last.get(i, 0)) if i > 0 else None)
    nxt = chapter_ref(i, ch + 1) if ch < last.get(i + 1, 0) else (chapter_ref(i + 1, 1) if i + 1 < len(names) else None)
    return {"ref": str(refs[0]) if len(refs) == 1 else ref, "book": DISPLAY[book], "chapter": ch,
            "version": version, "verses": [{"n": r["verse"], "text": r["text"]} for r in rows],
            "highlight": highlight, "prev": prev, "next": nxt}


@app.get("/api/commentary")
def commentary(ref: str):
    """The commentary sections and chapters, and sermons, on a passage overlapping `ref`
    (st.index.passages), most specific first within each work."""
    from st.bible import parse
    from st.index import passages
    try:
        refs = parse(ref)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        db = Q.connect()
        rows = passages.on(db, refs)
    except SystemExit as e:
        raise HTTPException(503, str(e))
    except sqlite3.OperationalError:
        return []                                  # an index built before the passages table
    return [{"id": r["node_id"], "kind": r["kind"], "author": r["author"], "work": r["work_title"],
             "span": r["span"], "cite": Q.cite(db, r["node_id"]), "words": Q.get(db, r["node_id"])["total_words"]}
            for r in rows]


@app.get("/api/node/{node_id}")
def node(node_id: str):
    try:
        db = Q.connect()
    except SystemExit as e:
        raise HTTPException(503, str(e))
    try:
        n = Q.get(db, node_id)
    except SystemExit:
        n = None
    if not n:
        raise HTTPException(404, f"No such passage: {node_id}")
    path = [{"id": r["id"], "heading": r["heading"]} for r in Q.ancestors(db, node_id)]
    children = [{"id": c["id"], "heading": c["heading"], "words": c["total_words"]}
                for c in Q.children(db, node_id)]
    return {
        "id": node_id,
        "heading": n["heading"],
        "path": path,
        "cite": Q.cite(db, node_id),
        "source": Q.source_line(db, node_id),
        "words": n["total_words"],
        "markdown": node_markdown(db, node_id, max_words=6000, header=False),
        "children": children,
    }


def _title(path) -> str:
    with path.open(encoding="utf-8") as f:
        first = f.readline().strip()
    return first[2:] if first.startswith("# ") else path.stem


@app.get("/api/conversations")
def conversations():
    d = conversations_dir()
    if not d.exists():
        return []
    files = sorted(d.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    by_name = {name: sid for sid, name in saved_sessions().items()}
    return [{"name": p.name, "title": _title(p), "date": p.name[:10],
             "session": by_name.get(p.name) if by_name.get(p.name) and resumable(by_name[p.name]) else None}
            for p in files]


@app.get("/api/conversations/{name}")
def conversation(name: str):
    path = conversations_dir() / name
    if not CONV_NAME.match(name) or not path.is_file():
        raise HTTPException(404, "No such conversation")
    return {"name": name, "markdown": path.read_text(encoding="utf-8")}


class _HashedAssets(StaticFiles):
    """web/dist/assets: Vite puts a content hash in each name, so they never change."""
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        if r.status_code == 200:
            r.headers["cache-control"] = "public, max-age=31536000, immutable"
        return r


# Everything else (index.html, icons, logos) keeps its name across builds, so the browser must
# re-check it each time (a cheap 304 when unchanged); otherwise it can keep an old index.html
# that points at the previous build's CSS and JS.
REVALIDATE = {"cache-control": "no-cache"}

if WEB_DIST.exists():
    app.mount("/assets", _HashedAssets(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{rest:path}", include_in_schema=False)
    def spa(rest: str):
        if rest.startswith("api/"):
            raise HTTPException(404)
        f = WEB_DIST / rest
        if rest and f.is_file() and WEB_DIST in f.resolve().parents:
            return FileResponse(f, headers=REVALIDATE)
        return FileResponse(WEB_DIST / "index.html", headers=REVALIDATE)
