"""The citation index: every verse of Scripture the library's text cites, and where.

`passages` says which passage a commentary section or sermon is *on*; this says where a verse is
*cited*: the proof texts under each paragraph of the standards (kind 'proof', with the words the
footnote is attached to), and every reference in the prose of the other works, commentaries
included (kind 'text', found by st.findrefs). Only references that name verses are kept: a whole
chapter is not a citation of each of its verses.
"""

from __future__ import annotations

import re
import sqlite3

from st import bible
from st.findrefs import CHAPTERS, MAX_VERSE, find_refs
from st.index import schema
from st.model import strip_markers

PROOF_SHELF = "standards"                               # a footnote of the standards is a proof text
FOOTNOTE_DEF = re.compile(r"^\[\^([^\]\s]+)\]:[ \t]*(.*)$", re.M)
MARKER = re.compile(r"\[\^([^\]\s]+)\](?!:)")
CLAUSE_CHARS = 300                                      # a clause longer than this keeps its end
ORDER = {name: i + 1 for i, (name, _) in enumerate(bible.BOOKS)}


def _verse_counts(db: sqlite3.Connection):
    """exists(book, chapter, verse) from the KJV in the index; where the index lacks a chapter
    (the tests' few chapters), any verse up to the longest."""
    sql = "SELECT book, chapter, max(verse) FROM verses WHERE version='kjv' GROUP BY book, chapter"
    counts = {(b, c): n for b, c, n in db.execute(sql)}

    def exists(book: str, ch: int, v: int) -> bool:
        return 1 <= ch <= CHAPTERS[book] and 1 <= v <= counts.get((book, ch), MAX_VERSE)
    return exists


def _clauses(body: str) -> dict[str, str]:
    """Each footnote marker in the body -> the words it is attached to: from the previous marker,
    or the start of its paragraph, up to it."""
    out = {}
    for para in re.split(r"\n\s*\n", body):
        prev = 0
        for m in MARKER.finditer(para):
            words = MARKER.sub("", strip_markers(para[prev:m.start()]))
            words = " ".join(words.replace("*", "").split()).strip(" ,;:")
            if len(words) > CLAUSE_CHARS:
                words = "…" + words[-CLAUSE_CHARS:].split(" ", 1)[-1]
            out[m.group(1)] = words
            prev = m.end()
    return out


def _opening(body: str) -> str:
    words = " ".join(MARKER.sub("", strip_markers(body)).replace("*", "").split())
    return words if len(words) <= CLAUSE_CHARS else words[:CLAUSE_CHARS].rsplit(" ", 1)[0] + "…"


def _rows(node_id: str, work_id: str, text: str, proofs: bool, exists, own: tuple | list = ()) -> list[tuple]:
    """A node's citations. own: the passages it and its ancestors are on (st.index.passages): a
    commentary on John 3 that names another verse of it is commenting, not citing."""
    rows: list[tuple] = []
    defs = list(FOOTNOTE_DEF.finditer(text)) if proofs else []
    if defs:
        body = FOOTNOTE_DEF.sub("", text)
        clauses = _clauses(body)
        for d in defs:
            # no marker in the text (the 1689: a footnote per paragraph): the paragraph's opening words
            clause = clauses.get(d.group(1)) or _opening(body)
            for at, _, r in find_refs(d.group(2), exists):     # pos: where it stands in the footnote
                rows.append((node_id, work_id, "proof", ORDER[r.book], r.ch1 * 1000 + (r.v1 or 0),
                             r.ch2 * 1000 + (r.v2 or 0), d.group(1), clause, d.start(2) + at))
    # the prose: in the standards, without their proof-text footnotes
    spans = [(d.start(), d.end()) for d in defs]
    for start, _, r in find_refs(text, exists):
        if any(a <= start < b for a, b in spans):
            continue
        b, lo, hi = ORDER[r.book], r.ch1 * 1000 + (r.v1 or 0), r.ch2 * 1000 + (r.v2 or 0)
        if any(b == ob and os <= lo and hi <= oe for ob, os, oe in own):
            continue                       # the passage the section is on ('Joh 3:1-21. Night Interview…')
        rows.append((node_id, work_id, "text", b, lo, hi, None, None, start))
    return rows


def build(db: sqlite3.Connection) -> int:
    """(Re)build the citations table from the nodes, verses and passages tables (built first).
    Returns the row count."""
    db.executescript(schema.load("citations"))
    delete_citations = "DELETE FROM citations"
    db.execute(delete_citations)
    exists = _verse_counts(db)
    select_works = "SELECT id, category FROM works"
    proof_works = {w for w, cat in db.execute(select_works) if (cat or "").split("/")[0] == PROOF_SHELF}
    insert_citations = "INSERT INTO citations VALUES (?,?,?,?,?,?,?,?,?)"
    select_nodes = "SELECT id, work_id, text FROM nodes WHERE text IS NOT NULL AND text != ''"
    select_passages = "SELECT node_id, book_ord, start, stop FROM passages"
    on: dict[str, list[tuple[int, int, int]]] = {}
    for nid, b, lo, hi in db.execute(select_passages):
        on.setdefault(nid, []).append((b, lo, hi))
    n = 0
    rows: list[tuple] = []
    for node_id, work_id, text in db.execute(select_nodes):
        parts = node_id.split(".")
        own = [p for i in range(1, len(parts) + 1) for p in on.get(".".join(parts[:i]), [])]
        rows += _rows(node_id, work_id, text, work_id in proof_works, exists, own)
        if len(rows) > 10_000:
            db.executemany(insert_citations, rows)
            n, rows = n + len(rows), []
    db.executemany(insert_citations, rows)
    n += len(rows)
    db.commit()
    return n


# ---- reading it

SNIPPET_CHARS = 110                                     # either side of the reference


def cited(db: sqlite3.Connection, refs: list[bible.Ref], kinds: tuple[str, ...] = ("proof", "text")) -> list[sqlite3.Row]:
    """The citations of any verse in `refs` (a whole chapter: of any verse in it), each with its
    node's place in its work and the work's author, title, year and category."""
    out: list[sqlite3.Row] = []
    for r in refs:
        lo = r.ch1 * 1000 + (r.v1 or 0)
        hi = r.ch2 * 1000 + (r.v2 if r.v2 is not None else 999)
        sql = ("SELECT c.*, n.seq, w.author, w.title, w.year, w.category FROM citations c "
               "JOIN nodes n ON n.id = c.node_id JOIN works w ON w.id = c.work_id "
               f"WHERE c.book_ord=? AND c.start<=? AND c.stop>=? AND c.kind IN ({','.join('?' * len(kinds))}) "
               "ORDER BY c.work_id, n.seq, c.pos")
        out += db.execute(sql, (ORDER[r.book], hi, lo, *kinds)).fetchall()
    return out


def counts(db: sqlite3.Connection, node_ids: list[str]) -> dict[str, int]:
    """How many verses each node cites in all: a section that cites forty is citing in passing."""
    if not node_ids:
        return {}
    sql = f"SELECT node_id, count(*) FROM citations WHERE node_id IN ({','.join('?' * len(node_ids))}) GROUP BY node_id"
    return {nid: n for nid, n in db.execute(sql, node_ids)}


def proofs(db: sqlite3.Connection, node_id: str) -> list[dict]:
    """The proof texts of a node of the standards and of the nodes under it (a chapter's sections),
    footnote by footnote in the order they come: {node_id, marker, clause, refs: [bible.Ref]}."""
    sql = ("SELECT c.node_id, c.marker, c.clause, c.book_ord, c.start, c.stop FROM citations c "
           "JOIN nodes n ON n.id = c.node_id "
           "WHERE c.kind = 'proof' AND (c.node_id = ? OR substr(c.node_id, 1, ?) = ?) "
           "ORDER BY n.seq, c.pos")
    out: dict[tuple[str, str], dict] = {}
    for r in db.execute(sql, (node_id, len(node_id) + 1, node_id + ".")):
        f = out.setdefault((r["node_id"], r["marker"]),
                           {"node_id": r["node_id"], "marker": r["marker"], "clause": r["clause"], "refs": []})
        f["refs"].append(ref(r["book_ord"], r["start"], r["stop"]))
    return list(out.values())


def ref(book_ord: int, start: int, stop: int) -> bible.Ref:
    """A row's verses as a Ref."""
    return bible.Ref(bible.BOOKS[book_ord - 1][0], start // 1000, start % 1000, stop // 1000, stop % 1000)


def snippet(text: str, pos: int, width: int = SNIPPET_CHARS) -> str:
    """The words around position `pos` of a node's text, within its paragraph, in plain text."""
    start = max(text.rfind("\n\n", 0, pos), 0)
    end = text.find("\n\n", pos)
    end = len(text) if end < 0 else end
    a, b = max(start, pos - width), min(end, pos + width)
    words = text[a:b]
    if a > start:
        words = "…" + words.split(" ", 1)[-1]
    if b < end:
        words = words.rsplit(" ", 1)[0] + "…"
    words = MARKER.sub("", strip_markers(words)).replace("*", "")
    return " ".join(words.split())


def span(book_ord: int, start: int, stop: int) -> str:
    """'Romans 8:28', 'Romans 8:28–30', from a row's book and verses."""
    return str(ref(book_ord, start, stop))
