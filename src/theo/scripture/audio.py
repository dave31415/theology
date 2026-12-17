"""Recorded readings for the Bible reader: Bob Souer's reading of the BSB, one MP3 per chapter,
from OpenBible.com. The catalog lists each file (catalog.yaml `support_files`, path
audio/bsb_souer/…, with its URL and sha256); a chapter is offered when its file is in the
recordings folder (theo.settings: audio). So far, John.

The recordings folder is not the library: the server takes only the library's index from the
bucket, never texts/. Each machine downloads the recordings itself, with `theo audio fetch`:
- here, into texts/audio/ (the default);
- on the server, into /data/audio (THEO_AUDIO, set in the Dockerfile), which is
  deploy/data/audio/ on the server and survives updates: `deploy/theo.sh audio fetch`, after
  deploy/update.sh has put the code and catalog listing them there.

Adding a book's recordings:
- Its files are in https://openbible.com/audio/souer/: every chapter of the Bible, named
  BSB_<book number>_<abbreviation>_<chapter>.mp3 (BSB_45_Rom_008.mp3; the book number is its
  place in st.bible.BOOKS, the abbreviation as the folder has it).
- Download them here (into texts/audio/bsb_souer/) to take their checksums, and list each one
  under `support_files` in catalog.yaml, beside John's. For Romans:
      for f in texts/audio/bsb_souer/BSB_45_*.mp3; do n=$(basename $f)
        printf -- "- path: audio/bsb_souer/%s\\n  url: https://openbible.com/audio/souer/%s\\n  sha256: %s\\n" \\
          $n $n $(shasum -a 256 $f | cut -d' ' -f1); done >> catalog.yaml
- Commit, deploy (deploy/update.sh, with its own approval), then `deploy/theo.sh audio fetch`.
  The reader offers the new chapters without a change to the code. Add a line to What's New.
"""

from __future__ import annotations

import hashlib
import re
import urllib.request
from collections.abc import Callable
from pathlib import Path

from st import catalog
from st.bible import BOOKS, DISPLAY

PREFIX = "audio/"           # catalog paths are under texts/; the recordings folder stands for texts/audio/
READER = "Bob Souer"
# BSB_43_Jhn_003.mp3: the book's place in the Protestant canon (st.bible.BOOKS), then the chapter
NAME = re.compile(r"BSB_(\d\d)_\w+?_(\d{3})\.mp3$")
UA = {"User-Agent": "Mozilla/5.0 (theo audio fetch; personal study library)"}


def _chapter(path: str) -> str | None:
    """'John 3' for a recording's path, as the reader names chapters (st.bible.DISPLAY)."""
    m = NAME.search(path)
    if not m or not 1 <= int(m.group(1)) <= len(BOOKS):
        return None
    return f"{DISPLAY[BOOKS[int(m.group(1)) - 1][0]]} {int(m.group(2))}"


def _listed() -> list[tuple[str, catalog.File]]:
    """Every recording the catalog lists, with the chapter it reads, in catalog order."""
    return [(ch, f) for f in catalog.all_files()
            if f.path.startswith(PREFIX) and (ch := _chapter(f.path))]


def _where(audio: Path, f: catalog.File) -> Path:
    return audio / f.path.removeprefix(PREFIX)


def recordings(audio: Path) -> dict[str, Path]:
    """Every chapter with a recording in the folder `audio`: {'John 3': its file}."""
    return {ch: _where(audio, f) for ch, f in _listed() if _where(audio, f).is_file()}


def _download(url: str, dest: Path) -> str:
    """Download `url` to `dest` (through a temporary file beside it); returns its sha256."""
    tmp = dest.with_name(dest.name + ".part")
    sha = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, tmp.open("wb") as out:
        while chunk := r.read(1 << 16):
            sha.update(chunk)
            out.write(chunk)
    tmp.replace(dest)
    return sha.hexdigest()


def fetch(audio: Path, say: Callable[[str], None] = print,
          download: Callable[[str, Path], str] = _download) -> tuple[int, list[str]]:
    """Download every recording the catalog lists that isn't in the folder `audio`, checking
    each against its sha256: one that doesn't match is deleted, not kept. Returns how many were
    downloaded and what failed."""
    wanted = [(ch, f) for ch, f in _listed() if not _where(audio, f).is_file()]
    done, failed = 0, []
    if wanted:
        say(f"Downloading {len(wanted)} recordings into {audio} …")
    for ch, f in wanted:
        dest = _where(audio, f)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            sha = download(f.url or "", dest)
        except Exception as e:                       # keep going; report at the end
            dest.with_name(dest.name + ".part").unlink(missing_ok=True)
            failed.append(f"{ch}: {e}")
            continue
        if f.sha256 and sha != f.sha256:
            dest.unlink()
            failed.append(f"{ch}: the file differs from the one catalog.yaml records")
            continue
        done += 1
        if done % 20 == 0:
            say(f"  {done} of {len(wanted)}")
    return done, failed
