"""Answer preferences: what a reader can ask of every answer, turned into text appended to the
study prompt for that chat.

The text only adjusts the study rules in study/CLAUDE.md (extra attention to some shelves, the
reader's own notes). Length isn't here: the agent always writes the regular answer, a terse one
is summarized from it (theo.summarize), and a thorough one is asked for per answer ("Go deeper"). It never relaxes them: the weight of sources, "which shelf
leads", and citing every claim still apply. How Sources are displayed is a front-end setting
and never reaches the agent.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from st import catalog

# shelf ID -> how the agent is told the reader favours it (catalog.yaml `shelves:`)
SHELVES = {s.id: s.prompt for s in catalog.shelves()}


class Prefs(BaseModel):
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
