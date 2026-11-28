"""A. H. Strong, Systematic Theology (1907; Judson Press, 3 vols in 1), reflowed ebook PDF.

The PDF outline only has Parts and Chapters, but the book's own detailed
table of contents (PDF pages 6–28) lists every heading down to lettered
points. The tree is built from that table of contents, and each heading is
then located in the body text in order.

Structure: Part > Chapter > [Section] > I. > [First division] > 1. > A.
Print page numbers appear inline as "[pg 467]" and become page markers.
"""

from __future__ import annotations

import re
from pathlib import Path

from st.ingest.pdf import _keys, _match_len, finish, normalize, outline, page_texts
from st.model import Node, Work, roman_to_int

FILE = "Strong_Systematic-Theology.pdf"
TOC_PAGES = range(6, 29)        # 1-based, inclusive of 28
BODY = (38, 3317)               # first body page, first index page

PATTERNS = [
    ("Part", re.compile(r"^Part ([IVX]+)\.\s*(.*)$")),
    ("Chapter", re.compile(r"^Chapter ([IVX]+)\.\s*(.*)$")),
    ("Section", re.compile(r"^Section ([IVX]+)\.\s*[—-]+\s*(.*)$")),
    ("Division", re.compile(r"^(First|Second|Third|Fourth|Fifth|Sixth) [Dd]ivision\.\s*[—-]+\s*(.*)$")),
    ("Topic", re.compile(r"^([IVXL]+)\.\s+(.*)$")),
    ("Point", re.compile(r"^(\d+)\.\s+(.*)$")),
    ("Subpoint", re.compile(r"^([A-H])\.\s+(.*)$")),
    ("Subpoint", re.compile(r"^(\d+(?:st|nd|rd|d|th))\.\s+(.*)$")),
]
RANK = {"Part": 0, "Chapter": 1, "Section": 2, "Topic": 3, "Division": 4, "Point": 5, "Subpoint": 6}
PG = re.compile(r"\[pg (\d+)\]")


def parse_toc(pages: list[str]) -> list[tuple[str, str, str, str]]:
    """[(level, number, title, full heading line)] from the printed contents."""
    entries: list[list[str]] = []
    for p in TOC_PAGES:
        for line in pages[p - 1].split("\n"):
            s = line.strip()
            if not s or s in ("Contents", "Preface") or PG.fullmatch(s):
                continue
            for level, pat in PATTERNS:
                m = pat.match(s)
                if m:
                    entries.append([level, m.group(1), m.group(2), s])
                    break
            else:
                if entries:   # wrapped line
                    entries[-1][2] += " " + s
                    entries[-1][3] += " " + s
    return [tuple(e) for e in entries]


def build(texts_dir: Path) -> Work:
    pages = [normalize(t) for t in page_texts(texts_dir / FILE)]
    toc = parse_toc(pages)

    # Build the tree. Parts IV and VI each appear twice ("Continued"): merge.
    root = Node(id="strong", level="Work", title="Systematic Theology")
    stack: list[Node] = [root]
    seq: list[tuple[Node, str]] = []      # nodes in reading order with heading text
    by_id: dict[str, Node] = {}
    for level, num, title, line in toc:
        title = title.strip().rstrip(".")
        while len(stack) > 1 and RANK[stack[-1].level] >= RANK[level]:
            stack.pop()
        parent = stack[-1]
        if level == "Part":
            nid = f"strong.part{roman_to_int(num)}"
            node = by_id.get(nid)
            if node is None:
                node = Node(id=nid, level="Part", number=f"Part {num}",
                            title=re.sub(r"\s*\(Continued\)$", "", title).rstrip("."))
                root.children.append(node)
                by_id[nid] = node
            stack = [root, node]
            seq.append((node, line))
            continue
        seg = {"Chapter": f"ch{roman_to_int(num)}", "Section": f"sec{roman_to_int(num)}",
               "Topic": f"t{roman_to_int(num)}", "Division": f"div{num.lower()}",
               "Point": f"p{num}", "Subpoint": f"{num.lower()}"}[level]
        nid = f"{parent.id}.{seg}"
        k = 2
        while nid in by_id:      # the contents occasionally repeat a number
            nid = f"{parent.id}.{seg}x{k}"
            k += 1
        number = {"Chapter": f"Chapter {num}", "Section": f"Section {num}", "Division": f"{num} division",
                  "Topic": f"{num}", "Point": f"{num}", "Subpoint": f"{num}"}[level]
        node = Node(id=nid, level=level, number=number, title=title)
        parent.children.append(node)
        by_id[nid] = node
        stack.append(node)
        seq.append((node, line))

    # Locate each heading in the body, in order.
    lines: list[str] = []
    for p in range(BODY[0], BODY[1]):
        lines += pages[p - 1].split("\n")
    # Chapter boundaries come from the PDF outline; other headings are
    # searched for in order within their chapter.
    line_of_page: dict[int, int] = {}
    n_ = 0
    for p in range(BODY[0], BODY[1]):
        line_of_page[p] = n_
        n_ += len(pages[p - 1].split("\n"))
    ch_items = [it for it in outline(texts_dir / FILE) if it.title.startswith(("Chapter", "Part"))]
    ch_seq = [k for k, (n, _) in enumerate(seq) if n.level in ("Part", "Chapter")]
    if len(ch_items) != len(ch_seq):
        raise ValueError(f"strong: outline has {len(ch_items)} parts/chapters, contents has {len(ch_seq)}")
    anchor_of = {k: line_of_page[it.page] for k, it in zip(ch_seq, ch_items)}
    anchors = sorted(anchor_of.values()) + [len(lines)]
    starts: list[tuple[int, int] | None] = []
    pos = 0
    missing = []
    for k, (node, line) in enumerate(seq):
        found = None
        if k in anchor_of:
            pos = anchor_of[k]
            limit = min(len(lines), pos + 80)
        else:
            limit = next((a for a in anchors if a > pos), len(lines))
        for key in _keys(line):
            for i in range(pos, limit):
                n = _match_len(lines, i, key)
                if n:
                    found = (i, n)
                    break
            if found:
                break
        if found is None and k in anchor_of:
            found = (anchor_of[k], 0)
        if found:
            pos = found[0] + found[1]
        else:
            missing.append(node.id)
        starts.append(found)

    # Text of each node runs to the next found heading; missing ones stay empty.
    found_idx = [k for k, s in enumerate(starts) if s]
    last_pg = None
    for j, k in enumerate(found_idx):
        node = seq[k][0]
        i, n = starts[k]
        end = starts[found_idx[j + 1]][0] if j + 1 < len(found_idx) else len(lines)
        raw = "\n".join(lines[i + n:end])
        pgs = PG.findall(raw)
        node.page_start = last_pg or (pgs[0] if pgs else None)
        if pgs:
            last_pg = pgs[-1]
        node.page_end = last_pg
        raw = PG.sub(lambda m: f"\n<!-- p.{int(m.group(1))} -->\n", raw)
        node.text = finish(raw)
    for n in root.walk():
        if n.page_start:
            n.page_start = str(int(n.page_start))
        if n.page_end:
            n.page_end = str(int(n.page_end))
    for n in root.walk():     # parents span their children
        if n.children:
            ps = [int(c.page_start) for c in n.walk() if c.page_start]
            pe = [int(c.page_end) for c in n.walk() if c.page_end]
            if ps:
                n.page_start = str(min(ps))
            if pe:
                n.page_end = str(max(pe))
    if missing:
        print(f"strong: {len(missing)} of {len(seq)} headings not found, e.g. {missing[:8]}")
    return Work(
        id="strong", author="Augustus Hopkins Strong", title="Systematic Theology", year=1907,
        tradition="Baptist (Calvinistic)",
        levels=["Part", "Chapter", "Section", "Topic (I.)", "Division", "Point (1.)", "Subpoint (A.)"],
        file_level="Chapter", root=root,
        page_note="Print-edition page numbers (Judson Press, 1907, one-volume pagination), from inline [pg N] markers.",
    )
