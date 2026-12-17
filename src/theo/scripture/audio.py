"""Recorded readings for the Bible reader: Bob Souer's reading of the BSB, one MP3 per chapter,
from OpenBible.com (texts/audio/bsb_souer/, support files in catalog.yaml). A chapter is offered
when the catalog lists its file and the file is here: so far, John.

Adding a book's recordings:
- Find its files in https://openbible.com/audio/souer/ (every chapter of the Bible is there,
  named BSB_<book number>_<abbreviation>_<chapter>.mp3, e.g. BSB_45_Rom_008.mp3; the book number
  is its place in st.bible.BOOKS). BSB_00_Souer_NT.zip and BSB_00_Souer_OT.zip hold them all.
- List each file under `support_files` in catalog.yaml, beside John's: path
  audio/bsb_souer/<file>, url https://openbible.com/audio/souer/<file>, and its sha256
  (`shasum -a 256`). A loop that prints the entries for files already downloaded:
      for f in texts/audio/bsb_souer/BSB_45_*.mp3; do n=$(basename $f)
        printf -- "- path: audio/bsb_souer/%s\\n  url: https://openbible.com/audio/souer/%s\\n  sha256: %s\\n" \\
          $n $n $(shasum -a 256 $f | cut -d' ' -f1); done
- `uv run st fetch` downloads whatever the catalog lists and isn't here, and checks the sums.
- The server gets the files with the library (deploy/push-data.sh, which needs its own approval);
  the reader offers the new chapters without a change to the code. Add a line to What's New."""

from __future__ import annotations

import re
from pathlib import Path

from st import catalog
from st.bible import BOOKS, DISPLAY

FOLDER = "audio/bsb_souer/"
READER = "Bob Souer"
# BSB_43_Jhn_003.mp3: the book's place in the Protestant canon (st.bible.BOOKS), then the chapter
NAME = re.compile(r"BSB_(\d\d)_\w+?_(\d{3})\.mp3$")


def _chapter(path: str) -> str | None:
    """'John 3' for a recording's path, as the reader names chapters (st.bible.DISPLAY)."""
    m = NAME.search(path)
    if not m or not 1 <= int(m.group(1)) <= len(BOOKS):
        return None
    return f"{DISPLAY[BOOKS[int(m.group(1)) - 1][0]]} {int(m.group(2))}"


def recordings(texts: Path) -> dict[str, Path]:
    """Every chapter with a recording here, in Bible order: {'John 3': its file}."""
    out = {}
    for f in catalog.all_files():
        if f.path.startswith(FOLDER) and (ch := _chapter(f.path)) and f.under(texts).is_file():
            out[ch] = f.under(texts)
    return out
