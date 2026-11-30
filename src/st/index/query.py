"""Read-side queries over data/theology.db: search, outline, read, neighbours, citations."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from st.errors import NotFound, NotReady
from st.index.build import DB_PATH
from st.model import strip_markers

from st import catalog as _catalog

# citation style per work, from catalog.yaml
_CAT = _catalog.entries()
SHORT = {w: e.cite["name"] for w, e in _CAT.items() if e.cite.get("style") == "classic"}
BOOK_ABBR = {w: e.cite["abbr"] for w, e in _CAT.items() if e.cite.get("style") == "classic"}
PDF_PAGED = {w for w, e in _CAT.items() if e.kind == "work" and e.pages == "pdf"}
UNPAGED = {w for w, e in _CAT.items() if e.kind == "work" and e.pages == "none"}


def connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise NotReady("No index yet. Run: st index")
    db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


@dataclass
class Hit:
    node_id: str
    work_id: str
    heading: str
    path: str
    level: str
    words: int
    page: str | None
    snippet: str
    score: float
    cite: str


def _fts_query(q: str) -> str:
    """Plain words are OR'd (BM25 ranks documents with more of them higher);
    quoted phrases and explicit FTS syntax pass through."""
    if re.search(r'"|\b(AND|OR|NOT|NEAR)\b|\*', q):
        return q
    terms = re.findall(r"[\w’']+", q, flags=re.UNICODE)
    terms = [t for t in terms if len(t) > 1]
    return " OR ".join(f'"{t}"' for t in terms) or '""'


def ancestors(db, node_id: str) -> list[sqlite3.Row]:
    rows = []
    cur = db.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
    while cur is not None:
        rows.append(cur)
        cur = db.execute("SELECT * FROM nodes WHERE id=?", (cur["parent_id"],)).fetchone()
    return list(reversed(rows))


def path_str(db, node_id: str) -> str:
    return " › ".join(r["heading"] for r in ancestors(db, node_id))


def cite(db, node_id: str, page: str | None = None) -> str:
    """Citation in the author's own divisions, e.g. 'Hodge, ST III, Ch. XVII § 2, p. 118'."""
    anc = ancestors(db, node_id)
    if not anc:
        return node_id
    wid = anc[0]["work_id"]
    w = db.execute("SELECT * FROM works WHERE id=?", (wid,)).fetchone()
    if is_confessional(w):
        return _cite_confessional(w, anc)
    if w["category"] == "sermons":
        return _cite_sermon(w, anc, page)
    passage = next((r["title"] for r in reversed(anc) if r["level"] == "Passage"), None)
    if passage is None and w["category"] == "commentaries":
        try:          # a section headed by its passage, without CCEL markers ('Daniel 9:24')
            row = db.execute("SELECT span FROM passages WHERE node_id=? AND kind='commentary'",
                             (node_id,)).fetchone()
            passage = row[0] if row and ":" in row[0] else None
        except sqlite3.OperationalError:
            pass
    if passage is not None:
        # a commentary's section on a passage: 'Calvin on Romans 8:28', 'Henry on Acts 1:6–11, p. 1'
        pg = page or anc[-1]["page_start"]
        pgs = f", p. {pg}" if wid not in UNPAGED and pg else ""
        name = SHORT.get(wid) or _surname(w["author"]) or wid
        return f"{name} on {passage}{pgs}"
    parts = []
    for r in anc:
        num = r["number"] or ""
        lvl = r["level"]
        if lvl == "Volume":
            parts.append(num.replace("Volume ", ""))
        elif lvl in ("Chapter", "Part", "Section") and num:
            parts.append(num.replace("Chapter ", "ch. ").replace("Section ", "sec. ").replace("Part ", "Pt "))
        elif lvl == "Part":
            parts.append(f'"{r["title"]}"')
        elif lvl == "§":
            parts.append(num)
        elif num:
            parts.append(num.rstrip("."))
        elif lvl in ("Division", "Study aids", "Glossary", "Appendix"):
            parts.append(f'"{r["title"]}"')
    pg = page or anc[-1]["page_start"]
    pgs = ""
    if wid not in UNPAGED and pg:
        pgs = f", {'pdf ' if wid in PDF_PAGED else ''}p. {pg}"
    name = SHORT.get(wid) or _surname(w["author"]) or wid
    abbr = BOOK_ABBR.get(wid) or w["short"] or ""
    if wid not in SHORT:
        # works added later: every division counts, numbered ones by number, the rest by title
        # ('Henry, Commentary "Romans" ch. V'; 'Calvin, Romans ch. 5 "Romans 5:12-14"')
        parts = []
        for r in anc:
            num = (r["number"] or "").replace("Chapter ", "ch. ").replace("Section ", "sec. ") \
                .replace("Part ", "Pt ").replace("Book ", "Bk ").replace("Lecture ", "Lect. ")
            if num:
                parts.append(num)
            elif r["title"] and r["level"] not in ("Letter",):
                parts.append(f'"{r["title"]}"')
    return f"{name}, {abbr} {' '.join(parts)}{pgs}".replace("  ", " ").replace(" ,", ",")


CATEGORY_ORDER = ["standards/confessions", "standards/catechisms", "standards/church_order",
                  "theology/systematic", "theology/monographs", "commentaries", "reference", "apologetics",
                  "history", "practical", "ministry", "sermons"]


def is_confessional(w) -> bool:
    return (w["category"] or "").startswith("standards")


def _surname(author: str) -> str:
    return author.split(" and ")[0].split(",")[0].split()[-1] if author else ""


def _cite_confessional(w, anc) -> str:
    """'WCF 11.1', 'WSC Q. 33', 'HC Q. 1 (LD 1)', 'Dort I, Rej. 3', 'BC Art. 22', 'The Nicene Creed (381)'."""
    n = anc[-1]
    label = (n["number"] or "").replace("Chapter ", "ch. ").replace("Article ", "Art. ")
    if not label:
        label = f'"{n["title"]}"' if w["short"] else n["title"]
    lds = [r for r in anc if r["level"] == "Lord’s Day"]
    if lds and n["level"] != "Lord’s Day":
        label += f" ({lds[0]['number'].replace('Lord’s Day', 'LD')})"
    return f"{w['short']} {label}".strip()


HEAD_REF = re.compile(r"\(([^()]*\d[^()]*)\)\s*$")     # 'Faith and Regeneration (1 John 5:1)'


def _refs(q: str):
    """The query as Bible references, or None if it isn't one ('1 John 5:1', 'Ps 70')."""
    from st.bible import parse
    if not re.search(r"\d", q):
        return None
    try:
        return parse(q.strip())
    except ValueError:
        return None


def _roman(n: int) -> str:
    out = ""
    for v, r in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out, n = out + r, n - v
    return out


def _ref_query(refs) -> str:
    """FTS phrases for a reference as the books write it: 'Romans 5:12', 'Rom. 5:12', 'Rom. v. 12'."""
    from st.bible import BOOKS, DISPLAY
    abbrs = dict(BOOKS)
    phrases = set()
    for r in refs:
        names = {DISPLAY[r.book], r.book, *abbrs.get(r.book, [])}
        for name in names:
            toks = re.findall(r"\w+", name.lower())
            for ch in (str(r.ch1), _roman(r.ch1)):
                nums = [ch] + ([str(r.v1)] if r.v1 is not None else [])
                phrases.add(" ".join(toks + nums))
    return "text : (" + " OR ".join(f'"{p}"' for p in sorted(phrases)) + ")"


def _overlaps(a, b) -> bool:
    lo = lambda r: (r.ch1, r.v1 or 0)
    hi = lambda r: (r.ch2, r.v2 or 999)
    return a.book == b.book and lo(a) <= hi(b) and lo(b) <= hi(a)


def _text_hits(db, refs, filt: str, fargs: list) -> list[Hit]:
    """Nodes *on* a passage overlapping `refs`: commentary sections and chapters, and sermons
    preached on that text (the passages table, st.index.passages)."""
    from st.index import passages
    try:
        rows = passages.on(db, refs)
    except sqlite3.OperationalError:          # an index built before the passages table
        return []
    out = []
    for r in rows:
        n = db.execute(f"SELECT n.* FROM nodes n WHERE n.id=? {filt}", (r["node_id"], *fargs)).fetchone()
        if not n:
            continue
        what = "on this text" if r["kind"] == "sermon" else "commentary on"
        out.append(Hit(node_id=n["id"], work_id=n["work_id"], heading=n["heading"],
                       path=path_str(db, n["id"]), level=n["level"], words=n["total_words"],
                       page=n["page_start"], snippet=f"{what}: {r['span']}", score=-1e9,
                       cite=cite(db, n["id"])))
    return out


def search(q: str, works: list[str] | None = None, within: str | None = None,
           k_per_work: int = 3, include_apparatus: bool = False,
           categories: list[str] | None = None, tags: list[str] | None = None) -> list[Hit]:
    """Keyword search. A query that is a Bible reference first lists the nodes preached on or
    headed by that passage, then text matches for the reference as a phrase."""
    db = connect()
    refs = _refs(q)
    where = ["chunks_fts MATCH ?"]
    if refs:
        args: list = [_ref_query(refs)]
    else:
        args = [_fts_query(q)]
    if categories and not works and not within:
        cond = " OR ".join("category = ? OR category LIKE ?" for _ in categories)
        where.append(f"n.work_id IN (SELECT id FROM works WHERE {cond})")
        for c in categories:
            args += [c, c + "/%"]
    if tags and not works:
        cond = " OR ".join("(',' || tags || ',') LIKE ?" for _ in tags)
        where.append(f"n.work_id IN (SELECT id FROM works WHERE {cond})")
        args += [f"%,{t},%" for t in tags]
    if works:
        where.append(f"n.work_id IN ({','.join('?' * len(works))})")
        args += works
    if within:
        where.append("(n.id = ? OR n.id LIKE ?)")
        args += [within, within + ".%"]
    if not include_apparatus:
        where.append("n.kind = 'body'")
    text_hits = []
    if refs:
        filt = "".join(f" AND {w}" for w in where[1:])
        per: dict[str, int] = {}
        for h in _text_hits(db, refs, filt, args[1:]):     # -k applies to these too
            if per.get(h.work_id, 0) < k_per_work:
                per[h.work_id] = per.get(h.work_id, 0) + 1
                text_hits.append(h)
    sql = f"""
      SELECT c.node_id, n.work_id, c.page, bm25(chunks_fts, 2.0, 1.0) AS score,
             snippet(chunks_fts, 1, '«', '»', ' … ', 24) AS snip
      FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid
      JOIN nodes n ON n.id = c.node_id
      WHERE {' AND '.join(where)}
      ORDER BY score LIMIT 2000
    """
    best: dict[str, sqlite3.Row] = {}
    seen = {h.node_id for h in text_hits}
    for r in db.execute(sql, args):
        if r["node_id"] in seen:
            continue
        if r["node_id"] not in best:          # rows arrive best-first
            best[r["node_id"]] = r
    per_work: dict[str, int] = {}
    for h in text_hits:                      # heading matches count toward the same -k
        per_work[h.work_id] = per_work.get(h.work_id, 0) + 1
    hits = []
    for r in best.values():
        if per_work.get(r["work_id"], 0) >= k_per_work:
            continue
        per_work[r["work_id"]] = per_work.get(r["work_id"], 0) + 1
        node = db.execute("SELECT * FROM nodes WHERE id=?", (r["node_id"],)).fetchone()
        hits.append(Hit(node_id=r["node_id"], work_id=r["work_id"], heading=node["heading"],
                        path=path_str(db, r["node_id"]), level=node["level"],
                        words=node["total_words"], page=r["page"],
                        snippet=" ".join(r["snip"].split()), score=r["score"],
                        cite=cite(db, r["node_id"], r["page"])))
    if refs and not hits and not text_hits:
        # no source writes the reference exactly so: fall back to the words
        hits = [h for h in search(q.replace(":", " "), works, within, k_per_work, include_apparatus,
                                  categories, tags) if h.node_id not in seen] if q != q.replace(":", " ") else []
    return text_hits + hits


def get(db, node_id: str):
    row = db.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
    if row is None:
        work = db.execute("SELECT * FROM works WHERE id=?", (node_id,)).fetchone()
        if work is None:
            raise NotFound(f"No such node: {node_id}")
    return row


def children(db, node_id: str):
    return db.execute("SELECT * FROM nodes WHERE parent_id=? ORDER BY ord", (node_id,)).fetchall()


def subtree(db, node_id: str):
    return db.execute("SELECT * FROM nodes WHERE id=? OR id LIKE ? ORDER BY seq",
                      (node_id, node_id + ".%")).fetchall()


def works(db):
    rows = db.execute("SELECT * FROM works ORDER BY year, id").fetchall()
    rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    return sorted(rows, key=lambda r: rank.get(r["category"], len(rank)))


def source_line(db, node_id: str) -> str:
    """One readable bullet for a Sources list: author, book, the path of headings, pages."""
    anc = ancestors(db, node_id)
    if not anc:
        raise NotFound(f"No such node: {node_id}")
    w = db.execute("SELECT * FROM works WHERE id=?", (anc[0]["work_id"],)).fetchone()
    path = " › ".join(r["heading"] for r in anc)
    if is_confessional(w):
        return f"*{w['title']}* — {path} ({cite(db, node_id)})"
    n = anc[-1]
    if w["category"] == "sermons":
        return _sermon_source(w, anc)
    pages = ""
    if w["id"] not in UNPAGED and n["page_start"]:
        a, b = n["page_start"], n["page_end"]
        pdf = "pdf " if w["id"] in PDF_PAGED else ""
        pages = f" ({pdf}pp. {a}–{b})" if b and b != a else f" ({pdf}p. {a})"
    return f"{w['author']}, *{w['title']}* — {path}{pages}"


def _cite_sermon(w, anc, page=None) -> str:
    """'Spurgeon, MTP 17, No. 979 II, pdf p. 7'; volumes 1–6 are NPSP (New Park Street Pulpit)."""
    vol = next((r for r in anc if r["level"] == "Volume"), None)
    serm = next((r for r in anc if r["level"] == "Sermon"), None)
    div = next((r for r in anc if r["level"] == "Division"), None)
    vno = int(vol["number"].split()[-1]) if vol else 0
    out = f"{_surname(w['author'])}, {'NPSP' if vno and vno <= 6 else 'MTP'} {vno}" if vol else w["title"]
    if serm:
        out += f", {serm['number']}" + (f" {div['number']}" if div else "")
    pg = page or anc[-1]["page_start"]
    return out + (f", pdf p. {pg}" if pg else "")


def _sermon_source(w, anc) -> str:
    """'C. H. Spurgeon, *Metropolitan Tabernacle Pulpit* 17, No. 991, “The Fourfold Treasure”
    (1 Corinthians 1:30-31), I: Our Spiritual Existence (pdf pp. 1–3)'."""
    from st.ingest.spurgeon import CAPS_RUN, tidy_title
    vol = next((r for r in anc if r["level"] == "Volume"), None)
    serm = next((r for r in anc if r["level"] == "Sermon"), None)
    div = next((r for r in anc if r["level"] == "Division"), None)
    vno = int(vol["number"].split()[-1]) if vol else 0
    book = "New Park Street Pulpit" if vno and vno <= 6 else "Metropolitan Tabernacle Pulpit"
    out = f"{w['author']}, *{book}* {vno}" if vol else f"{w['author']}, *{w['title']}*"
    if serm:
        m = re.match(r"^(.*?)\s*(\([^()]*\d[^()]*\))?$", serm["title"])
        out += f", {serm['number']}, “{m.group(1).strip('“”')}”" + (f" {m.group(2)}" if m.group(2) else "")
    if div:
        def caps_in(src):
            return next((c.group(0) for c in CAPS_RUN.finditer(src)
                         if len(c.group(0).replace(" ", "")) >= 4), None)
        title = div["title"] or ""
        opening = re.sub(r"^\s*[IVXL]+\.\s*", "", strip_markers(div["text"] or "")[:600])  # skip "VIII."
        if caps_in(title):                       # 'Our third point is, THE REASON FOR…'
            label = tidy_title(caps_in(title).strip(" ,;—"))
        elif title and not title.endswith("…"):  # already a clean heading
            label = title
        else:                                    # clipped title: the phrase from the head's own sentence
            caps = caps_in(opening)
            label = tidy_title(caps.strip(" ,;—")) if caps else title
        out += f", {div['number']}: {label}"
    n = anc[-1]
    if n["page_start"]:
        a, b = n["page_start"], n["page_end"]
        out += f" (pdf pp. {a}–{b})" if b and b != a else f" (pdf p. {a})"
    return out


def verses(db, ref, version: str) -> list[sqlite3.Row]:
    """Rows for one parsed Ref in one version."""
    from st.bible import BOOKS
    ord_ = [n for n, _ in BOOKS].index(ref.book) + 1
    lo = ref.ch1 * 1000 + (ref.v1 or 0)
    hi = ref.ch2 * 1000 + (ref.v2 or 999)
    return db.execute("""SELECT chapter, verse, text FROM verses
                         WHERE version=? AND book_ord=? AND chapter*1000+verse BETWEEN ? AND ?
                         ORDER BY chapter, verse""", (version, ord_, lo, hi)).fetchall()


def bible_search(db, q: str, versions: list[str], k: int = 10):
    marks = ",".join("?" * len(versions))
    return db.execute(f"""
      SELECT v.version, v.book, v.chapter, v.verse, v.text, bm25(verses_fts) AS score
      FROM verses_fts JOIN verses v ON v.id = verses_fts.rowid
      WHERE verses_fts MATCH ? AND v.version IN ({marks})
      ORDER BY score LIMIT ?""", [_fts_query(q), *versions, k]).fetchall()


_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-"})


def _norm(s: str) -> str:
    return " ".join(strip_markers(s).translate(_QUOTES).lower().split())


def find(db, q: str, within: str, limit: int = 5, window: int = 120, whole_words: bool = False):
    """Paragraphs inside `within` (a node or a whole work) that contain the query.
    "Quoted phrases" must appear exactly (case, spacing and curly quotes ignored);
    other words must all appear in the paragraph. Words match as prefixes ('predestinat'),
    unless whole_words ('Paris' without 'parish'). Returns (total, [(node_id, page, excerpt)])."""
    from st.model import PAGE_MARKER
    phrases = [_norm(p) for p in re.findall(r'"([^"]+)"', q)]
    words = [w for w in re.findall(r"[\w']+", re.sub(r'"[^"]*"', " ", q).translate(_QUOTES).lower()) if len(w) > 1]
    end = r"(?!\w)" if whole_words else ""
    pats = [re.compile(r"(?<!\w)" + re.escape(w) + end) for w in words]
    pats += [re.compile(r"(?<!\w)" + re.escape(p) + r"(?!\w)") for p in phrases] if whole_words else []
    if not phrases and not pats:
        return 0, []
    rows = (db.execute("SELECT * FROM nodes WHERE kind='body' ORDER BY work_id, seq").fetchall()
            if within == "all" else subtree(db, within))
    if not rows:
        get(db, within)                     # raises "No such node"
        rows = db.execute("SELECT * FROM nodes WHERE work_id=? ORDER BY seq", (within,)).fetchall()
    total, out = 0, []
    for r in rows:
        page = r["page_start"]
        for para in re.split(r"\n\s*\n", r["text"] or ""):
            markers = PAGE_MARKER.findall(para)
            start_page = page
            if markers:
                page = markers[-1]
            n = _norm(para)
            if not n or not all(p in n for p in phrases) or not all(p.search(n) for p in pats):
                continue
            total += 1
            if len(out) >= limit:
                continue
            words_ = strip_markers(para).split()
            if len(words_) > 2 * window:          # cut a window around the first match
                key = phrases[0] if phrases else words[0]
                at = n.find(key)
                i = len(n[:at].split()) if at >= 0 else 0
                lo = max(0, i - window)
                excerpt = ("… " if lo else "") + " ".join(words_[lo:lo + 2 * window]) + " …"
            else:
                excerpt = " ".join(words_)
            out.append((r["id"], start_page, excerpt))
    return total, out
