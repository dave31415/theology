"""Finding Scripture references in running prose: find_refs(text).

st.bible.parse() reads a string that *is* a reference. This finds the references inside an
author's sentences, in the forms the old books use, for the citation index (st.index.citations):

  Rom. 8:28   Rom. viii. 28   Matt. vii. 22, 23   Ps. xl. 6, 4; xlviii. 1, 8   1 Cor 15:22–28
  Heb. 2:17–18; 4:15–16   John 3:16, 18   Rom. 10:5, 6:9   Joh 6:38 (JFB)   *Isa. liii. 1*
  then, in the same paragraph: ver. 5, vv. 5–7, v. 12, verse 3 (the last reference's chapter),
  ch. 9:4, chap. ix. 4 (its book)

Only references that name verses are kept: a whole chapter ("Romans 8") isn't a citation of
each of its verses, and leaving chapters out also leaves out most false matches ("Mark 3",
"John 1" as names). To keep the rest rare: a book's name must start with a capital, must be one
st.bible knows (a name, an abbreviation, or an unambiguous start of one), and every verse must
exist (CHAPTERS and, when given, the verse counts of the index's KJV).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

from st import bible

# chapters in each book (st.bible.BOOKS order), to refuse "Rom. 17:3"
CHAPTERS = dict(zip([name for name, _ in bible.BOOKS], [
    50, 40, 27, 36, 34, 24, 21, 4, 31, 24, 22, 25, 29, 36, 10, 13, 10, 42, 150, 31, 12, 8, 66, 52, 5,
    48, 12, 14, 3, 9, 1, 4, 7, 3, 3, 3, 2, 14, 4,
    28, 16, 24, 21, 28, 16, 16, 13, 6, 6, 4, 4, 5, 3, 6, 4, 3, 1, 13, 5, 5, 3, 5, 1, 1, 1, 22]))
MAX_VERSE = 176                                  # Psalm 119, when no verse counts are given

ROMAN = r"[ivxlc]{1,8}"
NUM = r"\d{1,3}"
END = r"(?!\w|:\d)"                              # a reference may be followed by ':' ('Hab. 3:16: When I…')
RANGE = rf"(?:\s*[-–—]\s*(?P<to>{NUM})(?:\s*[:.]\s*(?P<to_v>{NUM}))?)?"
# A book: an optional numeral, then a capitalised word ('Rom', 'Romans', 'Joh', 'Song of Solomon')
BOOK = (r"(?P<book>(?:(?:[123]|I{1,3}|First|Second|Third|1st|2nd|3rd)\s*\.?\s*)?"
        r"[A-Z][a-z]{1,13}(?:\s+of\s+(?:Solomon|Songs))?)")


def _patterns(comma: bool) -> dict[str, re.Pattern]:
    """The patterns, in the usual style or, with `comma`, where ', ' parts chapter and verse
    ('Gal. 3, 13': Hodge on Ephesians, the Lutheran confessions)."""
    cv = r"(?::|\.(?=\d)|,\s*)" if comma else r"(?::|\.(?=\d))"
    chapter_verse = rf"(?:(?P<ch>{NUM})\s*{cv}\s*(?P<v>{NUM})|(?P<rch>{ROMAN})\s*[.,]\s*(?P<rv>{NUM}))"
    return {
        # the book, then chapter and verse: Arabic ('8:28', '8.28'), or a Roman chapter ('viii. 28',
        # 'viii, 28'); a one-chapter book may give the verse alone ('Jude 3')
        "first": re.compile(rf"(?<![\w.]){BOOK}\.?\s*(?:{chapter_verse}|(?P<one>{NUM})(?![\d:.]\d))[ab]?{RANGE}{END}"),
        # what follows a reference and keeps its book: '; 4:15–16', '; xlviii. 1', ', 6:9' (a chapter)
        "next_chapter": re.compile(rf"\s*[;,]\s*(?:and\s+)?{chapter_verse.replace('[.,]', '[.]')}{RANGE}{END}"),
        # ', 18', ', 20–22', 'and 23' (a verse in its chapter)
        "next_verse": re.compile(rf"\s*(?:,|,?\s*and|&)\s*(?P<v>{NUM})[ab]?{RANGE}(?![\w:.]\d|\w)"),
        # later in the paragraph: 'ver. 5', 'vv. 5-7', 'v. 12', 'verse 3' (the last reference's
        # chapter); 'ch. 9:4', 'chap. ix. 4' (its book); '(19:24' (Easton: the last reference's book)
        "verse_word": re.compile(rf"(?<![\w.])(?:vers?|vv?|verses?|vs)\.?\s+(?P<v>{NUM})[ab]?{RANGE}{END}"),
        "chapter_word": re.compile(rf"(?<![\w.])(?:ch|chap|chapter)\.?\s+{chapter_verse}{RANGE}{END}", re.I),
        "bare": re.compile(rf"(?<=\()\s*(?P<ch>{NUM}):(?P<v>{NUM}){RANGE}{END}"),
    }


PATTERNS = {False: _patterns(False), True: _patterns(True)}
NEXT_BOOK = re.compile(r"\s*\.?\s*[A-Z][a-z]")      # ', 1 Cor. 2:9': the '1' starts a book
PARAGRAPH = re.compile(r"\n\s*\n")
ABBREVIATION = re.compile(r"\b[A-Z][a-z]{0,8}\.\s*$")   # just before 'v. 1': 'Ber. v. 1' isn't a verse
COLON_STYLE = re.compile(r"\b[A-Z][a-z]+\.? \d{1,3}:\d")
COMMA_STYLE = re.compile(r"\b[A-Z][a-z]+\.? \d{1,3}, \d")


def comma_style(text: str) -> bool:
    """Does this text part chapter and verse with a comma ('Rom. 15, 30') more often than a colon?"""
    commas = len(COMMA_STYLE.findall(text))
    return commas > 0 and commas > len(COLON_STYLE.findall(text))


def roman(s: str) -> int | None:
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total, prev = 0, 0
    for c in reversed(s.lower()):
        v = values[c]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total or None


Exists = Callable[[str, int, int], bool]


def plausible(book: str, ch: int, v: int) -> bool:
    """Without verse counts: the chapter is in the book, and the verse is no more than the longest."""
    return 1 <= ch <= CHAPTERS[book] and 1 <= v <= MAX_VERSE


def _book(name: str) -> str | None:
    return bible.book_name(name)


def _chapter(m: re.Match) -> int | None:
    return int(m["ch"]) if m["ch"] else roman(m["rch"]) if m["rch"] else None


def _ref(book: str, ch: int, v: int, m: re.Match, exists: Exists) -> bible.Ref | None:
    """The reference in `book`, chapter `ch`, from verse `v` to the match's range, if it exists."""
    to = int(m["to"]) if m["to"] else None
    if to is not None and m["to_v"]:
        ch2, v2 = to, int(m["to_v"])                # '1:1-2:3'
    else:
        ch2, v2 = ch, to if to is not None else v
    if not exists(book, ch, v) or (ch2, v2) < (ch, v) or not exists(book, ch2, v2):
        return None
    return bible.Ref(book, ch, v, ch2, v2)


def find_refs(text: str, exists: Exists = plausible, comma: bool | None = None) -> list[tuple[int, int, bible.Ref]]:
    """Every verse reference in `text`: (start, end, Ref), in order. A follow-on ('; 4:15', ', 18',
    'ver. 5') keeps the book, and chapter, of the reference before it in the same paragraph.
    comma: read 'Gal. 3, 13' as chapter and verse (by default, if the text mostly writes them so)."""
    p = PATTERNS[comma_style(text) if comma is None else comma]
    out: list[tuple[int, int, bible.Ref]] = []
    for a, b in _paragraphs(text):
        out += _in_paragraph(text, a, b, exists, p)
    return out


def _paragraphs(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for m in PARAGRAPH.finditer(text):
        yield start, m.start()
        start = m.end()
    yield start, len(text)


Found = tuple[int, int, bible.Ref]


class _Paragraph:
    """One paragraph of `text`, read from left to right (find_refs)."""

    def __init__(self, text: str, start: int, end: int, exists: Exists, p: dict[str, re.Pattern]):
        self.text, self.start, self.end, self.exists, self.p = text, start, end, exists, p
        self.found: dict[re.Pattern, tuple[int, re.Match | None]] = {}   # pattern -> (searched from, match)

    def search(self, pat: re.Pattern, pos: int) -> re.Match | None:
        """pat's next match from pos; a later search reuses one that is still ahead."""
        frm, hit = self.found.get(pat, (self.end + 1, None))
        if frm > pos or (hit is not None and hit.start() < pos):
            hit = pat.search(self.text, pos, self.end)
            self.found[pat] = (pos, hit)
        return hit

    def refs(self) -> list[Found]:
        out: list[Found] = []
        last: tuple[str, int] | None = None          # book and chapter of the last reference
        pos = self.start
        while pos < self.end:
            step = self.next(pos, last)
            if step is None:
                break
            hit, book, r, pos = step
            if r is None:
                continue
            out.append((hit.start(), hit.end(), r))
            more, last, pos = self.follow_ons(book, r.ch2, hit.end())
            out += more
        return out

    def next(self, pos: int, last: tuple[str, int] | None) -> tuple[re.Match, str, bible.Ref | None, int] | None:
        """The next reference from pos: (its match, its book, the Ref or None if it isn't one,
        where to go on from). None when there are no more."""
        p = self.p
        m = p["first"].search(self.text, pos, self.end)
        later = [x for x in (self.search(p["verse_word"], pos), self.search(p["chapter_word"], pos),
                             self.search(p["bare"], pos)) if x] if last else []
        w = min(later, key=lambda x: x.start()) if later else None
        if w and last and (not m or w.start() < m.start()):     # 'ver. 5', 'ch. 9:4' or '(19:24' first
            if ABBREVIATION.search(self.text, max(self.start, w.start() - 12), w.start()):
                return w, last[0], None, w.end()                 # 'Ber. v. 1': a chapter of another book
            ch = last[1] if w.re is p["verse_word"] else _chapter(w)
            return w, last[0], _ref(last[0], ch, int(w["v"] or w["rv"]), w, self.exists) if ch else None, w.end()
        if not m:
            return None
        book = _book(re.sub(r"\s+", " ", m["book"]))
        if not book or (m["one"] and CHAPTERS.get(book) != 1):
            return m, "", None, m.start() + 1
        ch = 1 if m["one"] else _chapter(m)
        return m, book, _ref(book, ch, int(m["one"] or m["v"] or m["rv"]), m, self.exists) if ch else None, m.end()

    def follow_ons(self, book: str, ch: int, at: int) -> tuple[list[Found], tuple[str, int], int]:
        """'; 4:15–16', ', 18' after a reference: in its book (and chapter). Returns them, the last
        book and chapter, and where they end."""
        out: list[Found] = []
        while True:
            c = self.p["next_chapter"].match(self.text, at, self.end)
            n = None if c else self.p["next_verse"].match(self.text, at, self.end)
            if n and not n["to"] and int(n["v"]) <= 3 and NEXT_BOOK.match(self.text, n.end(), self.end):
                n = None                                         # ', 1 Cor. 2:9'
            if c:
                r = _ref(book, _chapter(c) or 0, int(c["v"] or c["rv"]), c, self.exists)
            elif n:
                r = _ref(book, ch, int(n["v"]), n, self.exists)
            else:
                break
            f = c or n
            if not r or f is None:
                break
            out.append((f.start(), f.end(), r))
            ch, at = r.ch2, f.end()
        return out, (book, ch), at


def _in_paragraph(text: str, start: int, end: int, exists: Exists, p: dict[str, re.Pattern]) -> list[Found]:
    return _Paragraph(text, start, end, exists, p).refs()
