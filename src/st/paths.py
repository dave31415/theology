"""Where things live.

ROOT is the project. DATA holds what `st` and Theo build or collect (data/books/, the index,
vectors, caches, the usage log); TEXTS holds the source texts. Both can be moved with the
environment variables ST_DATA and ST_TEXTS, which is how the tests run on a small fixture
library. Files kept in git under data/ (corrections.yaml, loci.yaml) stay at ROOT / "data".
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ["ST_DATA"]) if os.environ.get("ST_DATA") else ROOT / "data"
TEXTS = Path(os.environ["ST_TEXTS"]) if os.environ.get("ST_TEXTS") else ROOT / "texts"
BOOKS_DIR = DATA / "books"
INDEX_DB = DATA / "theology.db"
