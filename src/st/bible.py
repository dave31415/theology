"""Public-domain Bibles in texts/bibles/*.json: references, lookup and search.

Sources and licences: texts/bibles/README.md. The verses are loaded into data/theology.db
by `st index`, as the tables `verses` and `verses_fts`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from st.books import ROOT

BIBLES_DIR = ROOT / "texts" / "bibles"

# id, file, label, note
VERSIONS = [
    ("kjv", "KJV.json", "KJV", "King James (Authorized) Version, 1769 text. Used by Hodge and Boyce."),
    ("asv", "ASV.json", "ASV", "American Standard Version, 1901: the American edition of the 1881–85 "
                              "Revised Version. Close to Strong's 'Rev. Vers.'; Berkhof's usual text."),
    ("bsb", "BSB.json", "BSB", "Berean Standard Bible (public domain since 2023): a modern translation."),
    ("svv", "DutSVV.json", "Statenvertaling", "Dutch States Bible (1637): Bavinck's Bible."),
    ("tr", "TR.json", "Greek TR", "Greek New Testament, Textus Receptus (1550/1894), unaccented."),
    ("wlc", "WLC.json", "Hebrew WLC", "Hebrew Old Testament, Westminster Leningrad Codex. Hebrew verse "
                                      "numbering, which differs from English in places (e.g. Mal. 4 = 3:19–24)."),
    # eBible.org VPL files (one verse per line: "ROM 5:12 text")
    ("rv", "ebible/eng-rv/eng-rv_vpl.txt", "RV", "English Revised Version (1885; 1895 ed.): Strong's “Rev. Vers.” itself."),
    ("geneva", "ebible/enggnv/enggnv_vpl.txt", "Geneva", "Geneva Bible (1599): the Bible of the Reformers, Puritans "
                                                        "and Scots before the KJV."),
    ("web", "ebible/engwebp/engwebp_vpl.txt", "WEB", "World English Bible: a modern public-domain translation."),
    ("sblgnt", "ebible/grcsbl/grcsbl_vpl.txt", "Greek SBLGNT", "Greek New Testament, SBL Edition (2010): a modern "
                                                             "critical text, to compare with the TR. CC BY 4.0, "
                                                             "© Society of Biblical Literature and Logos Bible Software."),
    ("lxx", "ebible/grcbrent/grcbrent_vpl.txt", "Greek LXX", "Septuagint (Greek OT, Brenton's text). LXX numbering: "
                                                            "most Psalms are one lower than English (LXX Ps 22 = Ps 23), "
                                                            "and Jeremiah is ordered differently."),
    ("lxx_en", "ebible/eng-Brenton/eng-Brenton_vpl.txt", "LXX (Brenton)", "Brenton's English Septuagint (1844). "
                                                                        "LXX numbering, as for lxx."),
]
LXX = {"lxx", "lxx_en"}

# USFM book codes (eBible), in the same canonical order as BOOKS
USFM = ["GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA", "1KI", "2KI", "1CH", "2CH", "EZR",
        "NEH", "EST", "JOB", "PSA", "PRO", "ECC", "SNG", "ISA", "JER", "LAM", "EZK", "DAN", "HOS", "JOL", "AMO",
        "OBA", "JON", "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL", "MAT", "MRK", "LUK", "JHN", "ACT", "ROM",
        "1CO", "2CO", "GAL", "EPH", "PHP", "COL", "1TH", "2TH", "1TI", "2TI", "TIT", "PHM", "HEB", "JAS", "1PE",
        "2PE", "1JN", "2JN", "3JN", "JUD", "REV"]
# variant codes some eBible files use
USFM_ALIAS = {"EZE": "EZK", "JOE": "JOL", "NAH": "NAM", "SOL": "SNG", "JOH": "JHN", "MAR": "MRK", "JAM": "JAS",
              "PHI": "PHP", "1JO": "1JN", "2JO": "2JN", "3JO": "3JN"}
DEFAULT = ["kjv", "asv", "bsb"]

# canonical order and the abbreviations the authors use
BOOKS: list[tuple[str, list[str]]] = [
    ("Genesis", ["gen", "gn", "ge"]), ("Exodus", ["ex", "exod", "exo"]), ("Leviticus", ["lev", "lv"]),
    ("Numbers", ["num", "numb", "nu", "nm"]), ("Deuteronomy", ["deut", "dt", "deu"]),
    ("Joshua", ["josh", "jos"]), ("Judges", ["judg", "jdg", "jud"]), ("Ruth", ["ru", "rth"]),
    ("I Samuel", ["1 sam", "1 sa", "1 samuel"]), ("II Samuel", ["2 sam", "2 sa", "2 samuel"]),
    ("I Kings", ["1 kings", "1 kgs", "1 ki"]), ("II Kings", ["2 kings", "2 kgs", "2 ki"]),
    ("I Chronicles", ["1 chron", "1 chr", "1 ch"]), ("II Chronicles", ["2 chron", "2 chr", "2 ch"]),
    ("Ezra", ["ezr"]), ("Nehemiah", ["neh"]), ("Esther", ["esth", "est"]), ("Job", ["jb"]),
    ("Psalms", ["ps", "psa", "psalm", "pss"]), ("Proverbs", ["prov", "pr", "prv"]),
    ("Ecclesiastes", ["eccl", "eccles", "ecc", "qoh"]),
    ("Song of Solomon", ["song", "song of songs", "cant", "canticles", "sol", "ss"]),
    ("Isaiah", ["isa", "is"]), ("Jeremiah", ["jer", "je"]), ("Lamentations", ["lam"]),
    ("Ezekiel", ["ezek", "eze", "ezk"]), ("Daniel", ["dan", "dn"]), ("Hosea", ["hos"]),
    ("Joel", ["jl"]), ("Amos", ["am"]), ("Obadiah", ["obad", "ob"]), ("Jonah", ["jon"]),
    ("Micah", ["mic"]), ("Nahum", ["nah"]), ("Habakkuk", ["hab"]), ("Zephaniah", ["zeph", "zep"]),
    ("Haggai", ["hag"]), ("Zechariah", ["zech", "zec"]), ("Malachi", ["mal"]),
    ("Matthew", ["matt", "mt", "mat"]), ("Mark", ["mk", "mar", "mrk"]), ("Luke", ["lk", "luk"]),
    ("John", ["jn", "jno", "joh"]), ("Acts", ["ac", "act"]), ("Romans", ["rom", "ro", "rm"]),
    ("I Corinthians", ["1 cor", "1 co"]), ("II Corinthians", ["2 cor", "2 co"]),
    ("Galatians", ["gal", "ga"]), ("Ephesians", ["eph", "ephes"]), ("Philippians", ["phil", "php"]),
    ("Colossians", ["col"]), ("I Thessalonians", ["1 thess", "1 thes", "1 th"]),
    ("II Thessalonians", ["2 thess", "2 thes", "2 th"]), ("I Timothy", ["1 tim", "1 ti"]),
    ("II Timothy", ["2 tim", "2 ti"]), ("Titus", ["tit"]), ("Philemon", ["philem", "phm", "philemon"]),
    ("Hebrews", ["heb"]), ("James", ["jas", "jam", "jms"]), ("I Peter", ["1 pet", "1 pe", "1 pt"]),
    ("II Peter", ["2 pet", "2 pe", "2 pt"]), ("I John", ["1 john", "1 jn", "1 jno"]),
    ("II John", ["2 john", "2 jn"]), ("III John", ["3 john", "3 jn"]), ("Jude", ["jud"]),
    ("Revelation of John", ["rev", "revelation", "apoc", "re"]),
]
# short display names: "1 Corinthians", "Revelation"
DISPLAY = {name: re.sub(r"^(I{1,3}) ", lambda m: f"{len(m.group(1))} ", name).replace(" of John", "")
           for name, _ in BOOKS}
DISPLAY["Psalms"] = "Psalm"


def _key(s: str) -> str:
    s = s.lower().replace(".", " ")
    s = re.sub(r"^(iii|ii|i|first|second|third|1st|2nd|3rd)\s+",
               lambda m: {"i": "1", "ii": "2", "iii": "3", "first": "1", "second": "2", "third": "3",
                          "1st": "1", "2nd": "2", "3rd": "3"}[m.group(1)] + " ", s)
    s = re.sub(r"^([123])(?=[a-z])", r"\1 ", s)          # "1cor" → "1 cor"
    return " ".join(s.split())


_ALIASES: dict[str, str] = {}
for _name, _abbrs in BOOKS:
    for _a in [_name, DISPLAY[_name], *_abbrs]:
        _ALIASES[_key(_a)] = _name
_ALIASES["jud"] = "Judges"      # ambiguous with Jude; "Jude" itself still resolves to Jude


def book_name(s: str) -> str | None:
    k = _key(s)
    if k in _ALIASES:
        return _ALIASES[k]
    # unique prefix, e.g. "Philipp", "Deuteron"
    hits = {v for a, v in _ALIASES.items() if a.startswith(k) and len(k) >= 3}
    return hits.pop() if len(hits) == 1 else None


@dataclass
class Ref:
    book: str
    ch1: int
    v1: int | None
    ch2: int
    v2: int | None

    def __str__(self) -> str:
        b = DISPLAY[self.book]
        if self.v1 is None:
            return f"{b} {self.ch1}" + (f"–{self.ch2}" if self.ch2 != self.ch1 else "")
        if self.ch2 != self.ch1:
            return f"{b} {self.ch1}:{self.v1}–{self.ch2}:{self.v2}"
        return f"{b} {self.ch1}:{self.v1}" + (f"–{self.v2}" if self.v2 != self.v1 else "")


REF = re.compile(r"""^\s*(?P<book>(?:[123]|i{1,3})?\s*\.?\s*[A-Za-z][A-Za-z .]*?)\s*\.?\s*
                     (?P<rest>\d.*)$""", re.X | re.I)


def parse(ref: str) -> list[Ref]:
    """'Rom. 5:12-21', '1 Cor 13', 'John 3:16, 18; 4:24', 'Gen 1:1-2:3', 'Ps. 23.1'."""
    m = REF.match(ref)
    if not m:
        raise ValueError(f"Not a Bible reference: {ref!r}")
    book = book_name(m.group("book"))
    if not book:
        raise ValueError(f"Unknown book: {m.group('book')!r}")
    out: list[Ref] = []
    ch = None
    for part in re.split(r"\s*;\s*", m.group("rest").replace("–", "-").replace("—", "-")):
        for piece in re.split(r"\s*,\s*", part):
            if not piece:
                continue
            piece = piece.replace(".", ":").rstrip("ab")   # "23.1" → "23:1"; "5a" → "5"
            mm = re.fullmatch(r"(\d+)(?::(\d+))?(?:\s*-\s*(\d+)(?::(\d+))?)?(?:\s*ff?:?)?", piece)
            if not mm:
                raise ValueError(f"Can't read {piece!r} in {ref!r}")
            a, b, c, d = (int(x) if x else None for x in mm.groups())
            if b is None and ch is not None and ":" not in piece and out and out[-1].v1 is not None:
                # "John 3:16, 18" → verse 18 of chapter 3; "3:16-18, 20-22" likewise
                out.append(Ref(book, ch, a, ch, c or a))
                continue
            if b is None:                 # whole chapter(s): "Ps 23", "Isa 52-53"
                ch = c or a
                out.append(Ref(book, a, None, c or a, None))
            elif d is not None:           # "1:1-2:3"
                ch = c
                out.append(Ref(book, a, b, c, d))
            else:                         # "5:12" or "5:12-21"
                ch = a
                out.append(Ref(book, a, b, a, c or b))
    return out


def _vpl_rows(vid: str, path: Path):
    order = {code: i for i, code in enumerate(USFM, 1)}
    names = [name for name, _ in BOOKS]
    line = re.compile(r"^(\w{3}) (\d+):(\d+) (.*)$")
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        m = line.match(raw)
        if not m:
            continue
        code = USFM_ALIAS.get(m.group(1), m.group(1))
        if code not in order:                  # deuterocanonical books
            continue
        text = " ".join(re.sub(r"[\u2e00-\u2e0f\u27e6\u27e7]", "", m.group(4)).split())   # apparatus sigla
        if text:
            i = order[code]
            yield vid, i, names[i - 1], int(m.group(2)), int(m.group(3)), text


def lxx_psalm(ch: int, v: int | None = None) -> int:
    """English (Hebrew) Psalm number → Septuagint number. Ps 9–10 and 114–115 are joined in the
    LXX; 116 and 147 are split."""
    if ch <= 8 or ch >= 148:
        return ch
    if ch in (9, 10):
        return 9
    if ch in (114, 115):
        return 113
    if ch == 116:
        return 114 if (v or 1) <= 9 else 115
    if ch == 147:
        return 146 if (v or 1) <= 11 else 147
    return ch - 1


def load(version: str) -> dict:
    file = next(f for v, f, _, _ in VERSIONS if v == version)
    return json.loads((BIBLES_DIR / file).read_text(encoding="utf-8"))


def verse_rows():
    """(version, book_ord, book, chapter, verse, text) for every verse of every version."""
    order = {name: i for i, (name, _) in enumerate(BOOKS, 1)}
    for vid, file, _, _ in VERSIONS:
        if not (BIBLES_DIR / file).exists():
            continue
        if file.endswith(".txt"):
            yield from _vpl_rows(vid, BIBLES_DIR / file)
            continue
        for b in load(vid)["books"]:
            if b["name"] not in order:     # apocrypha in the Statenvertaling
                continue
            for c in b["chapters"]:
                for v in c["verses"]:
                    text = " ".join(v["text"].split())
                    if text:
                        yield vid, order[b["name"]], b["name"], c["chapter"], v["verse"], text
