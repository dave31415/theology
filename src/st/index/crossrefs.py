"""Cross-references: the passages most often linked to a verse, for `st xref` and the Bible reader.

The data is OpenBible.info's (CC BY 4.0; texts/crossrefs/): about 345,000 links from a verse to a
verse or passage, mostly from the Treasury of Scripture Knowledge, each with readers' votes for or
against it. A link voted below zero is one readers judged wrong, and is left out.

The data lists most links one way only (a quarter of them both ways), so the other way round is
added here, marked `reverse`, and ranked a little lower (REVERSE_WEIGHT): Revelation 19:13 lists
John 1:1, and John 1:1 then lists Revelation 19:13 too. A link to a passage of at most
REVERSE_MOST verses is reversed from each of its verses, with an equal share of its votes (1 John
1:9 -> Psalm 51:2–5 has 77 votes; Psalm 51:5 -> 1 John 1:9 gets 19); a longer one isn't reversed
(a verse in the middle of Proverbs 8:1–36 isn't itself a cross-reference to Genesis 1:1).

data/crossrefs.yaml corrects the data: `drop:` pairs that are wrong (both ways), `add:` pairs
that are missing.

`of` lists the links of one or more verses, merged: the votes of a passage linked from two of them
are added up, and a passage within the verses themselves is left out. Each is marked where a
footnote of the Westminster Standards gives both as proof texts (st.index.citations).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml

from st.bible import BOOKS, Ref, parse
from st.cite import cite
from st.index import citations, schema
from st.index import query as Q
from st.paths import ROOT
from st.versification import VERSES

FILE = ROOT / "data" / "crossrefs.yaml"
DATA = "OpenBible_Cross-References.tsv"           # in texts/crossrefs/
CREDIT = "Cross-references from OpenBible.info"
REVERSE_WEIGHT = 0.8     # a reversed link ranks as if it had this share of its votes
REVERSE_MOST = 12        # the longest passage whose verses each get the reversed link (with an equal
                         # share of its votes)
ADDED_VOTES = 20         # the votes of a pair added in data/crossrefs.yaml that gives none
FIRST_MIN_VOTES = 5      # the reader's first ten are the links with at least this many votes …
FIRST_LEAST = 3          # … but at least this many links, whatever their votes
FIRST = 10
WESTMINSTER = "Westminster Standards"   # st.index.query.STANDARDS_GROUPS: whose proof texts mark a link

# OpenBible's (OSIS) book abbreviations, in the order of st.bible.BOOKS
OSIS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov "
        "Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt "
        "Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas "
        "1Pet 2Pet 1John 2John 3John Jude Rev").split()
_OSIS = {a: i + 1 for i, a in enumerate(OSIS)}
_ORDER = {name: i + 1 for i, (name, _) in enumerate(BOOKS)}

Verse = tuple[int, int, int]               # book_ord, chapter, verse
Span = tuple[int, int, int]                # book_ord, start, stop (chapter*1000 + verse)


def _osis(s: str) -> Verse:
    """'Gen.1.1' -> (1, 1, 1)."""
    book, ch, v = s.split(".")
    return _OSIS[book], int(ch), int(v)


def _osis_spans(s: str) -> list[Span]:
    """'Prov.8.22-Prov.8.30' (or 'Gen.1.1') -> [(20, 8022, 8030)]. A range across books (2 Chr.
    36:22–Ezra 1:3) is two: to the end of the first book, and from the start of the second."""
    a, _, b = s.partition("-")
    o, ch, v = _osis(a)
    o2, ch2, v2 = _osis(b) if b else (o, ch, v)
    if o2 == o:
        return [(o, ch * 1000 + v, ch2 * 1000 + v2)]
    last = len(VERSES[o - 1])
    return [(o, ch * 1000 + v, last * 1000 + VERSES[o - 1][-1]), (o2, 1001, ch2 * 1000 + v2)]


def read_data(path: Path) -> list[tuple[Verse, Span, int]]:
    """The links in OpenBible's file: (from, to, votes), every one, negative votes too. Lines that
    aren't links (its header) are skipped."""
    out = []
    for line in path.open(encoding="utf-8"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3 or not parts[2].lstrip("-").isdigit():
            continue
        out += [(_osis(parts[0]), to, int(parts[2])) for to in _osis_spans(parts[1])]
    return out


def _span(r: Ref) -> Span:
    o = _ORDER[r.book]
    if r.v1 is None:
        raise ValueError(f"{r} is a whole chapter, not verses")
    return o, r.ch1 * 1000 + r.v1, r.ch2 * 1000 + (r.v2 if r.v2 is not None else r.v1)


def _verse(text: str) -> Verse:
    refs = parse(text)
    o, lo, hi = _span(refs[0])
    if len(refs) != 1 or lo != hi:
        raise ValueError(f"{text!r} is not one verse")
    return o, lo // 1000, lo % 1000


def load_corrections(path: Path = FILE) -> tuple[list[tuple[Verse, Span]], list[tuple[Verse, Span, int]]]:
    """data/crossrefs.yaml: the pairs to drop, as [from verse, to passage], and those to add,
    {from, to, votes}."""
    if not path.exists():
        return [], []
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    drop, add = [], []
    for e in d.get("drop") or []:
        if not (isinstance(e, list) and len(e) == 2):
            raise ValueError(f"{path.name}: each drop is [from verse, to passage]: {e}")
        drop.append((_verse(e[0]), _span(parse(e[1])[0])))
    for e in d.get("add") or []:
        if not (isinstance(e, dict) and "from" in e and "to" in e):
            raise ValueError(f"{path.name}: each add has from: and to: {e}")
        add.append((_verse(e["from"]), _span(parse(e["to"])[0]), int(e.get("votes", ADDED_VOTES))))
    return drop, add


def _verses_of(span: Span) -> list[Verse]:
    """Each verse of a passage (KJV versification)."""
    o, lo, hi = span
    counts = VERSES[o - 1]
    out = []
    for ch in range(lo // 1000, hi // 1000 + 1):
        first = lo % 1000 if ch == lo // 1000 else 1
        last = hi % 1000 if ch == hi // 1000 else (counts[ch - 1] if ch <= len(counts) else 0)
        out += [(o, ch, v) for v in range(first, last + 1)]
    return out


def _forward(data: list[tuple[Verse, Span, int]], dropped: set[tuple[Verse, Span]],
             add: list[tuple[Verse, Span, int]]) -> dict[tuple[Verse, Span], int]:
    """The data's links with votes of 0 or more, less the dropped, with the added."""
    added = {(f, t): n for f, t, n in add}
    out = {(f, t): n for f, t, n in data if n >= 0 and (f, t) not in dropped and (f, t) not in added}
    out.update(added)
    return out


def _reversed(forward: dict[tuple[Verse, Span], int], dropped: set[tuple[Verse, Span]]) -> dict[tuple[Verse, Span], int]:
    """Each link the other way round, from each verse of a passage of at most REVERSE_MOST verses
    with an equal share of its votes, where the data hasn't it that way already."""
    covered: dict[tuple[Verse, int], list[tuple[int, int]]] = {}     # (from, to book) -> spans
    for (f, (o, lo, hi)) in forward:
        covered.setdefault((f, o), []).append((lo, hi))
    out: dict[tuple[Verse, Span], int] = {}
    for (f, t), n in forward.items():
        verses = _verses_of(t)
        if len(verses) > REVERSE_MOST:
            continue
        at = f[1] * 1000 + f[2]
        back = (f[0], at, at)
        share = round(n / len(verses))
        for v in verses:
            if v == f or (v, back) in dropped or any(lo <= at <= hi for lo, hi in covered.get((v, f[0]), ())):
                continue
            out[(v, back)] = max(share, out.get((v, back), 0))
    return out


def links(data: list[tuple[Verse, Span, int]], drop: list[tuple[Verse, Span]],
          add: list[tuple[Verse, Span, int]]) -> list[tuple[Verse, Span, int, int]]:
    """The rows of the table: (from, to, votes, reverse). Negative votes and dropped pairs (either
    way round) are left out, added pairs put in (replacing the data's), and each link is added the
    other way round where the data hasn't it already."""
    dropped = set(drop)
    for (o, ch, v), (o2, lo, hi) in drop:
        if lo == hi:
            dropped.add(((o2, lo // 1000, lo % 1000), (o, ch * 1000 + v, ch * 1000 + v)))
    forward = _forward(data, dropped, add)
    return ([(f, t, n, 0) for (f, t), n in forward.items()]
            + [(f, t, n, 1) for (f, t), n in _reversed(forward, dropped).items()])


def build(db: sqlite3.Connection, folder: Path, corrections: Path = FILE) -> int:
    """(Re)build the crossrefs table from texts/crossrefs/ and data/crossrefs.yaml. Returns how
    many rows; 0 if the data hasn't been fetched (st fetch)."""
    db.executescript(schema.load("crossrefs"))
    delete_crossrefs = "DELETE FROM crossrefs"
    db.execute(delete_crossrefs)
    path = folder / DATA
    if not path.exists():
        return 0
    rows = links(read_data(path), *load_corrections(corrections))
    insert_crossrefs = "INSERT INTO crossrefs VALUES (?,?,?,?,?,?,?,?)"
    db.executemany(insert_crossrefs, ((*f, *t, n, rev) for f, t, n, rev in rows))
    db.commit()
    return len(rows)


# ---- Reading the index ----------------------------------------------------------------------------

def _overlaps(a: Span, b: Span) -> bool:
    return a[0] == b[0] and a[1] <= b[2] and b[1] <= a[2]


def ref_text(span: Span) -> str:
    """A span as a reference: 'Proverbs 8:22–30'."""
    return citations.span(*span)


def _gather(db: sqlite3.Connection, chosen: list[Span]) -> dict[Span, dict]:
    """The links of the chosen verses, merged by the passage linked to; those within them left out."""
    found: dict[Span, dict] = {}
    for o, lo, hi in chosen:
        sql = ("SELECT chapter, verse, to_book_ord, to_start, to_stop, votes, reverse FROM crossrefs "
               "WHERE book_ord = ? AND chapter BETWEEN ? AND ? AND chapter * 1000 + verse BETWEEN ? AND ?")
        for ch, v, to, start, stop, votes, rev in db.execute(sql, (o, lo // 1000, hi // 1000, lo, hi)):
            span = (to, start, stop)
            if any(_overlaps(span, c) for c in chosen):
                continue
            rec = found.get(span)
            if rec is None:
                rec = found[span] = {"ref": ref_text(span), "book_ord": to, "start": start, "stop": stop,
                                     "votes": 0, "score": 0.0, "reverse": True, "from": [], "proof": []}
            rec["votes"] += votes
            rec["score"] += votes * (REVERSE_WEIGHT if rev else 1)
            rec["reverse"] = rec["reverse"] and bool(rev)
            here = ref_text((o, ch * 1000 + v, ch * 1000 + v))
            if here not in rec["from"]:
                rec["from"].append(here)
    return found


def _footnotes(db: sqlite3.Connection, refs: list[Ref]) -> list[dict]:
    """The Westminster footnotes that give a verse of refs as a proof text, each with every passage
    it gives: [{node_id, marker, spans}]. Which text of the standards a reader sees (the American, or
    the 1647 in its place) is st.index.query.standards_citing's choice."""
    out = []
    for s in Q.standards_citing(db, refs):
        if s["group"] == WESTMINSTER:
            spans = [_bounds(r) for f in citations.proofs(db, s["id"]) if f["marker"] == s["marker"] for r in f["refs"]]
            out.append({"node_id": s["id"], "marker": s["marker"], "spans": spans})
    return out


def _bounds(r: Ref) -> Span:
    """A proof text's passage as a span (a whole chapter: every verse)."""
    return _ORDER[r.book], r.ch1 * 1000 + (r.v1 or 1), r.ch2 * 1000 + (r.v2 if r.v2 else 999)


def _mark_proofs(db: sqlite3.Connection, refs: list[Ref], out: list[dict]) -> None:
    """Mark each link with the Westminster footnotes that give it and a verse of refs: a section
    once, by its first such footnote."""
    notes = _footnotes(db, refs)
    for rec in out:
        span = (rec["book_ord"], rec["start"], rec["stop"])
        for n in notes:
            if n["node_id"] not in {p["node_id"] for p in rec["proof"]} and any(_overlaps(span, s) for s in n["spans"]):
                rec["proof"].append({"node_id": n["node_id"], "marker": n["marker"], "cite": cite(db, n["node_id"])})


def of(db: sqlite3.Connection, refs: list[Ref], limit: int | None = None) -> list[dict]:
    """The passages linked to the verses of `refs`, best first: ranked by readers' votes (a
    reversed link's at REVERSE_WEIGHT), those linked from several of the verses by their votes
    added up. A passage overlapping the verses themselves is left out. At most `limit`.

    Each: ref ('Genesis 1:1'), book_ord, start, stop, votes (added up), score (what it is ranked
    by), reverse (only linked the other way round), from (the verses of refs it is linked from),
    proof (the Westminster footnotes giving both it and one of the verses as proof texts:
    [{node_id, marker, cite}])."""
    found = _gather(db, [_span(r) for r in refs])
    out = sorted(found.values(), key=lambda r: (-r["score"], r["reverse"], r["book_ord"], r["start"], r["stop"]))
    if limit is not None:
        out = out[:limit]
    if out:
        _mark_proofs(db, refs, out)
    for rec in out:
        rec["score"] = round(rec["score"], 1)
    return out


def first(links: list[dict]) -> int:
    """How many of `links` (best first) the reader shows before "Show more": up to FIRST with at
    least FIRST_MIN_VOTES votes, and never fewer than FIRST_LEAST."""
    strong = sum(1 for r in links[:FIRST] if r["votes"] >= FIRST_MIN_VOTES)
    return min(len(links), max(strong, FIRST_LEAST))


def quoted(db: sqlite3.Connection, span: Span, version: str, most: int = 12) -> tuple[str, int]:
    """A passage's text in `version` (verse numbers before each verse of a passage), its first
    `most` verses, and how many verses it has there."""
    r = Ref(BOOKS[span[0] - 1][0], span[1] // 1000, span[1] % 1000, span[2] // 1000, span[2] % 1000)
    rows = Q.verses(db, r, version)
    multi = len(rows) > 1
    many_chapters = span[1] // 1000 != span[2] // 1000
    text = " ".join(
        (f"[{x['chapter']}:{x['verse']}] " if many_chapters else f"[{x['verse']}] " if multi else "") + x["text"]
        for x in rows[:most])
    return text, len(rows)
