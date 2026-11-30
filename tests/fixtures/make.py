"""Regenerate the fixture library in tests/fixtures/ from the real one.

    uv run python tests/fixtures/make.py

Each fixture work is a pruned copy of a real work: the subtrees listed in KEEP, their
ancestors, and each node's text cut to its first ~WORDS words (page markers kept). Only
public-domain or freely usable texts. The Bible is a few KJV chapters. The tests build an
index from these (tests/conftest.py), so they never need the real data/ or texts/.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from st import catalog
from st.books import read_work, write_work
from st.model import PAGE_MARKER

HERE = Path(__file__).resolve().parent
WORDS = 120

KEEP = {
    "hodge": ["hodge.vol3.part3.ch17.s2"],                      # classic citation, printed pages
    "hc": ["hc.ld1", "hc.ld2"],                                 # confessional (Lord's Days)
    "creeds": ["creeds.apostles", "creeds.nicene"],             # confession shelf, unnumbered
    "wsc1647": ["wsc1647.q1", "wsc1647.q33"],                   # a public-domain alternative (to wsc)
    "calvin_romans": ["calvin_romans.ch8.x9"],                  # commentary sections on verses
    "henry_nt": ["henry_nt.x4.ch8.v26-28", "henry_nt.x4.ch8.v29-30"],   # commentary by chapter
    "spurgeon_mtp": ["spurgeon_mtp.v3.s159"],                   # a sermon on Romans 8:28
}
BIBLE = {"Genesis": [1], "Psalms": [23], "Malachi": [4], "Matthew": [1], "John": [3],
         "Romans": [7, 8, 9], "Revelation of John": [22]}


def trim(text: str) -> str:
    out, n = [], 0
    for p in re.split(r"\n\s*\n", text):
        if PAGE_MARKER.fullmatch(p.strip()):
            out.append(p.strip())
            continue
        if n >= WORDS:
            break
        words = p.split()
        out.append(" ".join(words[: WORDS - n]))
        n += len(words)
    return "\n\n".join(out)


def prune(node, roots: list[str]) -> bool:
    """Keep `node` if it is inside one of `roots` or above one; trim what is kept."""
    inside = any(node.id == r or node.id.startswith(r + ".") for r in roots)
    above = any(r.startswith(node.id + ".") for r in roots)
    if not (inside or above):
        return False
    node.children = [c for c in node.children if prune(c, roots)]
    node.text = trim(node.text)
    return True


def main() -> None:
    books = HERE / "books"
    shutil.rmtree(books, ignore_errors=True)
    for wid, roots in KEEP.items():
        work = read_work(wid)
        work.root.children = [c for c in work.root.children if prune(c, roots)]
        write_work(work, books)
    src = json.loads(catalog.bible_path("kjv").read_text())
    bible = {"translation": src.get("translation", "KJV"), "books": []}
    for b in src["books"]:
        if b["name"] in BIBLE:
            bible["books"].append({"name": b["name"], "chapters": [
                c for c in b["chapters"] if c["chapter"] in BIBLE[b["name"]]]})
    out = HERE / "texts" / catalog.bible_path("kjv").relative_to(catalog.TEXTS)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bible, ensure_ascii=False, indent=0))


if __name__ == "__main__":
    main()
