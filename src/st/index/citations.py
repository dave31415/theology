"""The citation index: every place the library cites a verse, for `st cited`, `st proofs`, the
Bible reader's "In the standards", and the features built on them.

The passages table (st.index.passages) records which nodes are *on* a passage: a commentary section
headed "Romans 8:28–30", a sermon on a text. This records where verses are *cited*:

  proof   a reference in a standard's footnote: the proof texts of WCF 1.1 (`[^1.1a]: Rom. 2:14–15;
          …`), with the marker and the words the footnote is attached to ("as to leave men
          unexcusable"). Every footnote of a work on the standards shelf whose text is a list of
          references counts (WCF, WLC, WSC and their 1647 texts, the Heidelberg, the 1689, Savoy,
          the Scots Confession, the creeds, the Form of Government).
  text    a reference anywhere in the prose of a work (Hodge's "Rom. viii. 1", Augustine quoting
          John 6), found by st.bible.find_refs. A commentary's references count too: the passage it
          is *on* is in passages, what it *cites* is here; a verse alone ("ver. 5") in a commentary
          or sermon is a verse of its own passage, not a citation, and isn't read.

Only verses and short ranges are indexed: a whole chapter ("Romans 8", "Lev. 18") or a range of
more than MAX_VERSES verses is what a passage is *in*, not a citation of it. (st proofs still shows
them: it reads a node's footnotes from its text.)

Aquinas's Summa numbers the Psalms and names Samuel and Kings as the Vulgate does ("Ps. 118:105",
"3 Kings 8:27"); its references are converted (VULGATE). The Fathers in the library (ANF, NPNF) are
translated with the English numbering already, and are read as they are.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field

from st import bible, catalog
from st.bible import BOOKS, DISPLAY, Ref
from st.cite import cite
from st.index import query as Q
from st.index import schema
from st.index.passages import _book
from st.model import strip_markers

MAX_VERSES = 30             # the longest range indexed, in verses
VULGATE = {"aquinas_summa"}  # works that number the Psalms (and name Samuel and Kings) as the Vulgate does
PROOF_SHELF = "standards"    # works on this shelf have proof-text footnotes
_ORDER = {name: i + 1 for i, (name, _) in enumerate(BOOKS)}

_DEF = re.compile(r"^\[\^([^\]\s]+)\]:[ \t]*(.*)$", re.M)
_MARK = re.compile(r"\[\^([^\]\s]+)\](?!:)")
# words around the references in a footnote: "See Rom. 1:32", "Cf. John 4:24 with Luke 24:39",
# "Compared with Ex. 20:11", "See also", "for example", "(see verses 13–19)"
_LEAD = re.compile(r"^(?:\W*(?:see|cf\.|compare[d]?|with|also|for example|as an example,?|and|e\.g\.)\s+)*",
                   re.I)


@dataclass
class Footnote:
    """One proof-text footnote of a node."""
    marker: str                 # its label: '1.1a', 'q1b'
    text: str                   # the references as printed: 'Rom. 2:14–15; Rom. 1:19–20; …'
    refs: list[Ref]             # every reference in it, whole chapters too
    clause: str                 # the words it is attached to (no marker: the start of the paragraph)
    pos: int                    # where its marker (else its definition) is in the node's text
    marked: bool = True         # whether the text has a marker for it (the 1689's footnotes don't)
    unread: list[str] = field(default_factory=list)   # parts of it that aren't references


def proof_refs(text: str) -> tuple[list[Ref], list[str]]:
    """The references in a footnote's text, whole chapters included, and the parts that aren't
    references ('See chapter 5, section 4'). A part without a book ('11:33', 'verses 13–19') is in
    the book (and chapter) of the reference before it."""
    s = text.replace("\xad", "").replace("‐", "-")
    s = re.sub(r"(\d):\s+(\d)", r"\1:\2", s)               # '1 Cor. 5: 4–5'
    out: list[Ref] = []
    unread: list[str] = []
    for part in re.split(r";|(?<=[\d)])\.\s+|\s+(?:and|with)\s+", s):
        part = _LEAD.sub("", part.strip()).strip(" .()")
        if not part:
            continue
        m = re.match(r"(?:verses?|vv?\.)\s+(.+)$", part, re.I)
        if m and out and out[-1].v1 is not None:
            part = f"{DISPLAY[out[-1].book]} {out[-1].ch2}:{m.group(1)}"
        elif out and re.match(r"\d", part) and not bible.NEW_BOOK.match(part):
            part = f"{DISPLAY[out[-1].book]} {part}"            # '11:33' after 'Rom. 9:15, 18'
        try:
            out += bible.parse(part)
        except ValueError:
            found = [r for _, _, r in bible.find_refs(part)]     # 'footnote i above. Matt. 13:24–30'
            out += found
            if not found:
                unread.append(part)
    return out, unread


def _tidy(s: str) -> str:
    s = _MARK.sub("", strip_markers(s)).replace("*", "")
    return " ".join(s.split())


def _shorten(s: str, most: int = 160) -> str:
    if len(s) <= most:
        return s
    return s[:most].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def footnotes(text: str) -> list[Footnote]:
    """A standard's proof-text footnotes, in the order of their markers in the text (unmarked
    ones where they are defined). A footnote that names no verse isn't one."""
    defs = {m.group(1): m for m in _DEF.finditer(text)}
    if not defs:
        return []
    out = []
    marked = set()
    prev_end = 0
    for m in _MARK.finditer(text):
        label = m.group(1)
        d = defs.get(label)
        para = text.rfind("\n\n", 0, m.start())
        para = 0 if para < 0 else para + 2                  # where the marker's paragraph starts
        start = max(prev_end, para)
        prev_end = m.end()
        if d is None or label in marked:
            continue
        marked.add(label)
        refs, unread = proof_refs(d.group(2))
        if refs:
            clause = _tidy(text[start:m.start()]).lstrip(",;:.)— ").strip()
            out.append(Footnote(label, d.group(2).strip(), refs, _shorten(clause, 300), m.start(), True, unread))
    for label, d in defs.items():
        if label in marked:
            continue
        refs, unread = proof_refs(d.group(2))
        if not refs:
            continue
        body = _DEF.sub("", text[:d.start()]).strip()
        paras = [p for p in re.split(r"\n\s*\n", body) if p.strip()]
        out.append(Footnote(label, d.group(2).strip(), refs, _shorten(_tidy(paras[-1]) if paras else ""),
                            d.start(), False, unread))
    return sorted(out, key=lambda f: f.pos)


def _span(r: Ref) -> tuple[int, int, int] | None:
    """(book_ord, start, stop) for a reference short enough to index, else None."""
    if r.v1 is None or r.book not in _ORDER or bible.verse_count(r) > MAX_VERSES:
        return None
    return _ORDER[r.book], r.ch1 * 1000 + r.v1, r.ch2 * 1000 + (r.v2 if r.v2 is not None else r.v1)


def _commentary_books(db: sqlite3.Connection) -> dict[str, str]:
    """The Bible book each node with a passage is on (st.index.passages), by node ID; the nodes
    under them are in it too."""
    names = [n for n, _ in BOOKS]
    sql = "SELECT node_id, book_ord FROM passages WHERE kind IN ('commentary', 'sermon', 'translation')"
    return {nid: names[o - 1] for nid, o in db.execute(sql)}


def _book_in_force(node_id: str, books: dict[str, str]) -> str | None:
    parts = node_id.split(".")
    for i in range(len(parts), 1, -1):
        b = books.get(".".join(parts[:i]))
        if b:
            return b
    return None


def build(db: sqlite3.Connection) -> int:
    """(Re)build the citations and citation_counts tables from the nodes, works and passages
    tables. Returns how many citations there are."""
    db.executescript(schema.load("citations"))
    delete_citations = "DELETE FROM citations"
    db.execute(delete_citations)
    delete_counts = "DELETE FROM citation_counts"
    db.execute(delete_counts)
    books = _commentary_books(db)
    own: dict[str, list[tuple[int, int, int]]] = {}      # the passage each commentary section or sermon is on
    select_passages = "SELECT node_id, book_ord, start, stop FROM passages"
    for nid, o, lo, hi in db.execute(select_passages):
        own.setdefault(nid, []).append((o, lo, hi))
    select_works = "SELECT id, title, category FROM works"
    works = db.execute(select_works).fetchall()
    total = 0
    for wid, title, category in works:
        shelf = (category or "").split("/")[0]
        on_passages = shelf in ("commentaries", "sermons")
        work_book = _book(title or "") if shelf == "commentaries" else None
        numbering = "vulgate" if wid in VULGATE else "english"
        rows: list[tuple] = []
        select_nodes = "SELECT id, text FROM nodes WHERE work_id=? AND text != '' ORDER BY seq"
        for nid, text in db.execute(select_nodes, (wid,)).fetchall():
            prose = text
            if shelf == PROOF_SHELF:
                for f in footnotes(text):
                    for r in f.refs:
                        span = _span(r)
                        if span:
                            rows.append((nid, wid, "proof", *span, f.marker, f.clause, f.pos))
                # their footnotes aren't prose: blanked, so the positions of the rest stay
                prose = _DEF.sub(lambda m: " " * len(m.group(0)) if proof_refs(m.group(2))[0] else m.group(0), text)
            within = (_book_in_force(nid, books) or work_book) if shelf == "commentaries" else None
            for start, _, r in bible.find_refs(prose, within=within, verses_alone=not on_passages,
                                               numbering=numbering):
                span = _span(r)
                # a section's own passage, given again in its text, is what it is on, not a citation
                if span and not any(o == span[0] and lo <= span[1] and span[2] <= hi for o, lo, hi in own.get(nid, ())):
                    rows.append((nid, wid, "text", *span, None, None, start))
        insert_citations = "INSERT INTO citations VALUES (?,?,?,?,?,?,?,?,?)"
        db.executemany(insert_citations, rows)
        total += len(rows)
    insert_counts = ("INSERT INTO citation_counts SELECT node_id, work_id, COUNT(*) FROM citations "
                     "GROUP BY node_id")
    db.execute(insert_counts)
    db.commit()
    return total


def excerpt(text: str, pos: int, most: int = 160) -> str:
    """The sentence around position `pos` of a node's text, at most `most` characters on either
    side of it, without page markers, emphasis or footnote markers."""
    para_start = text.rfind("\n\n", 0, pos)
    para_start = 0 if para_start < 0 else para_start + 2
    para_end = text.find("\n\n", pos)
    para_end = len(text) if para_end < 0 else para_end
    before = text[max(para_start, pos - most):pos]
    after = text[pos:min(para_end, pos + most)]
    ends = list(re.finditer(r"[.!?][”’\"')\]]*\s+(?=[“‘\"(]?[A-Z])", before))
    lead = ""
    if ends:
        before = before[ends[-1].end():]
    elif pos - most > para_start:
        before, lead = before.split(" ", 1)[-1], "… "
    end = re.search(r"[.!?][”’\"')\]]*(?=\s+[“‘\"(]?[A-Z]|\s*$)", after[12:])
    tail = ""
    if end:
        after = after[:12 + end.end()]
    elif pos + most < para_end:
        after, tail = after.rsplit(" ", 1)[0], " …"
    return lead + _tidy(before + after) + tail


# ---- Reading the index ----------------------------------------------------------------------------

GROUPS = [            # the standards, grouped by tradition (by their works' tags), in this order
    ("Westminster Standards", "westminster"),
    ("Three Forms of Unity", "three-forms-of-unity"),
    ("Baptist", "baptist"),
    ("Congregational", "congregational"),
]
OTHER_STANDARDS = "Other confessions and creeds"


def group(tags: str) -> tuple[int, str]:
    """A standard's tradition, for listing: (rank, name)."""
    have = set((tags or "").split(","))
    for i, (name, tag) in enumerate(GROUPS):
        if tag in have:
            return i, name
    return len(GROUPS), OTHER_STANDARDS


def _bounds(r: Ref) -> tuple[int, int, int]:
    return _ORDER[r.book], r.ch1 * 1000 + (r.v1 or 0), r.ch2 * 1000 + (r.v2 if r.v2 is not None else 999)


def span_text(book_ord: int, start: int, stop: int) -> str:
    """A row's verses as a reference: 'Romans 1:32–2:1'."""
    r = Ref(BOOKS[book_ord - 1][0], start // 1000, start % 1000, stop // 1000, stop % 1000)
    return str(r)


def _pca(node_id: str) -> str | None:
    """The PCA text's node for a node of a 1647 text: 'wcf1647.1.1' → 'wcf.1.1'."""
    m = re.match(r"^(wcf|wlc|wsc)1647\.(.+)$", node_id)
    return f"{m.group(1)}.{m.group(2)}" if m else None


def _rows(db: sqlite3.Connection, r: Ref, kind: str | None, categories: list[str] | None):
    """The citations rows overlapping one reference, with their node's and work's columns."""
    o, lo, hi = _bounds(r)
    conds = ["c.book_ord = ?", "c.start <= ?", "c.stop >= ?"]
    args: list = [o, hi, lo]
    if kind:
        conds.append("c.kind = ?")
        args.append(kind)
    if categories:
        conds.append("(" + " OR ".join("w.category = ? OR w.category LIKE ?" for _ in categories) + ")")
        for c in categories:
            args += [c, c + "/%"]
    sql = ("SELECT c.*, n.seq, n.text, w.title AS work_title, w.author, w.year, w.category, w.tags, "
           "cc.refs AS node_refs FROM citations c JOIN nodes n ON n.id = c.node_id "
           "JOIN works w ON w.id = c.work_id LEFT JOIN citation_counts cc ON cc.node_id = c.node_id "
           f"WHERE {' AND '.join(conds)} ORDER BY c.node_id, c.pos")
    return db.execute(sql, args)


def _add(found: dict[str, dict], row: sqlite3.Row) -> None:
    """Count a row in its node's record: a node is listed once, by its first footnote (else its
    first reference) citing the passage."""
    rec = found.get(row["node_id"])
    if rec is None:
        rec = found[row["node_id"]] = {
            "node_id": row["node_id"], "work_id": row["work_id"], "work": row["work_title"],
            "author": row["author"], "year": row["year"], "category": row["category"],
            "tags": row["tags"], "kind": row["kind"], "marker": row["marker"],
            "clause": row["clause"], "pos": row["pos"], "seq": row["seq"], "text": row["text"],
            "refs": [], "node_refs": row["node_refs"] or 0}
    span = span_text(row["book_ord"], row["start"], row["stop"])
    if span not in rec["refs"]:
        rec["refs"].append(span)
    if (row["kind"] == "proof" and rec["kind"] != "proof") or (row["kind"] == rec["kind"] and row["pos"] < rec["pos"]):
        rec.update(kind=row["kind"], marker=row["marker"], clause=row["clause"], pos=row["pos"])


def _order(r: dict, shelves: dict[str, int]) -> tuple:
    """Where a record is listed (and its group, set on it): the standards by tradition, then the
    shelves in the library's order; within a work, the work's order."""
    standard = (r["category"] or "").startswith(PROOF_SHELF + "/")
    rank, name = group(r["tags"]) if standard else (len(GROUPS) + 1, catalog.category_name(r["category"]))
    r["group"] = name
    return (0 if standard else 1, rank, shelves.get(r["category"], len(shelves)), r["year"] or 0,
            r["work_id"], r["seq"])


def cited(db: sqlite3.Connection, refs: list[Ref], kind: str | None = None,
          categories: list[str] | None = None) -> list[dict]:
    """The nodes that cite a verse in `refs`, one record per node, in order: the standards by
    tradition (the Westminster Standards first), then the other shelves in the library's order;
    within a work, in the work's order. kind: 'proof' or 'text' only. categories: only works on
    these shelves ('theology', 'standards/catechisms').

    Each record: node_id, work_id, work (title), author, year, kind ('proof' wherever the node
    cites one by a footnote), cite ('WCF 1.1'), group (a standard's tradition, else the shelf's
    name), marker and clause (proof: the first footnote citing it), excerpt (text: the sentence
    around the first reference), refs (the verses cited there, as written in the index: 'Romans
    1:19–20'), and node_refs (how many references the node has in all).

    A 1647 text's node is left out where the PCA text's node is listed too: it is shown only where
    it differs."""
    if kind not in (None, "proof", "text"):
        raise ValueError(f"kind must be proof or text, not {kind!r}")
    found: dict[str, dict] = {}
    for ref in refs:
        for row in _rows(db, ref, kind, categories):
            _add(found, row)
    out = [r for r in found.values() if not (_pca(r["node_id"]) and _pca(r["node_id"]) in found)]
    shelves = {c: i for i, c in enumerate(catalog.category_order())}
    out.sort(key=lambda r: _order(r, shelves))
    for r in out:
        r["cite"] = cite(db, r["node_id"]) + (" (1647)" if _pca(r["node_id"]) else "")
        r["excerpt"] = excerpt(r["text"], r["pos"]) if r["kind"] == "text" else None
        for k in ("text", "seq", "pos", "tags", "category"):
            del r[k]
    return out


def node_footnotes(db: sqlite3.Connection, node_id: str) -> list[tuple[str, Footnote]]:
    """The proof-text footnotes of a node and the nodes under it, in order, as (node ID,
    footnote): read from their text, so whole chapters are there too. [] for a work that isn't a
    standard."""
    n = Q.node(db, node_id)
    work = Q.work(db, n["work_id"] if n else node_id)
    if work is None or not (work["category"] or "").startswith(PROOF_SHELF + "/"):
        return []
    return [(r["id"], f) for r in Q.subtree(db, node_id) for f in footnotes(r["text"] or "")]


def counts(db: sqlite3.Connection, node_ids: list[str]) -> dict[str, int]:
    """How many references each of these nodes has (0 for none)."""
    out = dict.fromkeys(node_ids, 0)
    for i in range(0, len(node_ids), 500):
        part = node_ids[i:i + 500]
        sql = f"SELECT node_id, refs FROM citation_counts WHERE node_id IN ({','.join('?' * len(part))})"
        out.update({nid: n for nid, n in db.execute(sql, part)})
    return out


def _ref(book_ord: int, start: int, stop: int) -> Ref:
    return Ref(BOOKS[book_ord - 1][0], start // 1000, start % 1000, stop // 1000, stop % 1000)


def _share(book_ord: int, start: int, stop: int, lo: int, hi: int) -> float:
    """The share of a cited span's verses that are within lo..hi (chapter*1000 + verse)."""
    inside = _ref(book_ord, max(start, lo), min(stop, hi))
    return bible.verse_count(inside) / bible.verse_count(_ref(book_ord, start, stop))


def in_body(text: str, pos: int) -> int:
    """Where a reference at `pos` is cited in the body of the text: the position of its footnote's
    marker if it is in a footnote (the Fathers' "[^4]: John vi. 44."), else `pos`."""
    line = text.rfind("\n", 0, pos) + 1
    m = _DEF.match(text, line)
    if not m:
        return pos
    mark = re.search(r"\[\^" + re.escape(m.group(1)) + r"\](?!:)", text)
    return mark.start() if mark else pos


def citing(db: sqlite3.Connection, refs: list[Ref], skip_shelves: tuple[str, ...] = ()) -> list[dict]:
    """The nodes that cite a verse in `refs` in their text (kind text), one record per node, for
    weighing how much each says about it (st.index.history): node_id, work_id, work (title),
    author, year, category, refs (the verses cited, as in cited()), hits (how many of the node's
    references are to these verses), weight (the same, each counted by the share of its verses that
    are in `refs`: "Rom. 9:1–29" is a twenty-ninth of a reference to Rom. 9:13), node_refs (how
    many references it has in all), positions (where each
    is in its text: for a reference in a footnote, where the footnote's marker is) and text (the
    node's text). Works on `skip_shelves` are left out."""
    found: dict[str, dict] = {}
    seen: set[tuple[str, int]] = set()
    for ref in refs:
        o, lo, hi = _bounds(ref)
        for row in _rows(db, ref, "text", None):
            if (row["category"] or "").split("/")[0] in skip_shelves:
                continue
            rec = found.get(row["node_id"])
            if rec is None:
                rec = found[row["node_id"]] = {
                    "node_id": row["node_id"], "work_id": row["work_id"], "work": row["work_title"],
                    "author": row["author"], "year": row["year"], "category": row["category"],
                    "refs": [], "hits": 0, "weight": 0.0, "node_refs": row["node_refs"] or 0, "positions": [],
                    "text": row["text"]}
            if (row["node_id"], row["pos"]) in seen:      # the same reference, overlapping two of `refs`
                continue
            seen.add((row["node_id"], row["pos"]))
            at = in_body(row["text"], row["pos"])
            if at not in rec["positions"]:
                rec["positions"].append(at)
            rec["hits"] += 1
            rec["weight"] += _share(row["book_ord"], row["start"], row["stop"], lo, hi)
            span = (row["book_ord"], row["start"], row["stop"])
            if span not in rec["refs"]:
                rec["refs"].append(span)
    for rec in found.values():
        rec["refs"] = [span_text(*span) for span in sorted(rec["refs"])]
        rec["positions"].sort()
        rec["node_refs"] = max(rec["node_refs"], rec["hits"])
    return list(found.values())
