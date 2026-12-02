"""The passage index: which Bible passage each commentary section or sermon is *on*.

A commentary section headed "Romans 8:28-30" (Calvin), a chapter "Romans › Chapter VIII"
(Henry), and a sermon titled "… (Matthew 22:30)" (Spurgeon) each get a row with the verses
they cover. That makes "commentary on Rom 8:28" an exact lookup (st commentary, the Bible
reader), not a text search that also finds every passing mention of the verse.

Headings are read in context: a "Chapter VIII" takes its book from an ancestor heading
("Romans", "First Peter") or from the work's title ("Commentary on Romans").
"""

from __future__ import annotations

import re
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS passages (
  node_id TEXT, work_id TEXT, kind TEXT,          -- kind: commentary | sermon | translation
  book_ord INT, start INT, stop INT,              -- chapter*1000 + verse; whole chapter = 0..999
  span TEXT
);
CREATE INDEX IF NOT EXISTS passages_book ON passages(book_ord, start, stop);
"""

KINDS = {"commentaries": "commentary", "sermons": "sermon"}
HEAD_REF = re.compile(r"\(([^()]*\d[^()]*)\)\s*$")          # 'Faith and Regeneration (1 John 5:1)'
# 'Chapter VIII', with the chapter's own heading after it ('Chapter III. The Nature and Design…'),
# or Wesley's 'Commentary on Chapter XVI' / 'Introduction to Chapter 7'
CHAPTER = re.compile(r"^(?:(?:commentary|notes)\s+on\s+|introduction\s+to\s+)?(?:chapter|chap\.?|psalm)\s+"
                     r"([ivxlc]+|\d+)\b(?:\.?$|\.\s+\S)", re.I)
BARE = re.compile(r"^([ivxlc]+|\d+)\.?$", re.I)        # 'III' alone: a chapter, under a book's heading
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def _roman(s: str) -> int | None:
    if s.isdigit():
        return int(s)
    total, prev = 0, 0
    for ch in reversed(s.lower()):
        v = ROMAN.get(ch)
        if v is None:
            return None
        total += -v if v < prev else v
        prev = max(prev, v)
    return total or None


def _book(text: str) -> str | None:
    """The Bible book a heading or title names on its own: 'Romans', 'First Peter',
    'Commentary on Romans', 'Epistle to the Ephesians', 'Romans 8' (but not 'Chapter 8')."""
    from st.bible import book_name
    t = re.sub(r"^.*?\bon\s+(?:the\s+)?", "", text.strip(), flags=re.I)
    # Wesley's headings: 'The First Book of Moses Called Genesis', 'The Gospel According to St.
    # Matthew', "St. Paul's First Epistle to the Corinthians", 'The General Epistle of St. Jude'
    if m := re.search(r"\bbook\s+of\s+moses\s+called\s+(\w+)", t, re.I):
        t = m.group(1)
    t = re.sub(r"^(?:the\s+)?gospel\s+according\s+to\s+(?:st\.?|saint)\s+", "", t, flags=re.I)
    t = re.sub(r"^st\.?\s+paul'?s\s+", "", t, flags=re.I)
    t = re.sub(r"^(?:the\s+)?(?:(first|second|third)\s+)?(?:general\s+)?(?:book|epistle|gospel)(?:\s+general)?"
               r"\s+(?:of|to)\s+(?:the\s+)?(?:st\.?\s+)?", lambda m: (m.group(1) or "") + " ", t, flags=re.I).strip()
    t = re.sub(r"^(revelation|lamentations|acts)\s+of\s+.*$", r"\1", t, flags=re.I)
    t = re.sub(r"\s+\d.*$", "", t).strip(" .:")
    if not t or len(t) > 30:
        return None
    try:
        return book_name(t)
    except Exception:
        return None


def _parse_parts(text: str) -> list:
    """The passages of a reference that may name several books: 'Matthew 5:1–12; Luke 6:20–26'
    (Calvin's Harmony), or one book again to start afresh ('Isaiah 21:1–10; Isaiah 38–39', where
    a bare '38' would be a verse of chapter 21). [] if any part isn't a reference."""
    from st.bible import parse
    out = []
    for part in re.split(r";\s*(?=(?:[1-3]\s*)?[A-Z][a-z])", text):
        try:
            out += parse(part)
        except ValueError:
            return []
    return out


def _refs(heading: str, title: str | None, book: str | None, sermon: bool, headed: bool = False):
    """The passages a node is on, from its own heading or title. headed: `book` comes from an
    ancestor's heading, not the work's title, so a bare numeral ('III') under it is a chapter."""
    from st.bible import Ref, parse
    if sermon:
        m = HEAD_REF.search(title or "")
        if not m:
            return []
        try:
            return parse(m.group(1))
        except ValueError:
            return []
    h = (heading or "").strip()
    # a passage in brackets at the end, which comes before any 'Chapter N' in the heading: George
    # Adam Smith's 'Chapter II. The Three Jerusalems (Isaiah 2–4)' is on Isaiah 2–4, not Isaiah 2
    if (m := HEAD_REF.search(h)) and _book(m.group(1)):
        out = _parse_parts(m.group(1))
        if out:
            return out
    if re.search(r"\d", h) and _book(h):              # 'Romans 8:28-30', 'Psalm 23'
        out = _parse_parts(h)
        if out:
            return out
    m = CHAPTER.match(h) or (BARE.match(h) if headed else None)
    if m and book:                                     # 'Chapter VIII' under 'Romans'
        n = _roman(m.group(1))
        if n:
            return [Ref(book, n, None, n, None)]
    return []


def build(db: sqlite3.Connection) -> int:
    """(Re)build the passages table from the nodes and works tables. Returns the row count."""
    from st.bible import BOOKS
    order = {name: i + 1 for i, (name, _) in enumerate(BOOKS)}
    db.executescript(SCHEMA)
    db.execute("DELETE FROM passages")
    rows = []
    for w in db.execute("SELECT id, title, category FROM works").fetchall():
        kind = KINDS.get((w[2] or "").split("/")[0])
        if not kind:
            continue
        work_book = _book(w[1] or "")
        books: dict[str, str | None] = {}            # node id -> book in force there
        headed: dict[str, str | None] = {}           # the same, from headings only (not the title)
        translation: set[str] = set()                # nodes inside the author's own translation
        for nid, parent, heading, title in db.execute(
                "SELECT id, parent_id, heading, title FROM nodes WHERE work_id=? ORDER BY seq", (w[0],)):
            own = _book(heading or "") if not re.search(r"\d", heading or "") else None
            book = own or books.get(parent) or work_book
            books[nid] = book
            headed[nid] = own or headed.get(parent)
            # the author's own translation of the text ("Translation of Romans", "A Translation of
            # Calvin's Version of…", "Scripture Translations"), indexed apart from the commentary
            if parent in translation or re.search(r"\btranslations?\b", heading or "", re.I):
                translation.add(nid)
            node_kind = "translation" if nid in translation else kind
            for r in _refs(heading, title, book, kind == "sermon", headed=bool(headed[nid])):
                if r.book not in order:
                    continue
                start = r.ch1 * 1000 + (r.v1 or 0)
                stop = r.ch2 * 1000 + (r.v2 if r.v2 is not None else 999)
                rows.append((nid, w[0], node_kind, order[r.book], start, stop, str(r)))
    db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?,?)", rows)
    db.commit()
    return len(rows)


def on(db: sqlite3.Connection, refs, kinds: tuple[str, ...] = ("commentary", "sermon")) -> list[sqlite3.Row]:
    """Nodes on a passage overlapping any of `refs`.

    Within each work: sections that fit inside the requested passage are listed at their
    largest (for "Romans 8", Calvin's section on 8:28-30 rather than each of its verses); a
    section larger than the request is listed only if nothing more specific matches (for
    "Rom 8:28", Calvin on 8:28 rather than his whole chapter)."""
    from st.bible import BOOKS
    order = {name: i + 1 for i, (name, _) in enumerate(BOOKS)}
    found: dict[str, tuple[sqlite3.Row, bool]] = {}           # node -> (row, fits inside the request)
    for r in refs:
        lo = r.ch1 * 1000 + (r.v1 or 0)
        hi = r.ch2 * 1000 + (r.v2 if r.v2 is not None else 999)
        q = ("SELECT p.*, (p.stop - p.start) AS width, w.author, w.title AS work_title, w.year, w.tradition "
             "FROM passages p JOIN works w ON w.id = p.work_id "
             f"WHERE p.book_ord=? AND p.start<=? AND p.stop>=? AND p.kind IN ({','.join('?' * len(kinds))})")
        for row in db.execute(q, (order[r.book], hi, lo, *kinds)):
            inside = row["start"] >= lo and row["stop"] <= hi
            prev = found.get(row["node_id"])
            found[row["node_id"]] = (row, inside or (prev[1] if prev else False))
    ids = set(found)

    def ancestors(nid: str):
        parts = nid.split(".")
        return {".".join(parts[:i]) for i in range(1, len(parts))} & ids

    keep = []
    for nid, (row, inside) in found.items():
        if inside:
            # drop it if an ancestor also fits inside the request (the ancestor is listed)
            if any(found[a][1] for a in ancestors(nid)):
                continue
        elif any(o != nid and o.startswith(nid + ".") for o in ids):
            continue                                            # something more specific matched
        keep.append(row)
    keep.sort(key=lambda x: (x["kind"] != "commentary", x["year"] or 0, x["work_id"], x["start"], x["width"]))
    return keep


def listing(db: sqlite3.Connection, refs, kinds: tuple[str, ...] = ("commentary", "sermon")) -> list[dict]:
    """on(), as plain records with each node's citation and size: what `st commentary` and the
    Bible reader's "On this passage" show."""
    from st.index import query as Q
    out = []
    for r in on(db, refs, kinds):
        out.append({"id": r["node_id"], "work_id": r["work_id"], "kind": r["kind"], "author": r["author"],
                    "work": r["work_title"], "span": r["span"], "cite": Q.cite(db, r["node_id"]),
                    "words": Q.get(db, r["node_id"])["total_words"]})
    return out
