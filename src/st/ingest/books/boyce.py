"""James Petigru Boyce, Abstract of Systematic Theology (1887). PDF, no outline.

Structure: 42 chapters, found from "CHAPTER N: TITLE" lines in the body.
Where a chapter has all-capitals Roman-numeral headings ("II. ALMOST
UNIVERSAL BELIEF IN GOD; ITS SOURCES."), those become Section nodes.
No printed page numbers: pages are cited as PDF pages.
"""

from __future__ import annotations

import re
from pathlib import Path

from st.ingest.pdf import Head, assemble, finish, normalize, page_texts
from st.ingest.books.berkhof import _tidy_caps
from st.model import Node, Work, roman_to_int

FILE = "Boyce_SystematicTheology.pdf"
CHAPTER = re.compile(r"^\s*CHAPTER\s+([IVXL]+)\s*[:.]\s*(.*)$", re.I)
SECTION = re.compile(r"^([IVX]+)\.\s+([A-Z][A-Z ;,'’\-]{6,}\.?)$")
TOC_PAGES = 2


def build(texts_dir: Path) -> Work:
    pages = [normalize(t) for t in page_texts(texts_dir / FILE)]
    root = Node(id="boyce", level="Work", title="Abstract of Systematic Theology")
    heads: list[Head] = []
    last = 0
    chapter: Node | None = None
    for p in range(TOC_PAGES + 1, len(pages) + 1):
        lines = pages[p - 1].split("\n")
        for j, line in enumerate(lines):
            m = CHAPTER.match(line)
            if m:
                n = roman_to_int(m.group(1))
                if n == last + 1:
                    title = m.group(2).strip()
                    # wrapped chapter title
                    nxt = lines[j + 1].strip() if j + 1 < len(lines) else ""
                    if nxt.isupper() and len(nxt) > 3 and not SECTION.match(nxt):
                        title += " " + lines[j + 1].strip()
                    chapter = Node(id=f"boyce.ch{n}", level="Chapter", number=f"Chapter {m.group(1).upper()}",
                                   title=_tidy_caps(title), page_start=str(p))
                    root.children.append(chapter)
                    heads.append(Head(p, line.strip() if title == m.group(2).strip()
                                      else line.strip() + " " + lines[j + 1].strip(), chapter))
                    last = n
                continue
            s = SECTION.match(line.strip())
            if s and chapter is not None:
                sec = Node(id=f"{chapter.id}.s{roman_to_int(s.group(1))}", level="Section",
                           number=s.group(1), title=_tidy_caps(s.group(2)), page_start=str(p))
                if any(c.id == sec.id for c in chapter.children):
                    continue
                chapter.children.append(sec)
                heads.append(Head(p, line.strip(), sec))
    texts, missing = assemble(pages, heads, len(pages) + 1)
    for h, t in zip(heads, texts):
        h.payload.text = finish(t)
    flat = [h.payload for h in heads]
    for i, n in enumerate(flat):
        desc = {d.id for d in n.walk()}
        nxt = next((m for m in flat[i + 1:] if m.id not in desc), None)
        n.page_end = nxt.page_start if nxt else str(len(pages))
    if missing:
        print(f"boyce: headings not found: {missing[:8]}")
    if last != 42:
        print(f"boyce: expected 42 chapters, found {last}")
    return Work(
        id="boyce", author="James Petigru Boyce", title="Abstract of Systematic Theology", year=1887,
        tradition="Baptist (Calvinistic)", levels=["Chapter", "Section"], file_level="Chapter", root=root,
        page_note="PDF page numbers; this PDF does not carry the 1887 printed pagination.",
    )
