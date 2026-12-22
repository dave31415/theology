"""Check the quotations in the answers kept by eval/speed.py against the library: each quoted
passage of six words or more must be found word for word (as a phrase in the index's full-text
tables: the books and the Bibles). Prints, per set-up, quotes found / quotes checked, and the misses.

    ST_DATA=/path/to/data uv run python eval/speed_quotes.py [folder under eval/out, default speed]
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

from st import settings as st_settings

HERE = Path(__file__).resolve().parent


def quotes(answer: str) -> list[str]:
    """What stands between quotation marks, paragraph by paragraph: straight marks pair off in
    order (first with second, third with fourth), curly ones by their shape."""
    out = []
    for para in answer.split("\n"):
        out += re.findall(r"“([^“”]+)”", para)
        out += para.split('"')[1::2] if para.count('"') % 2 == 0 else []
    return out



def pieces(quote: str) -> list[str]:
    """The stretches of a quotation that must appear unbroken: split at ellipses and brackets."""
    parts = re.split(r"\s*(?:…|\.\.\.|\[[^\]]*\])\s*", quote)
    return [p for p in parts if len(re.findall(r"\w+", p)) >= 6]


def found(db: sqlite3.Connection, piece: str) -> bool:
    words = re.findall(r"[\w]+", piece.replace("’", "'").replace("'", " "))
    phrase = '"' + " ".join(words) + '"'
    for table in ("chunks_fts", "verses_fts"):
        sql = f"SELECT 1 FROM {table} WHERE {table} MATCH ? LIMIT 1"      # noqa: S608 (two fixed names)
        if db.execute(sql, (phrase,)).fetchone():
            return True
    return False


def main() -> None:
    folder = HERE / "out" / (sys.argv[1] if len(sys.argv) > 1 else "speed")
    db = sqlite3.connect(st_settings.load().index_db)
    for setup in sorted(p for p in folder.iterdir() if p.is_dir()):
        ok = total = 0
        misses = []
        for f in sorted(setup.glob("*.json")):
            answer = json.loads(f.read_text())["answer"].split("**Beyond your library**")[0]
            for q in quotes(answer):
                for piece in pieces(q):
                    total += 1
                    if found(db, piece):
                        ok += 1
                    else:
                        misses.append((f.stem, piece[:110]))
        print(f"{setup.name:<16} {ok}/{total} quotations found")
        for stem, piece in misses:
            print(f"    {stem}: {piece}")


if __name__ == "__main__":
    main()
