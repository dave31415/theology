"""The confession harmony: the Westminster Standards word by word against their 1647 text, the
Savoy Declaration (1658) and the 1689 Baptist Confession (st harmony, /api/harmony).

Which section corresponds to which is data/harmony.yaml: proposed by text similarity
(`st harmony --propose`), then checked by hand. `st index` checks every ID in
it, stopping if one isn't a node, and puts it in the index: `harmony` has one group per WCF
section (or catechism question), its rows the section and each counterpart; a section with no WCF
counterpart is a group alone. `harmony_notes` holds the file's short notes on a chapter's
substantive differences, and `harmony_spelling` its spelling variants.

The diff is computed when asked for, with difflib on word tokens (punctuation tokens apart, curly
and straight quotes alike), compared case-blind, after the spelling list and with , ; : . alike, so
'unexcusable' and 'inexcusable', 'Church' and 'church' or a colon for a semicolon don't drown out
real changes (`show_spelling` shows them all).
Each counterpart gets a label:

  Identical      the same words
  Wording only   similarity >= 0.9 and no run of 3 or more words added, dropped or changed
  Changed        anything else
  Not in X       no counterpart in that text
  Added in X     (the base's label) a section with no Westminster counterpart

Whose text is the base: the PCA's WCF, WLC and WSC; for a reader who doesn't see them (they are
under copyright, st.licence), their 1647 text."""

from __future__ import annotations

import re
import sqlite3
import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

import yaml

from st import licence
from st.cite import cite
from st.index import schema
from st.index.database import Connection, IndexDb
from st.model import strip_markers
from st.paths import ROOT

FILE = ROOT / "data" / "harmony.yaml"
# the works compared, by Westminster standard, the standard first
FAMILIES = {"wcf": ("wcf", "wcf1647", "savoy", "lbcf"), "wlc": ("wlc", "wlc1647"), "wsc": ("wsc", "wsc1647")}
NAMES = {"wcf": "the Westminster Confession", "wlc": "the Larger Catechism", "wsc": "the Shorter Catechism",
         "wcf1647": "the 1647 text", "wlc1647": "the 1647 text", "wsc1647": "the 1647 text",
         "savoy": "Savoy", "lbcf": "the 1689"}
OLD = ("wcf1647", "wlc1647", "wsc1647")
# st harmony --with, /api/harmony?with=
WITH = {"all": None, "savoy": ("savoy",), "lbcf": ("lbcf",), "1689": ("lbcf",), "1647": OLD,
        "wcf1647": OLD, "wlc1647": OLD, "wsc1647": OLD}
WORDING_ONLY = 0.9          # similarity at or above which a section changed in wording only…
CLAUSE = 3                  # …if no run of this many words or more was added or dropped

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-"})
_CLOSE = re.compile(r"[,;:.?!)\]'\"]")


def family(work: str) -> str | None:
    return next((f for f, ws in FAMILIES.items() if work in ws), None)


# ---- The diff --------------------------------------------------------------------------------------

def plain(text: str) -> str:
    """A section's own words: no headings, footnotes, markers, page markers or emphasis."""
    t = re.sub(r"^\[\^[^\]]+\]:.*$", "", text or "", flags=re.M)
    t = re.sub(r"\[\^[^\]]+\]", "", strip_markers(t))
    t = re.sub(r"^#+ .*$", "", t, flags=re.M).replace("*", "")
    t = re.sub(r"(?:\s+(?:[A-Z]{2,}|[,.;:])){3,}\s*$", "", t)     # a heading run into the text ('WHAT MAN OUGHT …')
    return " ".join(t.split())


# written as one word or two in different editions: one token either way
_TWO_WORDS = re.compile(r"\b(for ever|can not|any thing|every thing|some thing|no where|to wit|him self|them selves)\b", re.I)


def tokens(text: str) -> list[str]:
    t = _TWO_WORDS.sub(lambda m: m.group(1).replace(" ", "\u00a0"), plain(text).translate(_QUOTES))
    return [tok.replace("\u00a0", " ") for tok in re.findall(r"[\w’'\u00a0]+(?:-[\w’']+)*|[^\w\s\u00a0]", t)]


def join(toks: list[str]) -> str:
    """Tokens as text: a space before each word, none before closing punctuation or after an
    opening bracket."""
    out = ""
    for t in toks:
        if out and not _CLOSE.fullmatch(t) and not out.endswith(("(", "[")):
            out += " "
        out += t
    return out


@dataclass
class Diff:
    label: str                  # Identical | Wording only | Changed
    ratio: float                # similarity, 0–1
    runs: list[dict]            # [{op: same | del | ins, text}]: del only in the base, ins only in the other


def _key(t: str, spelling: dict[str, str]) -> str:
    """What a token is compared as: case, hyphens, spelling and the kind of stop set aside."""
    if t in ",;:.":
        return ","                      # the editions punctuate differently throughout
    t = re.sub(r"[- ]", "", t.lower())  # 'fore-ordained' = 'foreordained', 'for ever' = 'forever'
    return spelling.get(t, t)


def _words(toks: list[str]) -> int:
    return sum(t[0].isalnum() for t in toks)


def _spaced(runs: list[tuple[str, list[str]]]) -> list[dict]:
    """The runs as text, each but the first with the space before it."""
    out: list[dict] = []
    for i, (op, toks) in enumerate(runs):
        text = join(toks)
        if i and not _CLOSE.fullmatch(toks[0]) and not out[-1]["text"].endswith(("(", "[")):
            text = " " + text
        out.append({"op": op, "text": text})
    return out


def diff(base: str, other: str, spelling: dict[str, str], show_spelling: bool = False) -> Diff:
    """Word-level comparison of two sections' texts (node text, Markdown). The runs with op same
    or ins give the other's text; same or del, the base's words (same runs are in the other's
    spelling and punctuation)."""
    a, b = tokens(base), tokens(other)
    if show_spelling:
        sm = SequenceMatcher(None, a, b, autojunk=False)
    else:
        sm = SequenceMatcher(None, [_key(t, spelling) for t in a], [_key(t, spelling) for t in b], autojunk=False)
    runs: list[tuple[str, list[str]]] = []

    def add(op: str, toks: list[str]):
        if toks and runs and runs[-1][0] == op:
            runs[-1][1].extend(toks)
        elif toks:
            runs.append((op, list(toks)))
    longest = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        old, new = a[i1:i2], b[j1:j2]
        if tag == "equal":
            add("same", new)
            continue
        # punctuation alone added or dropped isn't a change of wording: the other's is shown
        if show_spelling or _words(old):
            add("del", old)
        add("ins" if show_spelling or _words(new) else "same", new)
        longest = max(longest, _words(old), _words(new))
    ratio = sm.ratio()
    label = ("Identical" if all(op == "same" for op, _ in runs) else
             "Wording only" if ratio >= WORDING_ONLY and longest < CLAUSE else "Changed")
    return Diff(label, round(ratio, 3), _spaced(runs))


def as_text(runs: list[dict]) -> str:
    """The runs on one line: '[-only in the base-]{+only in the other+}'."""
    def one(r: dict) -> str:
        if r["op"] == "same":
            return r["text"]
        lead = " " if r["text"].startswith(" ") else ""
        return f"{lead}[-{r['text'].strip()}-]" if r["op"] == "del" else f"{lead}{{+{r['text'].strip()}+}}"
    return "".join(one(r) for r in runs)


# ---- Building the tables from data/harmony.yaml ---------------------------------------------------

def _order(nid: str) -> list:
    return [int(p) if p.isdigit() else p for p in re.split(r"[.q]", nid) if p]


class _Check:
    """Collects the file's problems while its groups are read. A node of a work the index hasn't
    at all (the PCA's texts in the test library) is passed over."""

    def __init__(self, have: set[str], present: set[str]):
        self.have, self.present = have, present
        self.seen: set[str] = set()
        self.problems: list[str] = []

    def take(self, nid: str, where: str, work: str | None = None) -> bool:
        w = nid.split(".", 1)[0]
        if w not in self.present:
            return False
        if work and w != work:
            self.problems.append(f"{where}: {nid} is not in {work}")
        if nid not in self.have:
            self.problems.append(f"{where}: no node {nid}")
        if nid in self.seen:
            self.problems.append(f"{where}: {nid} is paired twice")
        self.seen.add(nid)
        return True


def _pairs(data: dict, check: _Check) -> list[list[str]]:
    groups = []
    for base, others in (data.get("pairs") or {}).items():
        group = [base] if check.take(base, base) else []
        for work, nid in (others or {}).items():
            if work not in NAMES:
                check.problems.append(f"{base}: unknown work {work!r}")
            elif nid and check.take(nid, base, work):
                group.append(nid)
        if group:
            groups.append(group)
    return groups


def _numbered(data: dict, check: _Check) -> list[list[str]]:
    groups = []
    for work, other in (data.get("numbered") or {}).items():
        ids = {n for n in check.have if n.split(".", 1)[0] in (work, other)}
        for q in sorted({n.split(".", 1)[1] for n in ids}, key=_order):
            group = [n for n in (f"{work}.{q}", f"{other}.{q}") if n in ids]
            for n in group:
                check.take(n, f"numbered ({work})")
            groups.append(group)
    return groups


def _groups(data: dict, have: set[str], present: set[str]) -> tuple[list[list[str]], list[str]]:
    """The file's groups of corresponding nodes, and what's wrong with it."""
    check = _Check(have, present)
    groups = _pairs(data, check) + _numbered(data, check)
    for work, ids in (data.get("added") or {}).items():
        groups += [[nid] for nid in ids or [] if check.take(nid, f"added ({work})", work)]
    return groups, check.problems


def _notes(data: dict, problems: list[str]) -> list[tuple]:
    notes = []
    for chapter, by_work in (data.get("chapters") or {}).items():
        m = re.fullmatch(r"(wcf)\.(\d+)|(wlc|wsc)\.q(\d+)", str(chapter))
        if not m:
            problems.append(f"chapters: {chapter} is not a chapter of the Confession (wcf.N) or a question (wlc.qN)")
            continue
        for work, note in (by_work or {}).items():
            if work not in NAMES:
                problems.append(f"chapters: {chapter}: unknown work {work!r}")
            notes.append((m.group(1) or m.group(3), int(m.group(2) or m.group(4)), work, " ".join(str(note).split())))
    return notes


def build(db: sqlite3.Connection, file: Path = FILE) -> int:
    """Check data/harmony.yaml (or `file`) against the nodes and put it in the harmony tables:
    ValueError, naming them, if any of its IDs isn't a node or a section is paired twice. Returns
    the number of groups."""
    db.executescript(schema.load("harmony"))
    for sql in ("DELETE FROM harmony", "DELETE FROM harmony_notes", "DELETE FROM harmony_spelling"):
        db.execute(sql)
    if not file.exists():
        return 0
    data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    works = sorted({w for ws in FAMILIES.values() for w in ws})
    select_nodes = f"SELECT id, work_id FROM nodes WHERE work_id IN ({','.join('?' * len(works))})"
    have_rows = db.execute(select_nodes, works).fetchall()
    groups, problems = _groups(data, {i for i, _ in have_rows}, {w for _, w in have_rows})
    notes = _notes(data, problems)
    if problems:
        raise ValueError(f"{file.name}: " + "; ".join(problems[:20]))
    insert_harmony = "INSERT INTO harmony VALUES (?,?,?)"
    db.executemany(insert_harmony, [(g, nid.split(".", 1)[0], nid)
                                    for g, group in enumerate(groups, 1) for nid in group])
    insert_notes = "INSERT INTO harmony_notes VALUES (?,?,?,?)"
    db.executemany(insert_notes, notes)
    insert_spelling = "INSERT OR REPLACE INTO harmony_spelling VALUES (?,?)"
    db.executemany(insert_spelling, [(str(a).lower(), str(b).lower())
                                     for a, b in (data.get("spelling") or {}).items()])
    return len(groups)


# ---- Reading ---------------------------------------------------------------------------------------

def _has(db: sqlite3.Connection) -> bool:
    sql = "SELECT 1 FROM sqlite_master WHERE name='harmony'"
    return db.execute(sql).fetchone() is not None


def spelling(db: sqlite3.Connection) -> dict[str, str]:
    sql = "SELECT variant, form FROM harmony_spelling"
    return {v: f for v, f in db.execute(sql)} if _has(db) else {}


def _group(db: sqlite3.Connection, node_id: str, allowed: set[str]) -> list[tuple[str, str, str]]:
    """The members of node_id's group this reader may see, (work, node, text), in FAMILIES order."""
    sql = """SELECT h.work, h.node, n.text FROM harmony h JOIN nodes n ON n.id = h.node
             WHERE h.grp = (SELECT grp FROM harmony WHERE node = ?)"""
    order = [w for ws in FAMILIES.values() for w in ws]
    rows = (tuple(r) for r in db.execute(sql, (node_id,)) if r[0] in allowed)
    return sorted(rows, key=lambda r: order.index(r[0]))


def _reading(db: Connection) -> tuple[Connection, set[str]]:
    """What the harmony reads, and the works in it this reader may see. A work hidden only because
    the reader sees another text of it (the 1647 Confession beside the PCA's) is still compared;
    one they may not be shown (the PCA's, to anyone but the owner) isn't."""
    works = {w for ws in FAMILIES.values() for w in ws}
    hidden: frozenset[str] = db.hidden
    allowed = works - {w for w in hidden if not licence.may_serve(w)}
    full = IndexDb(db.path).connect() if hidden & allowed else db
    sql = "SELECT id FROM works"
    return full, allowed & {r[0] for r in full.execute(sql)}


def _chapter(node_id: str) -> int | None:
    """The chapter of a confession's section, or a catechism question's number: what notes are
    kept by."""
    m = re.match(r"[a-z0-9]+\.(\d+)\.|[a-z0-9]+\.q(\d+)$", node_id)
    return int(m.group(1) or m.group(2)) if m else None


def _cite(db: sqlite3.Connection, node_id: str) -> str:
    return cite(db, node_id) + (" (1647)" if node_id.split(".", 1)[0] in OLD else "")


def _neighbours(db: sqlite3.Connection, node_id: str) -> tuple[str | None, str | None]:
    """The sections before and after node_id in its own work that are in the harmony."""
    before = """SELECT n.id FROM nodes n JOIN harmony h ON h.node = n.id
                WHERE n.work_id = (SELECT work_id FROM nodes WHERE id = ?)
                  AND n.seq < (SELECT seq FROM nodes WHERE id = ?) ORDER BY n.seq DESC LIMIT 1"""
    after = """SELECT n.id FROM nodes n JOIN harmony h ON h.node = n.id
               WHERE n.work_id = (SELECT work_id FROM nodes WHERE id = ?)
                 AND n.seq > (SELECT seq FROM nodes WHERE id = ?) ORDER BY n.seq LIMIT 1"""
    b = db.execute(before, (node_id, node_id)).fetchone()
    a = db.execute(after, (node_id, node_id)).fetchone()
    return (b[0] if b else None, a[0] if a else None)


def compare(db: Connection, node_id: str, with_: str = "all", show_spelling: bool = False) -> dict | None:
    """node_id's section beside its counterparts, as runs to draw; None if it isn't in the
    harmony or isn't shown to this reader. `with_`: all, savoy, lbcf (or 1689) or 1647.

    {node_id, family, base: {work, name, node_id, cite, text, label}, notes: [{work, name, note}],
     others: [{work, name, node_id | None, cite, label, ratio, runs}], prev, next}
    (prev and next: the base's neighbouring sections in the harmony)."""
    if with_ not in WITH or not _has(db):
        return None
    db, shown = _reading(db)
    rows = _group(db, node_id, shown)
    fam = family(rows[0][0]) if rows else None
    if fam is None:
        return None
    by_work = {r[0]: r for r in rows}
    base = by_work.get(fam) or by_work.get(fam + "1647") or rows[0]
    # added: no Westminster text in the group at all (one this reader doesn't see still counts)
    members = "SELECT work FROM harmony WHERE grp = (SELECT grp FROM harmony WHERE node = ?)"
    added = not {w for w, in db.execute(members, (node_id,))} & {fam, fam + "1647"}
    wanted = WITH[with_] or FAMILIES[fam]
    words = spelling(db)
    others: list[dict] = []
    for work in FAMILIES[fam]:
        if work in (base[0], fam) or work not in wanted or work not in shown:
            continue
        r = by_work.get(work)
        if r is None:
            if not added:
                others.append({"work": work, "name": NAMES[work], "node_id": None, "cite": None,
                               "label": f"Not in {NAMES[work]}", "ratio": 0.0, "runs": []})
            continue
        d = diff(base[2], r[2], words, show_spelling)
        others.append({"work": work, "name": NAMES[work], "node_id": r[1], "cite": _cite(db, r[1]),
                       "label": d.label, "ratio": d.ratio, "runs": d.runs})
    notes = []
    chapter = _chapter(base[1])
    if chapter is not None and not added:
        sql = "SELECT work, note FROM harmony_notes WHERE family=? AND chapter=? ORDER BY rowid"
        for w, n in db.execute(sql, (fam, chapter)):
            # a note on the 1647 text is about the PCA's revision: only beside the PCA's text
            if w in wanted and w in shown and (w not in OLD or base[0] == fam):
                notes.append({"work": w, "name": NAMES[w], "note": n})
    prev, nxt = _neighbours(db, base[1])
    return {
        "node_id": node_id, "family": fam,
        "base": {"work": base[0], "name": NAMES[base[0]], "node_id": base[1], "cite": _cite(db, base[1]),
                 "text": join(tokens(base[2])),
                 "label": f"Added in {NAMES[base[0]]}" if added else None},
        "notes": notes, "others": others, "prev": prev, "next": nxt,
    }


def overview(db: Connection) -> list[dict]:
    """The Confession chapter by chapter, each section's label against each other text: the table
    of what changed where. [{chapter, title, sections: [{node_id, cite, labels: {work: label}}]}]"""
    if not _has(db):
        return []
    db, shown = _reading(db)
    sql = """SELECT n.id, n.work_id, p.id, p.heading FROM harmony h
             JOIN nodes n ON n.id = h.node JOIN nodes p ON p.id = n.parent_id
             WHERE n.work_id IN ('wcf', 'wcf1647') ORDER BY n.seq"""
    rows = [r for r in db.execute(sql) if r[1] in shown]
    base_work = "wcf" if "wcf" in shown else "wcf1647"
    words = spelling(db)
    chapters: dict[str, dict] = {}
    for nid, work, parent, heading in rows:
        if work != base_work:
            continue
        group = {r[0]: r for r in _group(db, nid, shown)}
        labels = {}
        for other in FAMILIES["wcf"][1:]:
            if other == base_work or other not in shown:
                continue
            r = group.get(other)
            labels[other] = diff(group[base_work][2], r[2], words).label if r else f"Not in {NAMES[other]}"
        ch = chapters.setdefault(parent, {"chapter": parent, "title": heading, "sections": []})
        ch["sections"].append({"node_id": nid, "cite": _cite(db, nid), "labels": labels})
    return list(chapters.values())


# ---- Proposing the alignment (run once; the file is then checked by hand) -------------------------

def propose(db: sqlite3.Connection) -> dict:
    """Pairs proposed by similarity: each WCF section with the most similar section within three
    chapters in each other confession, each section used once, best first; sections left over are
    'added'. {pairs: {wcf node: {work: node}}, added: {work: [node]}, scores: {(a, b): ratio}}"""
    sql = "SELECT id, text FROM nodes WHERE work_id=? AND level='Section' ORDER BY seq"
    mine = db.execute(sql, ("wcf",)).fetchall()
    pairs: dict[str, dict] = {p: {} for p, _ in mine}
    added: dict[str, list[str]] = {}
    scores: dict[tuple[str, str], float] = {}
    for work in ("wcf1647", "savoy", "lbcf"):
        theirs = db.execute(sql, (work,)).fetchall()
        toks = {i: [x.lower() for x in tokens(t)] for i, t in theirs}
        cand = []
        for p, t in mine:
            pt = [x.lower() for x in tokens(t)]
            for i, tt in toks.items():
                if abs((_chapter(i) or 0) - (_chapter(p) or 0)) > 3:
                    continue
                sm = SequenceMatcher(None, pt, tt, autojunk=False)
                if sm.real_quick_ratio() >= 0.2 and sm.quick_ratio() >= 0.3:
                    cand.append((sm.ratio(), p, i))
        used: set[str] = set()
        for score, p, i in sorted(cand, reverse=True):
            if score >= 0.35 and work not in pairs[p] and i not in used:
                used.add(i)
                pairs[p][work] = i
                scores[(p, i)] = score
        added[work] = [i for i, _ in theirs if i not in used]
    return {"pairs": pairs, "added": added, "scores": scores}


def write_proposal(db: sqlite3.Connection, out=sys.stdout) -> None:
    got = propose(db)
    out.write("# Proposed by st.index.harmony.propose: check every pair by hand.\npairs:\n")
    for p, others in got["pairs"].items():
        bits = ", ".join(f"{w}: {i}" for w, i in others.items())
        low = [f"{i} {got['scores'][(p, i)]:.2f}" for i in others.values() if got["scores"][(p, i)] < 0.6]
        out.write(f"  {p}: {{{bits}}}" + (f"   # low: {', '.join(low)}" if low else "") + "\n")
    out.write("added:\n")
    for w, ids in got["added"].items():
        out.write(f"  {w}: [{', '.join(ids)}]\n")

