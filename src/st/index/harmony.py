"""Confession harmony: the Westminster Standards word by word against the Savoy Declaration (1658),
the 1689 Baptist Confession and their own 1647 text.

Which section corresponds to which is `data/harmony.yaml`, proposed once by `propose` (text
similarity) and checked by hand; `st index` checks it (`build`: every ID exists, none paired twice,
every Savoy and 1689 section paired or listed as added) and puts it in the `harmony` tables, so a
server needs only the index. Each row of the file is a WCF, WLC or WSC section of the American text
with its counterparts; any member of a row can be compared with the others the reader may see (a
library without the American text compares from the 1647).

The diff is on words: punctuation, case, hyphens and quotes are ignored, and the spelling variants
of the editions (VARIANTS: "unexcusable"/"inexcusable", "fullness"/"fulness") taken as the same
word, unless the reader asks to see spelling differences, when every token is compared as written. The label (`kind`) says what sort of
difference it is: identical, wording (similarity ≥ WORDING and no clause of CLAUSE_WORDS or more
added or dropped), changed, or missing (no counterpart).
"""

from __future__ import annotations

import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterable

import yaml

from st import catalog
from st.index import schema
from st.model import strip_markers
from st.paths import ROOT

HARMONY = ROOT / "data" / "harmony.yaml"

# The works compared, as the reader sees them named; the base of every row is the first.
WORKS = {"wcf": "Westminster (American)", "wcf1647": "Original (1647)", "savoy": "Savoy (1658)", "lbcf": "1689 Baptist",
         "wlc": "Westminster (American)", "wlc1647": "Original (1647)", "wsc": "Westminster (American)",
         "wsc1647": "Original (1647)"}
MISSING = {"wcf": "Not in the American text", "wlc": "Not in the American text", "wsc": "Not in the American text",
           "wcf1647": "Not in the 1647 text", "wlc1647": "Not in the 1647 text",
           "wsc1647": "Not in the 1647 text", "savoy": "Not in Savoy", "lbcf": "Not in the 1689"}
ADDED = {"savoy": "Added in Savoy", "lbcf": "Added in the 1689", "wcf1647": "Removed from the American text"}
WORDING = 0.9               # similarity at or above which a difference can be "wording only"
FEW_WORDS = 2               # or so few words differ (a short answer of the catechism)
CLAUSE_WORDS = 5            # a run of this many words added or dropped is a clause: "changed"
LABELS = {"same": "Identical", "wording": "Wording only", "changed": "Changed"}

# Spellings that differ between the editions and mean the same word: each maps to one form.
# (Punctuation, case and hyphens are ignored too, unless the reader asks to see spelling.)
VARIANTS = {
    "unexcusable": "inexcusable", "uncapable": "incapable", "fullness": "fulness", "fulfill": "fulfil",
    "fulfills": "fulfils", "worshiping": "worshipping", "worshiped": "worshipped", "worshiper": "worshipper",
    "worshipers": "worshippers", "willful": "wilful", "willfully": "wilfully", "savior": "saviour",
    "favor": "favour", "favors": "favours", "labor": "labour", "labors": "labours", "neighbor": "neighbour",
    "neighbors": "neighbours", "neighbor's": "neighbour's", "neighbors'": "neighbours'", "honor": "honour",
    "honors": "honours", "honored": "honoured", "honoring": "honouring", "behavior": "behaviour",
    "endeavor": "endeavour", "endeavors": "endeavours", "rigor": "rigour", "color": "colour",
    "pretense": "pretence", "offense": "offence", "offenses": "offences", "defense": "defence",
    "subtilty": "subtlety", "shew": "show", "shewed": "showed", "shewing": "showing", "shewn": "shown",
    "sheweth": "showeth", "judgement": "judgment", "judgements": "judgments", "connexion": "connection",
    "publick": "public", "catholick": "catholic", "inclosed": "enclosed", "intrusted": "entrusted",
    "baptised": "baptized", "baptise": "baptize", "baptising": "baptizing",
}
_VARIANTS = {k.replace("’", "'"): v for k, v in VARIANTS.items()}

_FOOTNOTE_DEF = re.compile(r"^\[\^[^\]\s]+\]:.*$", re.M)
_MARKER = re.compile(r"\[\^[^\]\s]+\]")
# a word with the punctuation around it ('(who', 'itself),'), or punctuation alone
_TOKEN = re.compile(r"\s*[^\w\s]*\w[\w’']*(?:-\w[\w’']*)*[^\w\s]*|\s*[^\w\s]+")
_CAPITALS = re.compile(r"[A-Z][A-Z ,;:.’'-]*\s[A-Z ,;:.’'-]*[A-Z.]")
_CAPITALS_AFTER = re.compile(r"\s+[A-Z][A-Z’'-]+(?:\s*[,;:]?\s+[A-Z][A-Z’'-]+){2,}[\s,;:.]*$")     # the same, run into the end of an answer
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})


def plain(text: str) -> str:
    """A section's own words: without its footnotes, their markers, page markers, emphasis or a
    heading in capitals over it or run into its end (a PDF's WLC Q. 5: "WHAT MAN OUGHT BELIEVE
    GOD")."""
    text = _MARKER.sub("", _FOOTNOTE_DEF.sub("", strip_markers(text))).replace("*", "").replace("\u00ad", "")
    paras = [_CAPITALS_AFTER.sub("", p) for p in re.split(r"\n\s*\n", text) if not _CAPITALS.fullmatch(p.strip())]
    return " ".join(" ".join(paras).split())


def tokens(text: str) -> list[str]:
    """Word tokens, each with the space before it and the punctuation around it (so joining them
    gives the text back)."""
    return _TOKEN.findall(text)


def key(token: str, spelling: bool = False) -> str:
    """What a token is compared by: with `spelling`, exactly as written; otherwise the word alone,
    without its punctuation, hyphens or case, and in one spelling (VARIANTS)."""
    if spelling:
        return token.strip()
    t = token.translate(_QUOTES).lower()
    t = re.sub(r"^[^\w]+|[^\w']+$", "", t.strip()).rstrip("'") if re.search(r"\w", t) else ""
    t = _VARIANTS.get(t, t)
    return t.replace("-", "")


def similarity(a: str, b: str) -> float:
    ka, kb = [key(t) for t in tokens(a)], [key(t) for t in tokens(b)]
    return SequenceMatcher(None, ka, kb, autojunk=False).ratio()


def _words(toks: list[str]) -> int:
    return sum(1 for t in toks if re.search(r"\w", t))


def diff(a: str, b: str, spelling: bool = False) -> dict:
    """The word-level diff from text `a` to text `b`: {kind, similarity, runs: [{op: same|del|ins,
    text}]}. A 'same' run is in `a`'s spelling."""
    ta, tb = tokens(a), tokens(b)
    ka, kb = [key(t, spelling) for t in ta], [key(t, spelling) for t in tb]
    m = SequenceMatcher(None, ka, kb, autojunk=False)
    runs: list[dict] = []

    def add(op: str, toks: list[str]):
        if not toks:
            return
        text = "".join(toks)
        if runs and runs[-1]["op"] == op:
            runs[-1]["text"] += text
        else:
            runs.append({"op": op, "text": text})
    clause, differ = False, 0
    for op, i1, i2, j1, j2 in m.get_opcodes():
        if op == "equal":
            add("same", ta[i1:i2])
            continue
        add("del", ta[i1:i2])
        add("ins", tb[j1:j2])
        da, db = _words(ta[i1:i2]), _words(tb[j1:j2])
        differ += max(da, db)
        clause = clause or abs(da - db) >= CLAUSE_WORDS
    ratio = m.ratio()
    return {"kind": _kind(runs, ratio, clause, differ), "similarity": round(ratio, 3), "runs": _spaced(runs)}


def _kind(runs: list[dict], ratio: float, clause: bool, differ: int) -> str:
    if all(r["op"] == "same" for r in runs):
        return "same"
    if (ratio >= WORDING or differ <= FEW_WORDS) and not clause:
        return "wording"
    return "changed"


def _spaced(runs: list[dict]) -> list[dict]:
    """One space between runs, wherever the tokens had theirs."""
    for i, r in enumerate(runs):
        r["text"] = r["text"].lstrip()
        if i and not re.match(r"[,;:.)\]]", r["text"]):
            r["text"] = " " + r["text"]
    return runs


def text_diff(runs: list[dict]) -> str:
    """The runs as text: [-dropped-]{+added+}."""
    def one(r: dict) -> str:
        if r["op"] == "same":
            return r["text"]
        space = " " if r["text"].startswith(" ") else ""
        a, b = ("[-", "-]") if r["op"] == "del" else ("{+", "+}")
        return f"{space}{a}{r['text'].strip()}{b}"
    return "".join(one(r) for r in runs)


# ---- the file, checked and put in the index

def load(path: Path = HARMONY) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _row_problems(base: str, row: dict, exists, indexed: set[str], known: set[str], seen: dict[str, str]) -> list[str]:
    out = []
    members = [(base.split(".")[0], base)] + [(w, n) for w, n in row.items() if w != "note"]
    for w, n in members:
        if w not in WORKS or w not in known:
            out.append(f"{base}: unknown work {w!r}")
        elif not str(n).startswith(w + "."):
            out.append(f"{base}: {n} is not in {w}")
        elif w in indexed and not exists(n):
            out.append(f"{base}: no such node {n}")
        if n in seen:
            out.append(f"{n} is paired twice ({seen[n]} and {base})")
        seen[n] = base
    if "note" in row and not str(row["note"]).strip():
        out.append(f"{base}: empty note")
    return out


def problems(data: dict, exists, indexed: set[str]) -> list[str]:
    """What is wrong with the file: unknown works, IDs not in the index (of works it has), a
    section paired twice, a Savoy or 1689 section neither paired nor listed as added.
    exists(node_id) -> bool; indexed: the works in the index."""
    out = []
    known = set(catalog.entries())
    seen: dict[str, str] = {}
    for base, row in (data.get("pairs") or {}).items():
        out += _row_problems(base, row or {}, exists, indexed, known, seen)
    for w, ids in (data.get("added") or {}).items():
        if w not in ADDED:
            out.append(f"added: unknown work {w!r}")
            continue
        for n in ids or []:
            if w in indexed and not exists(n):
                out.append(f"added: no such node {n}")
            if n in seen:
                out.append(f"{n} is both paired ({seen[n]}) and added")
            seen[n] = "added"
    return out


def build(db: sqlite3.Connection, path: Path = HARMONY) -> int:
    """Check the file against the nodes (ValueError listing every problem) and write the harmony
    tables. Every section of Savoy and the 1689 must be paired or added. Returns the row count."""
    db.executescript(schema.load("harmony"))
    for table in ("harmony", "harmony_added", "harmony_pairs"):
        sql = f"DELETE FROM {table}"
        db.execute(sql)
    data = load(path) if path.exists() else {}
    select_ids = "SELECT id, work_id, level FROM nodes WHERE work_id IN (%s)" % ",".join("?" * len(WORKS))
    nodes = {nid: (w, level) for nid, w, level in db.execute(select_ids, list(WORKS))}
    indexed = {w for w, _ in nodes.values()}
    found = problems(data, lambda n: n in nodes, indexed)
    placed = {n for row in (data.get("pairs") or {}).values() for k, n in (row or {}).items() if k != "note"}
    placed |= {n for ids in (data.get("added") or {}).values() for n in ids or []}
    for nid, (w, level) in nodes.items():
        if w in ADDED and level == "Section" and nid not in placed:
            found.append(f"{nid} is neither paired nor listed as added")
    if found:
        raise ValueError(f"{path.name}: {len(found)} problem(s):\n" + "\n".join(f"- {p}" for p in found))
    insert = "INSERT INTO harmony VALUES (?,?,?,?)"
    insert_pair = "INSERT INTO harmony_pairs VALUES (?,?,?,?)"
    select_text = "SELECT id, text FROM nodes WHERE id IN (%s)"
    n = 0
    for base, row in (data.get("pairs") or {}).items():
        row = row or {}
        note = row.get("note")
        members = [(base.split(".")[0], base)] + [(w, x) for w, x in row.items() if w != "note"]
        db.executemany(insert, [(base, w, x, note) for w, x in members])
        n += len(members)
        ids = [x for _, x in members if x in nodes]
        select_these = select_text % ",".join("?" * len(ids))
        texts = {i: plain(t or "") for i, t in db.execute(select_these, ids)}
        for i, a in enumerate(ids):           # how each pair differs, both ways: the chapter tables
            for b in ids[i + 1:]:
                d = diff(texts[a], texts[b])
                db.executemany(insert_pair, [(a, b, d["kind"], d["similarity"]), (b, a, d["kind"], d["similarity"])])
    insert_added = "INSERT INTO harmony_added VALUES (?,?)"
    for w, ids in (data.get("added") or {}).items():
        db.executemany(insert_added, [(w, x) for x in ids or []])
    db.commit()
    return n


# ---- reading it

ORDER = ("wcf", "wcf1647", "wlc", "wlc1647", "wsc", "wsc1647", "savoy", "lbcf")


def _text(db: sqlite3.Connection, node_id: str) -> str | None:
    """A node's text, or None if there is none or this connection doesn't show it."""
    sql = "SELECT text FROM nodes WHERE id=?"
    r = db.execute(sql, (node_id,)).fetchone()
    return None if r is None else plain(r[0] or "")


def _row(db: sqlite3.Connection, node_id: str) -> tuple[dict[str, str], str | None] | None:
    """The members of the row a section is in ({work: node}, of works this connection shows) and its
    note; None if it is in none."""
    sql = "SELECT base FROM harmony WHERE node_id=?"
    r = db.execute(sql, (node_id,)).fetchone()
    if r is None:
        return None
    select_row = "SELECT h.work_id, h.node_id, h.note FROM harmony h JOIN nodes n ON n.id = h.node_id WHERE h.base=?"
    rows = db.execute(select_row, (r[0],)).fetchall()
    return {w: n for w, n, _ in rows}, next((note for *_, note in rows if note), None)


def _added(db: sqlite3.Connection, node_id: str) -> str | None:
    sql = "SELECT work_id FROM harmony_added WHERE node_id=?"
    r = db.execute(sql, (node_id,)).fetchone()
    return r[0] if r else None


def _sections(db: sqlite3.Connection, node_id: str) -> list[str]:
    """A chapter's sections that are in the harmony (or the section itself)."""
    sql = ("SELECT n.id FROM nodes n WHERE n.parent_id=? AND (n.id IN (SELECT node_id FROM harmony) "
           "OR n.id IN (SELECT node_id FROM harmony_added)) ORDER BY n.seq")
    return [r[0] for r in db.execute(sql, (node_id,))]


def _sorted(works: Iterable[str]) -> list[str]:
    return sorted(works, key=lambda w: ORDER.index(w) if w in ORDER else len(ORDER))


ALTERNATE = {"wcf": "wcf1647", "wlc": "wlc1647", "wsc": "wsc1647"}   # the 1647 text, for a library without the American


def resolve(db: sqlite3.Connection, node_id: str) -> str:
    """The node to compare from: `node_id`, or, where the American text is missing (an
    answer links `wcf.28.1`), the same section or chapter of the 1647 text."""
    if _text(db, node_id) is not None:
        return node_id
    w = node_id.split(".")[0]
    if w in ALTERNATE:
        row = _row(db, node_id)
        if row and ALTERNATE[w] in row[0]:
            return row[0][ALTERNATE[w]]
        alt = ALTERNATE[w] + node_id[len(w):]                  # a chapter: numbered alike
        if _text(db, alt) is not None:
            return alt
    return node_id


def options(db: sqlite3.Connection, node_id: str) -> list[dict]:
    """What a section or chapter can be compared with, as the reader may see: [{work, label}]. A
    work is offered for all of a confession, so a section it lacks says so ("Not in the 1689")."""
    own = node_id.split(".")[0]
    sql = ("SELECT DISTINCT h2.work_id FROM harmony h1 JOIN harmony h2 ON h2.base = h1.base "
           "JOIN works w ON w.id = h2.work_id WHERE h1.work_id = ?")
    works = {r[0] for r in db.execute(sql, (own,))} - {own}
    return [{"work": w, "label": WORKS[w]} for w in _sorted(works)]


def compare(db: sqlite3.Connection, node_id: str, with_: list[str] | None = None, spelling: bool = False) -> dict:
    """A section against its counterparts in `with_` (default: every one the reader may see), each
    as diff() gives it with its label, the other section and the note; or a chapter, as a table of
    its sections' labels. {id, options, note, comparisons: [...]} or {id, options, sections: [...]}.
    KeyError if the section is in no row."""
    opts = options(db, node_id)
    want = [o["work"] for o in opts if not with_ or o["work"] in with_]
    sections = _sections(db, node_id)
    if sections:                                          # a chapter
        select_kind = "SELECT kind FROM harmony_pairs WHERE a=? AND b=?"
        table = []
        for sid in sections:
            row = _row(db, sid)
            added = _added(db, sid)
            kinds = {}
            for w in want:
                other = row[0].get(w) if row else None
                if other:
                    kinds[w] = db.execute(select_kind, (sid, other)).fetchone()[0]
                else:
                    kinds[w] = "missing"
            table.append({"id": sid, "added": ADDED[added] if added else None,
                          "kinds": {w: LABELS.get(k, MISSING[w]) for w, k in kinds.items()},
                          "kind_ids": kinds})
        return {"id": node_id, "options": opts, "sections": table}
    added = _added(db, node_id)
    if added:
        return {"id": node_id, "options": opts, "note": None, "added": ADDED[added], "comparisons": []}
    row = _row(db, node_id)
    if row is None:
        raise KeyError(node_id)
    members, note = row
    mine = _text(db, node_id) or ""
    out = []
    for w in want:
        other = members.get(w)
        if not other:
            out.append({"work": w, "label": WORKS[w], "id": None, "kind": "missing", "kind_label": MISSING[w],
                        "similarity": 0, "runs": []})
            continue
        d = diff(mine, _text(db, other) or "", spelling)
        out.append({"work": w, "label": WORKS[w], "id": other, **d, "kind_label": LABELS[d["kind"]]})
    return {"id": node_id, "options": opts, "note": note, "comparisons": out}


def overview(db: sqlite3.Connection) -> dict:
    """Where the confessions differ: each chapter of the WCF (the American text, or the 1647 for a
    reader who can't see it) with a section that changed or is missing in another, how many in
    each, and the notes; then the sections Savoy and the 1689 add, by chapter."""
    base = "wcf" if _text(db, "wcf.1.1") is not None else "wcf1647"
    sql = "SELECT id, heading FROM nodes WHERE work_id=? AND level='Chapter' ORDER BY seq"
    chapters = []
    for cid, heading in db.execute(sql, (base,)).fetchall():
        t = compare(db, cid)
        counts: dict[str, dict[str, int]] = {}
        for sec in t["sections"]:
            for w, k in sec["kind_ids"].items():
                if k in ("changed", "missing"):
                    counts.setdefault(w, {"changed": 0, "missing": 0})[k] += 1
        notes = []
        for sec in t["sections"]:
            row = _row(db, sec["id"])
            if row and row[1]:
                notes.append({"id": sec["id"], "note": row[1]})
        if counts or notes:
            chapters.append({"id": cid, "heading": heading, "sections": len(t["sections"]),
                             "counts": {w: counts[w] for w in _sorted(counts)}, "notes": notes})
    select_added = ("SELECT a.work_id, a.node_id, p.id, p.heading FROM harmony_added a JOIN nodes n ON n.id = a.node_id "
                    "JOIN nodes p ON p.id = n.parent_id ORDER BY a.work_id, n.seq")
    added: dict[tuple[str, str], dict] = {}
    for w, nid, pid, heading in db.execute(select_added):
        if w == "wcf1647" and base == "wcf1647":
            continue
        added.setdefault((w, pid), {"work": w, "label": ADDED[w], "chapter": pid, "heading": heading,
                                    "ids": []})["ids"].append(nid)
    return {"base": base, "works": {w: WORKS[w] for w in ("wcf1647", "savoy", "lbcf")} if base == "wcf"
            else {w: WORKS[w] for w in ("savoy", "lbcf")}, "chapters": chapters, "added": list(added.values())}


# ---- proposing the pairs (once; then checked by hand)

def propose(db: sqlite3.Connection, base_work: str = "wcf", others: Iterable[str] = ("wcf1647", "savoy", "lbcf"),
            floor: float = 0.35) -> tuple[dict, dict]:
    """Pairs proposed by text similarity: each section of `base_work` with the most similar
    section of each other work, one to one, best first; below `floor`, none. Returns (pairs,
    added): pairs {base: {work: (node, similarity)}}, added {work: [unpaired sections]}."""
    def sections(w: str) -> dict[str, str]:
        sql = "SELECT id, text FROM nodes WHERE work_id=? AND level IN ('Section', 'Question') ORDER BY seq"
        return {nid: plain(t or "") for nid, t in db.execute(sql, (w,))}
    base = sections(base_work)
    pairs: dict[str, dict] = {b: {} for b in base}
    added: dict[str, list[str]] = {}
    for w in others:
        other = sections(w)
        kb = {b: [key(t) for t in tokens(x)] for b, x in base.items()}
        ko = {o: [key(t) for t in tokens(x)] for o, x in other.items()}
        scores = []
        for b in base:
            m = SequenceMatcher(None, autojunk=False)
            m.set_seq2(kb[b])
            for o in other:
                m.set_seq1(ko[o])
                if m.real_quick_ratio() < floor or m.quick_ratio() < floor:
                    continue
                r = m.ratio()
                if r >= floor:
                    scores.append((r, b, o))
        used_b: set[str] = set()
        used_o: set[str] = set()
        for r, b, o in sorted(scores, reverse=True):
            if b in used_b or o in used_o:
                continue
            pairs[b][w] = (o, round(r, 3))
            used_b.add(b)
            used_o.add(o)
        added[w] = [o for o in other if o not in used_o]
    return pairs, added
