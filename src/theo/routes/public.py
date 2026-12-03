"""Public links (theo.public): making one from an answer, unpublishing it, and the public page."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from theo import accounts, public
from theo.accounts import User
from theo.routes.auth import current_user

router = APIRouter()


class Share(BaseModel):
    turn: int                                  # the answer's index in the chat (as for Refresh)
    question: str = Field(max_length=5000)     # must match that turn, so a stale page can't publish another


def _site(request: Request) -> str:
    return accounts.site_url() or str(request.base_url).rstrip("/")


@router.post("/api/sessions/{sid}/public")
def share(sid: str, req: Share, request: Request, user: User = Depends(current_user)):
    """Publish one of this chat's answers: the question and answer as the server recorded them."""
    from theo.routes.chat import _session
    s = _session(sid, user)
    a = s.answers.get(req.turn)
    if not a or a["question"] != req.question:
        raise HTTPException(409, "This answer can't be published any more (Theo was restarted since it "
                                 "was written). Ask the question again to publish it.")
    key = public.publish(a["question"], a["answer"], user.id or None, s.conversation)
    path = f"/pub/{key}"
    return {"key": key, "path": path, "url": _site(request) + path}


@router.delete("/api/public/{key}")
def unpublish(key: str, user: User = Depends(current_user)):
    """Take a public page down: its maker's, or any of them for the owner."""
    p = public.get(key)
    if not p or not (user.is_owner or (user.id and p["user_id"] == user.id)):
        raise HTTPException(404, "No such public link.")
    public.unpublish(key)
    return {"ok": True}


NOT_FOUND = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Not found · Theo</title></head>
<body style="font: 18px/1.6 Georgia, serif; max-width: 40rem; margin: 3rem auto; padding: 0 1.25rem">
<p>This page isn't here: the link may be mistyped, or it was taken down.</p><p><a href="/">Visit Theo</a></p>
</body></html>"""


@router.get("/pub/{key}", include_in_schema=False)
def page(key: str, request: Request):
    """The public page: no sign-in. Rendered from the snapshot, so it never changes."""
    p = public.get(key, count=True)
    if not p:
        return HTMLResponse(NOT_FOUND, status_code=404, headers={"X-Robots-Tag": "noindex"})
    return HTMLResponse(public.page(p, _site(request)),
                        headers={"X-Robots-Tag": "noindex", "Cache-Control": "public, max-age=300"})
