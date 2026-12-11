"""Bible references (parsing, book names) and the public-domain Bibles in texts/bibles/.

Sources and licences: texts/bibles/README.md. The verses are loaded into data/theology.db
by `st index`, as the tables `verses` and `verses_fts`; reading them back is st.index.scripture
and st.index.query.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from st import catalog
from st.versification import VERSES


# id, file (under texts/bibles/), label, note — files, labels and notes come from catalog.yaml
_ORDER = ["kjv", "asv", "bsb", "svv", "tr", "wlc", "rv", "geneva", "web", "sblgnt", "lxx", "lxx_en"]


@lru_cache(maxsize=1)
def versions() -> list[tuple[str, str, str | None, str | None]]:
    """The Bibles, in display order: (id, file under the texts folder, label, note)."""
    out = []
    for vid in _ORDER:
        e = catalog.bible(vid)
        out.append((vid, catalog.bible_file(vid), e.label, e.note))
    return out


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
    ("Genesis", ["gen", "gn", "ge"]), ("Exodus", ["ex", "exod", "exo"]), ("Leviticus", ["lev", "lv", "levit"]),
    ("Numbers", ["num", "numb", "nu", "nm"]), ("Deuteronomy", ["deut", "dt", "deu"]),
    ("Joshua", ["josh", "jos"]), ("Judges", ["judg", "jdg", "jud"]), ("Ruth", ["ru", "rth"]),
    ("I Samuel", ["1 sam", "1 sa", "1 samuel"]), ("II Samuel", ["2 sam", "2 sa", "2 samuel"]),
    ("I Kings", ["1 kings", "1 kgs", "1 ki"]), ("II Kings", ["2 kings", "2 kgs", "2 ki"]),
    ("I Chronicles", ["1 chron", "1 chr", "1 ch", "1 paralip"]), ("II Chronicles", ["2 chron", "2 chr", "2 ch", "2 paralip"]),
    ("Ezra", ["ezr"]), ("Nehemiah", ["neh"]), ("Esther", ["esth", "est"]), ("Job", ["jb"]),
    ("Psalms", ["ps", "psa", "psalm", "pss", "psal"]), ("Proverbs", ["prov", "pr", "prv"]),
    ("Ecclesiastes", ["eccl", "eccles", "ecc", "qoh"]),
    ("Song of Solomon", ["song", "song of songs", "cant", "canticles", "sol", "ss"]),
    ("Isaiah", ["isa", "is", "isai"]), ("Jeremiah", ["jer", "je"]), ("Lamentations", ["lam"]),
    ("Ezekiel", ["ezek", "eze", "ezk", "ezech", "ez"]), ("Daniel", ["dan", "dn"]), ("Hosea", ["hos", "osee"]),
    ("Joel", ["jl"]), ("Amos", ["am"]), ("Obadiah", ["obad", "ob", "abdias"]), ("Jonah", ["jon"]),
    ("Micah", ["mic"]), ("Nahum", ["nah"]), ("Habakkuk", ["hab"]), ("Zephaniah", ["zeph", "zep"]),
    ("Haggai", ["hag"]), ("Zechariah", ["zech", "zec"]), ("Malachi", ["mal"]),
    ("Matthew", ["matt", "mt", "mat", "matth"]), ("Mark", ["mk", "mar", "mrk"]), ("Luke", ["lk", "luk"]),
    ("John", ["jn", "jno", "joh"]), ("Acts", ["ac", "act"]), ("Romans", ["rom", "ro", "rm"]),
    ("I Corinthians", ["1 cor", "1 co"]), ("II Corinthians", ["2 cor", "2 co"]),
    ("Galatians", ["gal", "ga"]), ("Ephesians", ["eph", "ephes"]), ("Philippians", ["phil", "php", "philip"]),
    ("Colossians", ["col"]), ("I Thessalonians", ["1 thess", "1 thes", "1 th"]),
    ("II Thessalonians", ["2 thess", "2 thes", "2 th"]), ("I Timothy", ["1 tim", "1 ti"]),
    ("II Timothy", ["2 tim", "2 ti"]), ("Titus", ["tit"]), ("Philemon", ["philem", "phm", "philemon"]),
    ("Hebrews", ["heb", "hebr"]), ("James", ["jas", "jam", "jms"]), ("I Peter", ["1 pet", "1 pe", "1 pt"]),
    ("II Peter", ["2 pet", "2 pe", "2 pt"]), ("I John", ["1 john", "1 jn", "1 jno", "1 jo"]),
    ("II John", ["2 john", "2 jn", "2 jo"]), ("III John", ["3 john", "3 jn", "3 jo"]), ("Jude", ["jud"]),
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


def _aliases() -> dict[str, str]:
    """Every name and abbreviation of a book, normalized → the book."""
    out = {_key(a): name for name, abbrs in BOOKS for a in [name, DISPLAY[name], *abbrs]}
    out["jud"] = "Judges"       # ambiguous with Jude; "Jude" itself still resolves to Jude
    return out


_ALIASES = _aliases()


def book_names() -> dict[str, list[str]]:
    """Every way a book may be written in a reference, normalized ("1 cor", "romans"):
    {"aliases": names and abbreviations, "full": full names only}."""
    full = {k for name, _ in BOOKS for k in (name.lower(), DISPLAY[name].lower())}
    return {"aliases": sorted(_ALIASES), "full": sorted(full)}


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


NEW_BOOK = re.compile(r"^(?:[123]|i{1,3})?\s*\.?\s*[A-Za-z]{2}", re.I)    # '1 Cor. 6:17', 'Gal 2:20'


def _piece(piece: str, book: str, ch: int | None, after_verse: bool, ref: str) -> tuple[Ref, int | None]:
    """One piece of a reference ('5:12-21', '23', '18') in `book`, after chapter `ch`. after_verse:
    the piece before it named a verse. Returns the Ref and the chapter that later pieces are in."""
    piece = piece.replace(".", ":").rstrip("ab")   # "23.1" → "23:1"; "5a" → "5"
    mm = re.fullmatch(r"(\d+)(?::(\d+))?(?:\s*-\s*(\d+)(?::(\d+))?)?(?:\s*ff?:?)?", piece)
    if not mm:
        raise ValueError(f"Can't read {piece!r} in {ref!r}")
    a = int(mm.group(1))
    b, c, d = (int(x) if x else None for x in mm.groups()[1:])
    if b is None and ch is not None and ":" not in piece and after_verse:
        # "John 3:16, 18" → verse 18 of chapter 3; "3:16-18, 20-22" likewise
        return Ref(book, ch, a, ch, c or a), ch
    if b is None:                 # whole chapter(s): "Ps 23", "Isa 52-53"
        return Ref(book, a, None, c or a, None), c or a
    if c is not None and d is not None:             # "1:1-2:3"
        return Ref(book, a, b, c, d), c
    return Ref(book, a, b, a, c or b), a           # "5:12" or "5:12-21"


def parse(ref: str) -> list[Ref]:
    """'Rom. 5:12-21', '1 Cor 13', 'John 3:16, 18; 4:24', 'Gen 1:1-2:3', 'Ps. 23.1', and lists that
    change book: 'John 15:5; 1 Cor. 6:17; Gal. 2:20'."""
    m = REF.match(ref)
    if not m:
        raise ValueError(f"Not a Bible reference: {ref!r}")
    book = book_name(m.group("book"))
    if not book:
        raise ValueError(f"Unknown book: {m.group('book')!r}")
    out: list[Ref] = []
    ch = None
    for piece in re.split(r"\s*[;,]\s*", m.group("rest").replace("–", "-").replace("—", "-")):
        if not piece:
            continue
        if NEW_BOOK.match(piece) and not re.fullmatch(r"ff?\.?", piece, re.I):
            out += parse(piece)           # another book: '…; 1 Cor. 6:17'
            book, ch = out[-1].book, out[-1].ch2       # and what follows is in it
            continue
        r, ch = _piece(piece, book, ch, bool(out) and out[-1].v1 is not None, ref)
        out.append(r)
    return out


# Forgiving lookup for a reference typed into the reader (resolve): spelling and spacing are
# repaired here, never in parse(), which also decides what in an answer is linked as Scripture.
def _full_names() -> dict[str, str]:
    """Each book's full names, normalized → the book."""
    out = {_key(a): name for name, _ in BOOKS for a in (name, DISPLAY[name])}
    out[_key("Revelation")] = "Revelation of John"
    out[_key("Song of Songs")] = "Song of Solomon"
    return out


_FULL = _full_names()
ONE_CHAPTER = {"Obadiah", "Philemon", "II John", "III John", "Jude"}
_TYPED = re.compile(r"^\s*((?:[123]\s*)?[a-z][a-z .']*?)\s*(\d.*)?$", re.I)


def _edits(a: str, b: str) -> int:
    """Edit distance, counting two swapped letters as one edit ("jhon" -> "john")."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def guess_book(s: str) -> str | None:
    """The book a misspelled name most likely means ("joihn", "mathew", "philipians",
    "revelations"): the closest full name within a few edits (more for longer names), then the
    closest abbreviation one edit away. None when nothing is close or two books tie."""
    k = _key(s)
    if len(k) < 3:
        return None
    for names, most in ((_FULL, 1 if len(k) <= 5 else 2 if len(k) <= 9 else 3), (_ALIASES, 1)):
        best: dict[str, int] = {}
        for a, book in names.items():
            if abs(len(a) - len(k)) <= most and (n := _edits(k, a)) <= most:
                best[book] = min(n, best.get(book, n))
        if best:
            low = min(best.values())
            hits = [b for b, n in best.items() if n == low]
            return hits[0] if len(hits) == 1 else None
    return None


def _tidy(rest: str) -> str:
    """'3 16' -> '3:16'; 'chapter 3 verse 16', '3v16', '3 vs 16' -> '3:16'. A dash is left alone:
    'John 3-16' is chapters 3 to 16, as in 'Gen 1-3'."""
    r = re.sub(r"\b(?:chapter|chap|ch)\b\.?", " ", rest, flags=re.I)
    r = re.sub(r"\s*(?<![a-z])(?:verses?|vv?|vs|ver)\.?\s*(?=\d)", ":", r, flags=re.I)
    r = re.sub(r"\s*:\s*", ":", r.strip())
    return re.sub(r"^(\d+)\s+(\d+)", r"\1:\2", r)


def _verses_of_one_chapter(refs: list[Ref]) -> list[Ref]:
    """'Jude 3' is verse 3 of Jude's only chapter, not chapter 3."""
    return [Ref(r.book, 1, r.ch1, 1, r.ch2) if r.book in ONE_CHAPTER and r.v1 is None and r.ch2 > 1 else r
            for r in refs]


def resolve(text: str) -> tuple[str, bool] | None:
    """A reference typed into the reader, read forgivingly: (the reference, whether the book name
    was a guess). 'john 3 16', 'jn 3v16', 'joihn 3 16', 'first corinthians 13 4', and a book alone
    ('romans': its first chapter). None if it can't be read as a reference."""
    s = " ".join(text.strip().rstrip(".;,").split())
    s = re.sub(r"\s+\b(?:chapter|chap)\b\.?\s*", " ", s, flags=re.I)     # 'John chapter 3'
    if not s:
        return None
    try:
        return "; ".join(map(str, _verses_of_one_chapter(parse(s)))), False
    except ValueError:
        pass
    m = _TYPED.match(s)
    if not m:
        return None
    named = m.group(1).strip()
    book = book_name(named)
    guessed = book is None
    book = book or guess_book(named)
    if not book:
        return None
    try:
        refs = _verses_of_one_chapter(parse(f"{DISPLAY[book]} {_tidy(m.group(2) or '1')}"))
    except ValueError:
        return None
    return "; ".join(map(str, refs)), guessed


# References in prose: find_refs, for the citation index (st.index.citations). It reads the forms
# the old books print as well as the modern ones, and keeps false references rare:
#   - a book's name starts with a capital letter ("Job", not "job"), and it needs a chapter and a
#     verse ("Mark 2:3", not "Mark 2"), except in a book of one chapter ("Jude 3", "Philem. 12");
#   - the verse must exist (st.versification): "Mar. 25, 1857" is a date, not Mark 25:1857;
#   - an abbreviation after the abbreviated title of another work is part of it ("Hist. Eccl.
#     iii. 5" is Eusebius's Church History).
# A whole chapter ("Romans 8") is never returned: it is only the chapter a later "ver. 5" is in.

# The Online Bible's two- and three-letter abbreviations, which Jamieson-Fausset-Brown and Barnes
# print ("Lu 3:33", "Da 9:24", "Joe 1:4"): read only before chapter:verse in figures, because as
# words they are Latin and French ("De Civ. Dei", "La", "So", "He").
SHORT = {"de": "Deuteronomy", "le": "Leviticus", "da": "Daniel", "ho": "Hosea", "ec": "Ecclesiastes",
         "so": "Song of Solomon", "la": "Lamentations", "ne": "Nehemiah", "es": "Esther", "na": "Nahum",
         "he": "Hebrews", "lu": "Luke", "mr": "Mark", "joe": "Joel"}
# The Vulgate's names for the books of Samuel and Kings, as Aquinas cites them ("3 Kings 8:27").
VULGATE_BOOKS = {"1 kings": "I Samuel", "2 kings": "II Samuel", "3 kings": "I Kings", "4 kings": "II Kings",
                 "1 kgs": "I Samuel", "2 kgs": "II Samuel", "3 kgs": "I Kings", "4 kgs": "II Kings"}
_NOT_AFTER = re.compile(r"\b(?:Hist|Civ|Lib|Hom|Serm|Tract|Comm|Quaest|Expos|Orat|Op|Ep|Epist)\.\s?$")
_NUMERAL = r"(?:[1234]|I{1,3}|First|Second|Third|1st|2nd|3rd|FIRST|SECOND)"
_ROMAN = r"(?:[ivxlc]{1,7}|[IVXLC]{1,7})"
_NAME = r"(?:[A-Z][a-z]{1,14}|[A-Z]{3,14})(?:\s+(?:of|OF)\s+[A-Z][A-Za-z]+)?"


def _range(g: str) -> str:
    """The end of a range, after a verse: '–30' (group g2) or '–2:1' (g2 the chapter, g3 the verse)."""
    return rf"(?:\s?[-–—]\s?(?P<{g}2>\d{{1,3}})(?:(?::|\.(?=\d))(?P<{g}3>\d{{1,3}}))?)?"


_HEAD = re.compile(
    rf"""(?<![\w.])(?P<book>(?:{_NUMERAL}\.?\s?)?{_NAME})\b(?P<dot>\.)?\s?(?:(?:Chapter|chap\.|ch\.)\s)?
    (?:(?P<ch>\d{{1,3}})(?P<sep>\s?:\s?|\.\s?|,\s)(?P<v>\d{{1,3}})[ab]?{_range('v')}
      |(?P<rch>{_ROMAN})(?:\.\s?|,\s?|:\s?)(?P<rv>\d{{1,3}})[ab]?{_range('rv')}
      |(?:(?:v|ver|vs)\.\s?)?(?P<one>\d{{1,3}}|{_ROMAN}(?=\.))
    )(?!\d|\s?:\d)""", re.X)
# What may follow a reference and keep its book: another chapter and verse ("; 4:15–16",
# "; x. 9", "; cf. 4:8", and in the comma style "; 12, 12"), another verse (", 18", " and 18",
# and in the comma style ". 6"), or the end of a list ("&c.", "etc.", "ff.").
_ALSO = r"(?:(?:and|AND|cf\.|comp\.|compare|see|also)\s)?"
_NEXT_CHAPTER = re.compile(rf"(?:\s?[;,]\s?{_ALSO}|\s(?:and|AND)\s)(?:(?P<ch>\d{{1,3}})(?P<sep>\s?:\s?)|(?P<rch>{_ROMAN})\.\s?)"
                           rf"(?P<v>\d{{1,3}})[ab]?{_range('v')}(?![\d:])")
_NEXT_CHAPTER_COMMA = re.compile(rf"\s?;\s?(?P<ch>\d{{1,3}}),\s(?P<v>\d{{1,3}})[ab]?{_range('v')}(?![\d:])")
_NEXT_VERSE = re.compile(rf"(?:\s?,\s?(?:and\s)?|\s(?:and|&)\s)(?P<v>\d{{1,3}})[ab]?{_range('v')}"
                         r"(?![\d:]|\s?[.:]\s?\d|\.?\s[A-Z][a-z])")
_NEXT_VERSE_COMMA = re.compile(rf"\.\s(?P<v>\d{{1,3}}){_range('v')}(?![\d:]|,\s\d|\.?\s[A-Z][a-z])")
_SKIP = re.compile(r"\s?(?:ff?\.|seqq?\.|sqq\.|,?\s?(?:&c|etc)\.)")
# A verse, or chapter and verse, given alone: "ver. 5", "v. 12", "vv. 3–5", "verses 19–23" (in the
# chapter of the reference before it, unless it follows another abbreviation: "Mish. Shekal. v. 1"); "ch. x. 5", "chap. 3:4", "Ib. vi. 46", and "(18:11)" in
# parentheses (in its book).
_ALONE = re.compile(
    rf"""(?<![\w.])(?<![A-Za-z]\.\s)(?<![A-Za-z]\.\s\s)(?:(?:[Vv]er|[Vv]ers|[Vv]s|[Vv]v|[Vv])\.\s?|[Vv]erses?\s)(?P<v>\d{{1,3}}){_range('v')}(?![\d:]|\.\d)
       |(?:(?<![\w.])(?:[Cc]h|[Cc]hap|[Cc]hapter|c|Ib|Ibid)\.?\s{{1,3}}|(?<=\())
        (?:(?P<ch>\d{{1,3}})\s?:\s?|(?P<rch>{_ROMAN})[.,]\s?)(?P<cv>\d{{1,3}}){_range('cv')}(?![\d:])""", re.X)


def roman(s: str) -> int | None:
    """'viii' → 8, 'XC' → 90; None if it isn't a Roman numeral."""
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total, prev = 0, 0
    for ch in reversed(s.lower()):
        if ch not in values:
            return None
        v = values[ch]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total or None


_ORD = {name: i for i, (name, _) in enumerate(BOOKS)}


def exists(book: str, ch: int, v: int | None = None) -> bool:
    """Whether the chapter (and verse) is in the book, in the English numbering."""
    chapters = VERSES[_ORD[book]]
    return 1 <= ch <= len(chapters) and (v is None or 1 <= v <= chapters[ch - 1])


def verse_count(r: Ref) -> int:
    """How many verses a reference spans (a whole chapter: all its verses)."""
    chapters = VERSES[_ORD[r.book]]
    v1 = r.v1 or 1
    v2 = r.v2 if r.v2 is not None else chapters[min(r.ch2, len(chapters)) - 1]
    if r.ch1 == r.ch2:
        return max(v2 - v1 + 1, 1)
    return chapters[r.ch1 - 1] - v1 + 1 + sum(chapters[c - 1] for c in range(r.ch1 + 1, r.ch2)) + v2


def hebrew_psalm(ch: int, v: int) -> tuple[int, int]:
    """A Psalm numbered as in the Septuagint and Vulgate → the English (Hebrew) numbering: the
    inverse of lxx_psalm. Verses are kept (where a title is counted as a verse they may be off)."""
    if ch <= 8 or ch >= 148:
        return ch, v
    if ch == 9:
        return (9, v) if v <= 21 else (10, v - 21)
    if ch == 113:
        return (114, v) if v <= 8 else (115, v - 8)
    if ch in (114, 115):
        return 116, v if ch == 114 else v + 9
    if ch == 146:
        return 147, v
    if ch == 147:
        return 147, v + 11
    return ch + 1, v


@dataclass
class _Reading:
    """How one text cites: its numbering ('vulgate': Aquinas)."""
    vulgate: bool

    def ref(self, book: str, ch: int, v: int, a: str | None, b: str | None) -> Ref | None:
        """book ch:v with the end of its range, if any ('–30': a = '30'; '–2:1': a = '2', b = '1');
        None if it doesn't exist. A range that runs backwards ('3:16–8') is read as its first verse."""
        if self.vulgate and book == "Psalms":
            ch, v = hebrew_psalm(ch, v)
            if a and b:
                a, b = (str(x) for x in hebrew_psalm(int(a), int(b)))
        if not exists(book, ch, v):
            return None
        if a and b:
            c2, v2 = int(a), int(b)
            if c2 > ch and exists(book, c2, v2):
                return Ref(book, ch, v, c2, v2)
            return Ref(book, ch, v, ch, v)
        if a and v < int(a) and exists(book, ch, int(a)):
            return Ref(book, ch, v, ch, int(a))
        return Ref(book, ch, v, ch, v)

    def book(self, name: str, colon: bool) -> str | None:
        k = _key(name)
        if self.vulgate and k in VULGATE_BOOKS:
            return VULGATE_BOOKS[k]
        return _book_named(k) or (SHORT.get(k) if colon else None)


@lru_cache(maxsize=4096)
def _book_named(key: str) -> str | None:
    if key in _ALIASES:
        return _ALIASES[key]
    hits = {v for a, v in _ALIASES.items() if a.startswith(key) and len(key) >= 4}   # 'Malach.', 'Deuteron.'
    return hits.pop() if len(hits) == 1 else None


def _chain(text: str, end: int, book: str, ch: int | None, comma: bool, how: _Reading, out: list) -> int:
    """The references after one that keep its book (and chapter): appended to out. Returns where
    the chain ends."""
    while True:
        m = (_NEXT_CHAPTER_COMMA.match(text, end) if comma else None) or _NEXT_CHAPTER.match(text, end)
        if m and m.groupdict().get("rch") and not re.match(r"\s?[;,]", m.group(0)):
            m = None                               # 'ver. 5 and v. 12': not chapter v
        if m:
            c = int(m.group("ch")) if m.group("ch") else roman(m.group("rch") or "")
            r = how.ref(book, c, int(m.group("v")), m.group("v2"), m.group("v3")) if c else None
            if r:
                out.append((m.start("ch") if m.group("ch") else m.start("rch"), m.end(), r))
                ch, end = r.ch2, m.end()
                continue
        m = _NEXT_VERSE.match(text, end) or (_NEXT_VERSE_COMMA.match(text, end) if comma else None)
        if m and ch:
            r = how.ref(book, ch, int(m.group("v")), m.group("v2"), m.group("v3"))
            if r:
                out.append((m.start("v"), m.end(), r))
                ch, end = r.ch2, m.end()
                continue
        m = _SKIP.match(text, end)
        if m:
            end = m.end()
            continue
        return end


def _alone(c: re.Match, last: tuple[str, int | None], within: str | None, verses_alone: bool,
           how: _Reading) -> Ref | None:
    """The reference a verse alone ('ver. 5') or chapter and verse alone ('ch. x. 5') makes, with
    the book and chapter in force."""
    if c.group("v"):
        if not (last[1] and verses_alone):
            return None
        return how.ref(last[0], last[1], int(c.group("v")), c.group("v2"), c.group("v3"))
    ch = int(c.group("ch")) if c.group("ch") else roman(c.group("rch"))
    return how.ref(within or last[0], ch, int(c.group("cv")), c.group("cv2"), c.group("cv3")) if ch else None


def _headed(m: re.Match, book: str, how: _Reading) -> tuple[Ref | None, int | None]:
    """What a book's name with numbers makes: (a reference, None), or (None, the chapter) for a
    chapter alone, or (None, None) for neither."""
    if m.group("one"):                         # a chapter alone, or a verse of a one-chapter book
        n = int(m.group("one")) if m.group("one").isdigit() else roman(m.group("one"))
        if n and book in ONE_CHAPTER and m.group("one").isdigit() and exists(book, 1, n):
            return Ref(book, 1, n, 1, n), None
        return None, (n if n and exists(book, n) else None)
    if m.group("rch") in ("v", "V") and book in ONE_CHAPTER:         # 'Philem. v. 12': verse 12
        return how.ref(book, 1, int(m.group("rv")), m.group("rv2"), m.group("rv3")), None
    if m.group("ch"):
        if m.group("sep") == ", " and not m.group("dot"):
            return None, None                  # 'Romans 9, 10' is two chapters; 'Rom. 9, 10' a verse
        return how.ref(book, int(m.group("ch")), int(m.group("v")), m.group("v2"), m.group("v3")), None
    ch = roman(m.group("rch"))
    return (how.ref(book, ch, int(m.group("rv")), m.group("rv2"), m.group("rv3")) if ch else None), None


def _paragraph(plain: str, pos: int, stop: int, within: str | None, verses_alone: bool,
               how: _Reading) -> list[tuple[int, int, Ref]]:
    """The references in one paragraph, plain[pos:stop]."""
    start = pos
    last: tuple[str, int | None] | None = (within, None) if within else None    # book and chapter in force
    found: list[tuple[int, int, Ref]] = []
    while pos < stop:
        m = _HEAD.search(plain, pos, stop)
        c = _ALONE.search(plain, pos, m.start() if m else stop) if last else None
        if c and last:
            r = _alone(c, last, within, verses_alone, how)
            pos = c.end()
            if r:
                found.append((c.start(), c.end(), r))
                pos = _chain(plain, c.end(), r.book, r.ch2, False, how, found)
                last = (r.book, found[-1][2].ch2)
            continue
        if not m:
            break
        book = how.book(m.group("book"), bool(m.group("ch")) and ":" in m.group("sep"))
        if not book or _NOT_AFTER.search(plain, max(start, m.start() - 12), m.start()):
            pos = m.start() + 1
            continue
        r, chapter = _headed(m, book, how)
        if chapter:
            last = (book, chapter)
            pos = _chain(plain, m.end(), book, None, False, how, found)    # 'Col. 3 and 4:1-6'
        elif not r:
            pos = m.start() + 1
        else:
            found.append((m.start(), m.end(), r))
            pos = _chain(plain, m.end(), book, r.ch2, bool(m.group("ch")) and m.group("sep") == ", ", how, found)
            last = (book, found[-1][2].ch2)
    return found


def find_refs(text: str, within: str | None = None, verses_alone: bool = True,
              numbering: str = "english") -> list[tuple[int, int, Ref]]:
    """Every reference to verses in `text`, as (start, end, Ref), in order: 'Rom. 8:28', 'Rom.
    viii. 28', 'Eph. 6, 21' (the comma style), 'John 3:16, 18; 4:24', 'Dan. viii. 17; x. 9, 15',
    'Lu 3:33', 'Jude 3'. A verse given alone ('ver. 5', 'v. 12') is in the chapter of the reference
    before it in the same paragraph, and a chapter and verse alone ('ch. x. 5', '(18:11)') in its book.

    within: the book the text is on (a commentary's): a chapter and verse alone are in it.
    verses_alone: False where a verse alone is one of the passage the text is on (a commentary's
    or a sermon's: 'ver. 5'), not of the reference before it. It is False when `within` is given.
    numbering: 'vulgate' for a text that numbers the Psalms and names Samuel and Kings as the
    Vulgate does (Aquinas: 'Ps. 118:105', '3 Kings 8:27'); the references returned are in the
    English numbering. Markdown emphasis is ignored."""
    plain = text.replace("*", " ").replace("_", " ")
    how = _Reading(numbering == "vulgate")
    out: list[tuple[int, int, Ref]] = []
    for para in re.finditer(r"(?:[^\n]|\n(?!\s*\n))+", plain):
        out += _paragraph(plain, para.start(), para.end(), within, verses_alone and not within, how)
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


def load(texts: Path, version: str) -> dict:
    file = next(f for v, f, _, _ in versions() if v == version)
    return json.loads((texts / file).read_text(encoding="utf-8"))


def verse_rows(texts: Path):
    """(version, book_ord, book, chapter, verse, text) for every verse of every version, read from
    the texts folder."""
    order = {name: i for i, (name, _) in enumerate(BOOKS, 1)}
    for vid, file, _, _ in versions():
        if not (texts / file).exists():
            continue
        if file.endswith(".txt"):
            yield from _vpl_rows(vid, texts / file)
            continue
        for b in load(texts, vid)["books"]:
            if b["name"] not in order:     # apocrypha in the Statenvertaling
                continue
            for c in b["chapters"]:
                for v in c["verses"]:
                    text = " ".join(v["text"].split())
                    if text:
                        yield vid, order[b["name"]], b["name"], c["chapter"], v["verse"], text
