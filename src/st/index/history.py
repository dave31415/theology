"""Interpretation through the centuries: how the library's writers read a passage, era by era
(`st history`, /api/history, the Bible reader's "Through the centuries").

Three kinds of item, from two indexes:

  on      a commentary section on the passage (st.index.passages)
  sermon  a sermon on the text (st.index.passages)
  cites   a section that cites a verse of it in its text (st.index.citations, kind text), with
          the sentence that cites it. The standards' proof texts are left out: they are the
          reader's "In the standards".

Each is put in an era by its work's year (works.year: when it was written or first published),
unless catalog.yaml's `era` says otherwise (a later collection of an older author, the
translator's notes, a volume of the Fathers that runs into the Middle Ages).

The *cites* are ranked by focus: the share of the section's references that are to the passage
(a reference to a longer passage counted by the share of its verses in this one),
plus QUOTE_BONUS if the section quotes it (its words, in the wording of the KJV, the ASV or the
BSB, within QUOTE_REACH characters of a reference, or of a footnote's marker when the reference is
in the footnote). A section that lists the verse among forty others says much less about
it than one built round it; those under MIN_FOCUS are left out.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from st import bible, catalog
from st.bible import Ref
from st.cite import cite
from st.index import citations, passages
from st.index import query as Q


@dataclass(frozen=True)
class Era:
    id: str
    name: str
    years: str           # as shown: 'to 600', '600–1500'
    until: int | None    # the first year after it (None: to the present)


ERAS = [
    Era("early", "Early church", "to 600", 600),
    Era("medieval", "Medieval", "600–1500", 1500),
    Era("reformation", "Reformation", "1500–1600", 1600),
    Era("puritan", "Puritan and Reformed orthodox", "1600–1750", 1750),
    Era("eighteenth", "Eighteenth and nineteenth centuries", "1750–1900", 1900),
    Era("modern", "Twentieth century and later", "1900–", None),
]
ERA_IDS = {e.id for e in ERAS}
NONE = "none"                       # catalog.yaml's era for a work left out (its references aren't its author's)

SKIP_SHELVES = ("reference",)       # the Bible dictionaries list verses; they don't read them
MIN_FOCUS = 0.05
QUOTE_BONUS = 0.15
QUOTE_REACH = 200
QUOTE_VERSIONS = ("kjv", "asv", "bsb")   # the wordings looked for: the old authors', and modern ones like Grudem's
QUOTE_WORDS = 5                     # words of the verse in a row that make a quotation
CITES_SHOWN = 5                     # cites shown per era at first (the rest: "N more")
CITES_KEPT = 30                     # cites listed per era at most


def era_by_year(year: int | None) -> str | None:
    """The era a year falls in: 600 is medieval, 1500 the Reformation, 1750 the 18th century."""
    if year is None:
        return None
    for e in ERAS:
        if e.until is None or year < e.until:
            return e.id
    return None


def era_of(work_id: str, year: int | None, node_id: str = "") -> str | None:
    """The era of a work's node: catalog.yaml's `era` if it has one (for the whole work, or for
    the part the node is in), else by the work's year. None: left out."""
    entry = catalog.entries().get(work_id)
    era = entry.era if entry else None
    if isinstance(era, dict):
        part = max((p for p in era if node_id == p or node_id.startswith(p + ".")), key=len, default=None)
        era = era[part] if part else None
    if era == NONE:
        return None
    return era or era_by_year(year)


def check_catalog() -> list[str]:
    """What is wrong with the eras in catalog.yaml (an unknown ID)."""
    out = []
    for wid, e in catalog.entries().items():
        values = e.era.values() if isinstance(e.era, dict) else [e.era] if e.era else []
        out += [f"{wid}: unknown era {v!r}" for v in values if v not in ERA_IDS | {NONE}]
    return out


# ---- Focus --------------------------------------------------------------------------------------

def _words(s: str) -> list[str]:
    return re.findall(r"[a-z]+", s.lower().replace("’", "'").replace("'", ""))


def _grams(verse: str) -> set[tuple[str, ...]]:
    w = _words(verse)
    n = min(QUOTE_WORDS, len(w))
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)} if n >= 2 else set()


def quoting(text: str, positions: list[int], grams: set[tuple[str, ...]]) -> int | None:
    """The first position (of `positions`) whose reference has the verse's words beside it: a run
    of QUOTE_WORDS words of one of the verses (`grams`, _grams of each) within QUOTE_REACH
    characters. None if none has."""
    sizes = {len(g) for g in grams}
    for pos in positions:
        w = _words(text[max(0, pos - QUOTE_REACH):pos + QUOTE_REACH])
        for n in sizes:
            if any(tuple(w[i:i + n]) in grams for i in range(len(w) - n + 1)):
                return pos
    return None


def focus(weight: float, node_refs: int, quotes: bool) -> float:
    """How much a section is about the passage: the share of its references that are to it (weight
    of node_refs: a reference to a longer passage counts by the share of its verses in this one),
    plus QUOTE_BONUS if it quotes it."""
    return round(weight / max(node_refs, weight, 1) + (QUOTE_BONUS if quotes else 0.0), 3)


def who(db: sqlite3.Connection, work_id: str, node_id: str, author: str | None) -> str:
    """Whose reading an item is, in a word or two: 'Augustine', 'Calvin', 'JFB', 'Irenæus' (a
    volume of the Fathers: its part's author), 'Dort' (a standard: its abbreviation)."""
    e = catalog.entries().get(work_id)
    name = (e.cite.get("name") if e else None) or ""
    if e and e.category == "fathers" and re.search(r"\(eds?\.\)| and ", author or ""):   # a volume of several
        top = Q.node(db, ".".join(node_id.split(".")[:2]))
        head = (top["heading"] or "").split(":")[0].strip() if top else ""
        if head and len(head) <= 30 and not head.lower().startswith(("the ", "a ", "an ")):
            return head
    if e and (e.category or "").startswith("standards/"):
        return e.cite.get("abbr") or e.title or work_id
    if name:
        return name
    if author:
        if author.startswith("Robert Jamieson"):
            return "JFB"
        return author.split(" of ")[0].split()[-1] if " of " in author else author.split()[-1]
    return e.title if e and e.title else work_id


# ---- The listing --------------------------------------------------------------------------------

def _inside(node_id: str, ids: set[str]) -> bool:
    parts = node_id.split(".")
    return any(".".join(parts[:i]) in ids for i in range(1, len(parts) + 1))


_OPEN, _CLOSE = "\ue000", "\ue001"      # around the reference while the excerpt is cut


def _excerpt(text: str, pos: int) -> dict:
    """The sentence around the reference at `pos` (citations.excerpt), and where the reference is
    in it: {excerpt, mark: [start, end] or None}."""
    lo = max(0, pos - 80)
    end = next((e + lo for s, e, _ in bible.find_refs(text[lo:pos + 80]) if s + lo == pos), None)
    if end is None:
        return {"excerpt": citations.excerpt(text, pos), "mark": None}
    cut = citations.excerpt(text[:pos] + _OPEN + text[pos:end] + _CLOSE + text[end:], pos)
    a, b = cut.find(_OPEN), cut.find(_CLOSE)
    plain = cut.replace(_OPEN, "").replace(_CLOSE, "")
    return {"excerpt": plain, "mark": [a, b - 1] if 0 <= a < b else None}


def _on(db: sqlite3.Connection, refs: list[Ref]) -> tuple[dict[str, list[dict]], set[str]]:
    """The commentary and sermons on the passage, by era (the commentary first), and every node on
    it (in an era or not)."""
    on: dict[str, list[dict]] = {}
    ids: set[str] = set()
    for r in passages.on(db, refs, ("commentary", "sermon")):
        era = era_of(r["work_id"], r["year"], r["node_id"])
        ids.add(r["node_id"])
        if era is None:
            continue
        item = {"kind": "on" if r["kind"] == "commentary" else "sermon", "node_id": r["node_id"],
                "work_id": r["work_id"], "author": r["author"] or "",
                "name": who(db, r["work_id"], r["node_id"], r["author"]), "work": r["work_title"], "year": r["year"],
                "cite": cite(db, r["node_id"]), "span": r["span"]}
        if r["kind"] == "sermon":
            n = Q.node(db, r["node_id"])
            item["title"] = (n["title"] or n["heading"]) if n else ""
        on.setdefault(era, []).append(item)
    return {e: sorted(items, key=lambda i: i["kind"] == "sermon") for e, items in on.items()}, ids   # stable


def _cites(db: sqlite3.Connection, refs: list[Ref], on_ids: set[str], min_focus: float
           ) -> dict[str, list[tuple[float, int | None, dict]]]:
    """The sections citing the passage, by era, as (focus, where it quotes it or None, the
    citations.citing record), unranked: those under min_focus, and those within a section on the
    passage (its comment is listed), left out."""
    grams: set[tuple[str, ...]] = set()
    for ref in refs:
        for version in QUOTE_VERSIONS:
            for v in Q.verses(db, ref, version):
                grams |= _grams(v["text"])
    cites: dict[str, list[tuple[float, int | None, dict]]] = {}
    for c in citations.citing(db, refs, SKIP_SHELVES):
        era = era_of(c["work_id"], c["year"], c["node_id"])
        if era is None or _inside(c["node_id"], on_ids):
            continue
        at = quoting(c["text"], c["positions"], grams)
        f = focus(c["weight"], c["node_refs"], at is not None)
        if f >= min_focus:
            cites.setdefault(era, []).append((f, at, c))
    return cites


def through_the_centuries(db: sqlite3.Connection, refs: list[Ref], min_focus: float = MIN_FOCUS,
                          most: int = CITES_KEPT) -> list[dict]:
    """How the library reads a passage, by era: [{id, name, years, items, more}], in order,
    leaving out eras with nothing. Within an era the commentary *on* it first, then sermons, then
    the places that cite it, most focused first: at most `most` of them, and `more` says how many
    others there are. Works hidden from the reader (the connection's) are left out, as are the
    standards' proof texts (kind proof).

    Each item: kind ('on', 'sermon', 'cites'), node_id, work_id, author, name (whose reading it is,
    in a word or two: who()), work (title), year, cite.
    on and sermon: span (the passage it is on); sermon: title. cites: refs (the verses it cites),
    excerpt (the sentence around the reference, the quoting one if any), mark ([start, end] of the
    reference in the excerpt, or None where it is in a footnote), pos (where that
    reference is in the node's text), focus, quotes, hits and node_refs (its references to the
    passage, and in all)."""
    on, on_ids = _on(db, refs)
    cites = _cites(db, refs, on_ids, min_focus)
    out = []
    for e in ERAS:
        ranked = sorted(cites.get(e.id, []), key=lambda x: (-x[0], x[2]["year"] or 0))
        items = on.get(e.id, []) + [{
            "kind": "cites", "node_id": c["node_id"], "work_id": c["work_id"], "author": c["author"] or "",
            "name": who(db, c["work_id"], c["node_id"], c["author"]), "work": c["work"], "year": c["year"], "cite": cite(db, c["node_id"]), "refs": c["refs"],
            **_excerpt(c["text"], at if at is not None else c["positions"][0]),
            "pos": at if at is not None else c["positions"][0], "focus": f, "quotes": at is not None, "hits": c["hits"], "node_refs": c["node_refs"]}
            for f, at, c in ranked[:most]]
        if items or ranked:
            out.append({"id": e.id, "name": e.name, "years": e.years, "items": items,
                        "more": max(0, len(ranked) - most)})
    return out
