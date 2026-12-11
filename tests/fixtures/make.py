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
from st.settings import load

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
    # proof texts and the confession harmony: chapters 1 and 28 (baptism) of the 1647 Westminster
    # Confession, and their counterparts in Savoy and the 1689 (the PCA's text is copyrighted)
    "wcf1647": ["wcf1647.1", "wcf1647.28"],
    "savoy": ["savoy.1", "savoy.29"],
    "lbcf": ["lbcf.1", "lbcf.29"],
}
WHOLE = {"hc", "wcf1647", "savoy", "lbcf"}      # not cut short: their footnotes follow their text
BIBLE = {"Genesis": [1], "Psalms": [23], "Malachi": [4], "Matthew": [1], "John": [3],
         "Romans": [1, 2, 6, 7, 8, 9], "Revelation of John": [22]}
# People (texts/people/): Abraham's family, and everyone data/genealogy.yaml names (st index checks
# them), with only the family links among them and their verses in these chapters (BBCCC).
PEOPLE = {"terah_2841", "abraham_58", "sarah_2473", "hagar_1348", "keturah_1782", "isaac_616",
          "ishmael_630", "haran_1407", "nahor_2143", "medan_1978", "midian_2075", "rebekah_2401",
          "israel_682", "esau_1216", "jacob_683", "joseph_1715", "mary_1938", "heli_1484",
          "jesus_905", "james_719", "joses_1721", "simon_2747", "jude_1756", "joseph_1710"}
PEOPLE_CHAPTERS = {"01011", "01016", "01020", "01021", "01025", "40001", "40013"}
# Cross-references (texts/crossrefs/): the links between verses of the BIBLE chapters, and a few
# from them to verses outside them (not quoted, then)
CROSSREF_OSIS = {"Genesis": "Gen", "Psalms": "Ps", "Malachi": "Mal", "Matthew": "Matt", "John": "John",
                 "Romans": "Rom", "Revelation of John": "Rev"}
PEOPLE_FIELDS = ("personLookup", "displayTitle", "name", "alsoCalled", "gender", "verses", "father",
                 "mother", "partners", "siblings", "halfSiblingsSameFather", "halfSiblingsSameMother")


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


def prune(node, roots: list[str], whole: bool = False) -> bool:
    """Keep `node` if it is inside one of `roots` or above one; trim what is kept."""
    inside = any(node.id == r or node.id.startswith(r + ".") for r in roots)
    above = any(r.startswith(node.id + ".") for r in roots)
    if not (inside or above):
        return False
    node.children = [c for c in node.children if prune(c, roots, whole)]
    if not whole:
        node.text = trim(node.text)
    return True


def main() -> None:
    settings = load()                      # the real library, which the fixtures are cut from
    books = HERE / "books"
    shutil.rmtree(books, ignore_errors=True)
    for wid, roots in KEEP.items():
        work = read_work(wid, settings.books_dir)
        work.root.children = [c for c in work.root.children if prune(c, roots, wid in WHOLE)]
        write_work(work, books)
    src = json.loads((settings.texts / catalog.bible_file("kjv")).read_text())
    bible = {"translation": src.get("translation", "KJV"), "books": []}
    for b in src["books"]:
        if b["name"] in BIBLE:
            bible["books"].append({"name": b["name"], "chapters": [
                c for c in b["chapters"] if c["chapter"] in BIBLE[b["name"]]]})
    out = HERE / "texts" / catalog.bible_file("kjv")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bible, ensure_ascii=False, indent=0))
    people(settings.texts)
    crossrefs(settings.texts)


def crossrefs(texts: Path) -> None:
    """The cross-references among the BIBLE chapters, with their header line; and each fixture
    verse's links outside them with 30 votes or more."""
    chapters = {f"{CROSSREF_OSIS[b]}.{c}" for b, cs in BIBLE.items() for c in cs}
    inside = lambda ref: ref.rsplit(".", 1)[0] in chapters    # noqa: E731
    lines = (texts / "crossrefs" / "OpenBible_Cross-References.tsv").read_text(encoding="utf-8").splitlines()
    keep = [lines[0]]
    for line in lines[1:]:
        f, t, votes = line.split("\t")
        if inside(f) and (all(inside(x) for x in t.split("-")) or int(votes) >= 30):
            keep.append(line)
    dest = HERE / "texts" / "crossrefs"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "OpenBible_Cross-References.tsv").write_text("\n".join(keep) + "\n", encoding="utf-8")


def people(texts: Path) -> None:
    src = texts / "people"
    records = json.loads((src / "Theographic_People.json").read_text())
    keep = {r["id"] for r in records if r["fields"]["personLookup"] in PEOPLE}
    verses = [v for v in json.loads((src / "Theographic_Verses.json").read_text())
              if str(v["fields"].get("verseID", ""))[:5] in PEOPLE_CHAPTERS]
    vids = {v["id"] for v in verses}
    out = []
    for r in records:
        if r["id"] in keep:
            f = {k: r["fields"][k] for k in PEOPLE_FIELDS if k in r["fields"]}
            for k in PEOPLE_FIELDS[5:]:
                if k in f:
                    f[k] = [x for x in f[k] if x in (vids if k == "verses" else keep)]
            out.append({"id": r["id"], "fields": f})
    dest = HERE / "texts" / "people"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "Theographic_People.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    (dest / "Theographic_Verses.json").write_text(json.dumps(
        [{"id": v["id"], "fields": {"verseID": v["fields"]["verseID"]}} for v in verses], indent=0))


if __name__ == "__main__":
    main()
