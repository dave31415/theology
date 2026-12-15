"""The library's index (data/theology.db) as an object: IndexDb(settings.index_db).

A function that reads the index takes one (index_db: IndexDb) and opens it with connect(); the
query functions take the connection (st.index.query). The index is only read here: `st index`
writes a new file and puts it in place of the old one (st.index.build). Its tables are the .sql
files in st/index/sql."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from st import licence
from st.errors import NotReady


class Connection(sqlite3.Connection):
    path: Path                               # the index file this is open on (the vectors sit beside it)
    hidden: frozenset[str] = frozenset()     # works this connection doesn't show


class IndexDb:
    """The index in this file (st.settings: index_db). Nothing is opened until connect()."""

    def __init__(self, path: Path):
        self.path = path

    def connect(self, hidden: frozenset[str] | set[str] = frozenset()) -> Connection:
        """Open it, read-only. `hidden` works disappear from every query: temporary views named
        works, nodes, chunks, passages and citations, which SQLite resolves before the tables, show
        only the other works (st.licence decides who sees what; an `st` command hides its settings' ST_HIDE).
        Works the catalog doesn't know are hidden too, from everyone (licence.unknown)."""
        db = self._open()
        hidden = frozenset(hidden) | self._unknown(db)
        if hidden:
            if not all(re.fullmatch(r"[\w-]+", w) for w in hidden):
                raise ValueError(f"bad work ID in {sorted(hidden)}")
            ids = ",".join(f"'{w}'" for w in sorted(hidden))
            work_of = "substr(node_id, 1, instr(node_id || '.', '.') - 1)"
            hide_works = f"""
                CREATE TEMP VIEW works AS SELECT * FROM main.works WHERE id NOT IN ({ids});
                CREATE TEMP VIEW nodes AS SELECT * FROM main.nodes WHERE work_id NOT IN ({ids});
                CREATE TEMP VIEW chunks AS SELECT * FROM main.chunks WHERE {work_of} NOT IN ({ids});
            """
            db.executescript(hide_works)
            for table in ("passages", "citations"):          # in an index built before them, absent
                has_table = "SELECT 1 FROM main.sqlite_master WHERE name=?"
                if db.execute(has_table, (table,)).fetchone():
                    hide_rows = f"CREATE TEMP VIEW {table} AS SELECT * FROM main.{table} WHERE work_id NOT IN ({ids})"
                    db.execute(hide_rows)
            db.hidden = hidden
        return db

    def unknown_works(self) -> set[str]:
        """The works in the index that the catalog has no entry for: hidden from everyone, and an
        error to fix (rebuild the index, or restore the entry). Theo logs them when it starts."""
        db = self._open()
        try:
            return self._unknown(db)
        finally:
            db.close()

    def _open(self) -> Connection:
        if not self.path.exists():
            raise NotReady("No index yet. Run: st index")
        db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, factory=Connection)
        db.path = self.path
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _unknown(db: Connection) -> set[str]:
        sql = "SELECT id FROM main.works"
        return licence.unknown(r[0] for r in db.execute(sql))
