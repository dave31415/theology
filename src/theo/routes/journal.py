"""A reader's own journal (theo.journal): list it, save an entry, delete one or all. Only ever the
signed-in reader's: an entry of someone else's is answered as one that doesn't exist."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from st.bible import BOOKS, DISPLAY
from theo import journal as store
from theo.accounts import User
from theo.routes.auth import current_user, journal_db
from theo.store import JournalDb

router = APIRouter(dependencies=[Depends(current_user)])

BOOK_NAMES = [DISPLAY[name] for name, _ in BOOKS]          # as the Bible reader names them, in order
PRIVATE = {"cache-control": "no-store"}                    # no copy kept by the browser or on the way
EntryId = Path(pattern=r"^[\w-]{16,64}$")


class Passage(BaseModel):
    book: str
    chapter: int = Field(ge=1, le=150)
    first: int | None = Field(default=None, ge=1, le=176)  # None: the whole chapter
    last: int | None = Field(default=None, ge=1, le=176)

    @field_validator("book")
    @classmethod
    def known_book(cls, v: str) -> str:
        if v not in BOOK_NAMES:
            raise ValueError("not a book of the Bible")
        return v

    @model_validator(mode="after")
    def in_order(self) -> Passage:
        if (self.first is None) != (self.last is None) or (self.first and self.last and self.first > self.last):
            raise ValueError("first and last must both be given, in order, or neither")
        return self


class Entry(BaseModel):
    passages: list[Passage] = Field(default_factory=list, max_length=100)
    text: str = Field(min_length=1, max_length=50_000)
    revision: int = Field(ge=0)                            # the one it was edited from; 0: a new entry


@router.get("/api/journal")
def journal(response: Response, user: User = Depends(current_user), db: JournalDb = Depends(journal_db)):
    """All the reader's entries, their own template (null: the standard one), and the books of the
    Bible in order (to sort and find entries by)."""
    response.headers.update(PRIVATE)
    return {"entries": store.entries(db, user.id), "template": store.template(db, user.id), "books": BOOK_NAMES}


class Template(BaseModel):
    text: str | None = Field(max_length=5000)              # None: back to the standard one


# before the routes with an entry's ID, which would take "template" for one
@router.put("/api/journal/template")
def set_template(req: Template, user: User = Depends(current_user), db: JournalDb = Depends(journal_db)):
    if req.text is not None and not req.text.strip():
        raise HTTPException(400, "A template needs some words.")
    store.set_template(db, user.id, req.text)
    return {"ok": True}


@router.put("/api/journal/{entry_id}")
def save(req: Entry, response: Response, entry_id: str = EntryId, user: User = Depends(current_user),
         db: JournalDb = Depends(journal_db)):
    """Save an entry. 409, with the entry as it is now (or null), if it was changed or deleted since."""
    response.headers.update(PRIVATE)
    if not req.text.strip():
        raise HTTPException(400, "An entry needs some words.")
    try:
        return store.save(db, user.id, entry_id, [p.model_dump() for p in req.passages], req.text, req.revision)
    except store.Conflict as e:
        return JSONResponse({"detail": str(e), "current": e.current}, 409, headers=PRIVATE)
    except store.Full as e:
        raise HTTPException(400, str(e))


@router.delete("/api/journal/{entry_id}")
def delete(entry_id: str = EntryId, user: User = Depends(current_user), db: JournalDb = Depends(journal_db)):
    if not store.delete(db, user.id, entry_id):
        raise HTTPException(404, "No such entry.")
    return {"ok": True}


@router.delete("/api/journal")
def delete_all(user: User = Depends(current_user), db: JournalDb = Depends(journal_db)):
    return {"deleted": store.delete_all(db, user.id)}
