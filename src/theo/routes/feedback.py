"""Feedback from readers, appended to improvements/feedback.md for triage in dev mode."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from st.paths import ROOT

router = APIRouter()

FEEDBACK_KINDS = {"suggestion": "suggestion", "feature": "feature request", "problem": "something went wrong",
                  "content": "wrong or missing content", "other": "other"}
FEEDBACK_FILE = ROOT / "improvements" / "feedback.md"


class FeedbackContext(BaseModel):
    question: str = Field(default="", max_length=2000)
    answer: str = Field(default="", max_length=4000)
    conversation: str | None = None


class Feedback(BaseModel):
    kind: str = "suggestion"
    text: str = Field(min_length=1, max_length=4000)
    context: FeedbackContext | None = None


@router.post("/api/feedback")
def feedback(req: Feedback):
    """Append the reader's feedback to improvements/feedback.md, in the improvement log's entry
    style, for triage in dev mode."""
    from datetime import date
    kind = req.kind if req.kind in FEEDBACK_KINDS else "other"
    one = lambda t: " ".join(t.split())
    entry = [f"\n### {date.today().isoformat()} · {kind} · open", f"**Feedback:** {one(req.text)}"]
    c = req.context
    if c and (c.question or c.answer):
        entry.append(f"**Question:** {one(c.question)}")
        if c.answer:
            snippet = one(c.answer)
            entry.append(f"**Answer (start):** {snippet[:600]}{'…' if len(snippet) > 600 else ''}")
        if c.conversation:
            entry.append(f"**Conversation:** {c.conversation}")
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not FEEDBACK_FILE.exists():
        FEEDBACK_FILE.write_text("# Feedback from Theo\n\nSent from the app's Feedback dialog; triaged in dev mode "
                                 "alongside improvements/log.md.\n", encoding="utf-8")
    with FEEDBACK_FILE.open("a", encoding="utf-8") as f:
        f.write("\n".join(entry) + "\n")
    return {"ok": True}
