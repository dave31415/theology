"""Where things live.

ROOT is the project. DATA holds what `st` and Theo build or collect (data/books/, the index,
vectors, caches, the usage log); TEXTS holds the source texts. Both can be moved (st.settings:
ST_DATA and ST_TEXTS), which is how the tests run on a small fixture library. Files kept in git
under data/ (corrections.yaml, loci.yaml) stay at ROOT / "data".

For now these are fixed when this module is first imported, from the settings as they are then;
RefactoringPlan.md (phase 2, item 4) is to pass the folders in instead.
"""

from __future__ import annotations

from st import settings

ROOT = settings.ROOT
_AT_IMPORT = settings.load()
DATA = _AT_IMPORT.data
TEXTS = _AT_IMPORT.texts
BOOKS_DIR = DATA / "books"
INDEX_DB = DATA / "theology.db"
