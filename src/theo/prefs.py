"""Answer preferences: what a reader can ask of every answer, turned into text appended to the
study prompt for that chat.

The text only adjusts the study rules in study/CLAUDE.md (length, extra attention to some
shelves, the reader's own notes). It never relaxes them: the weight of sources, "which shelf
leads", and citing every claim still apply. How Sources are displayed is a front-end setting
and never reaches the agent.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

SHELVES = {
    "standards": "the standards (confessions, catechisms, church order)",
    "theology": "the systematic theologies and monographs",
    "commentaries": "the commentaries",
    "reference": "the reference works",
    "apologetics": "apologetics",
    "history": "church history",
    "practical": "practical divinity",
    "ministry": "ministry",
    "sermons": "the sermons (Spurgeon)",
}

LENGTH = {
    "terse": ("**Answer length: terse. This replaces rule 8's \"1–3 paragraphs\".** Give one "
              "paragraph of at most about 80 words, citing only the one or two key sources. "
              "Don't add further paragraphs on other authors; if more would really help, end "
              "with one short line offering it. Still end with the Sources list."),
    "regular": "",                      # rule 8 of study/CLAUDE.md as it stands
    "extended": ("**Answer length: extended.** The reader prefers thorough answers: treat each "
                 "question as a request for detail and use the research-question skill, unless "
                 "it is a simple follow-up or a clarification."),
}


class Prefs(BaseModel):
    length: Literal["terse", "regular", "extended"] = "regular"
    shelves: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=600)

    @field_validator("shelves")
    @classmethod
    def known_shelves(cls, v: list[str]) -> list[str]:
        out = [s for s in dict.fromkeys(v) if s in SHELVES]
        return out


def prompt_addition(p: Prefs | None) -> str:
    """The text appended to the system prompt for a chat, or "" when nothing is set."""
    if p is None:
        return ""
    parts = []
    if LENGTH[p.length]:
        parts.append(LENGTH[p.length])
    if p.shelves:
        names = "; ".join(SHELVES[s] for s in p.shelves)
        parts.append(f"**Shelves the reader wants more of:** {names}. When they bear on the "
                     "question, search them as well and draw on them where they help. This adds "
                     "to the \"Which shelf leads\" table and the weight of sources; it doesn't "
                     "replace them.")
    notes = " ".join(p.notes.split())
    if notes:
        parts.append("**The reader's own notes on how to answer** (follow them unless they conflict "
                     f"with the rules above): {notes}")
    if not parts:
        return ""
    return "# The reader's preferences\n\n" + "\n\n".join(parts)
