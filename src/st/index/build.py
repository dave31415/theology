"""Build data/theology.db from data/books/ (the master copy).

The database is derived and disposable: it is written to a temporary file
and renamed into place, so readers never see a half-built index.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from pathlib import Path

from st import bible
from st.books import read_work, work_ids
from st.index import passages, people, places
from st.model import PAGE_MARKER, Node, strip_markers

CHUNK_WORDS = 500

SCHEMA = """
CREATE TABLE works (
  id TEXT PRIMARY KEY, author TEXT, title TEXT, year INT, tradition TEXT,
  levels TEXT, page_note TEXT, category TEXT, short TEXT, tags TEXT
);
CREATE TABLE nodes (
  id TEXT PRIMARY KEY,
  work_id TEXT REFERENCES works,
  parent_id TEXT,
  ord INT, seq INT, depth INT,
  level TEXT, number TEXT, title TEXT, heading TEXT,
  text TEXT,
  own_words INT, total_words INT,
  page_start TEXT, page_end TEXT,
  summary TEXT,
  kind TEXT,
  file TEXT
);
CREATE INDEX nodes_parent ON nodes(parent_id, ord);
CREATE INDEX nodes_work_seq ON nodes(work_id, seq);
-- search joins every matching chunk to its node for work_id and kind; with this index it doesn't
-- read the node row, whose kind column comes after the (long) text
CREATE INDEX nodes_meta ON nodes(id, work_id, kind);
CREATE TABLE chunks (
  id INTEGER PRIMARY KEY,
  node_id TEXT REFERENCES nodes,
  ord INT, text TEXT, page TEXT
);
CREATE INDEX chunks_node ON chunks(node_id);
CREATE VIRTUAL TABLE chunks_fts USING fts5(
  path_titles, text,
  tokenize='porter unicode61 remove_diacritics 2'
);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE verses (
  id INTEGER PRIMARY KEY,
  version TEXT, book_ord INT, book TEXT, chapter INT, verse INT, text TEXT
);
CREATE UNIQUE INDEX verses_ref ON verses(version, book_ord, chapter, verse);
CREATE VIRTUAL TABLE verses_fts USING fts5(
  text, content='verses', content_rowid='id',
  tokenize='porter unicode61 remove_diacritics 2'
);
"""


def chunk_text(text: str, start_page: str | None) -> list[tuple[str, str | None]]:
    """Split a node's own text into ~CHUNK_WORDS-word chunks at paragraph
    boundaries, overlapping by one paragraph. Returns [(text, page)]."""
    paras: list[tuple[str, str | None]] = []
    page = start_page
    for p in re.split(r"\n\s*\n", text):
        p = p.strip()
        if not p:
            continue
        m = PAGE_MARKER.fullmatch(p)
        if m:
            page = m.group(1)
            continue
        # markers inside a paragraph: the paragraph starts on the earlier page
        inner = PAGE_MARKER.findall(p)
        paras.append((strip_markers(p).strip(), page))
        if inner:
            page = inner[-1]
    chunks: list[tuple[str, str | None]] = []
    i = 0
    while i < len(paras):
        words, j = 0, i
        while j < len(paras) and (words == 0 or words + len(paras[j][0].split()) <= CHUNK_WORDS):
            words += len(paras[j][0].split())
            j += 1
        chunks.append(("\n\n".join(p for p, _ in paras[i:j]), paras[i][1]))
        if j >= len(paras):
            break
        i = j - 1 if j - 1 > i else j     # one-paragraph overlap
    return chunks


def build(db_path: Path, books_dir: Path, texts: Path) -> dict:
    """Write the index at db_path from the works in books_dir and, from texts, the Bibles, the
    places and the people (st.settings: index_db, books_dir, texts)."""
    tmp = db_path.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)
    stats = {}
    for wid in work_ids(books_dir):
        work = read_work(wid, books_dir)
        db.execute("INSERT INTO works VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (work.id, work.author, work.title, work.year, work.tradition,
                    json.dumps(work.levels), work.page_note, work.category, work.short,
                    ",".join(work.tags)))
        seq = 0
        n_chunks = 0

        def add(node: Node, parent: Node | None, depth: int, ord_: int, titles: list[str]):
            nonlocal seq, n_chunks
            path_titles = titles + ([node.heading] if parent is not None else [])
            if parent is not None:
                seq += 1
                db.execute(
                    "INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (node.id, wid, parent.id, ord_, seq, depth, node.level, node.number, node.title,
                     node.heading, node.text, node.own_words, node.total_words,
                     node.page_start, node.page_end, None, node.kind, getattr(node, "file", None)))
                for k, (ct, pg) in enumerate(chunk_text(node.text, node.page_start)):
                    if not ct.strip():
                        continue
                    cur = db.execute("INSERT INTO chunks (node_id, ord, text, page) VALUES (?,?,?,?)",
                                     (node.id, k, ct, pg))
                    db.execute("INSERT INTO chunks_fts (rowid, path_titles, text) VALUES (?,?,?)",
                               (cur.lastrowid, " › ".join(path_titles), ct))
                    n_chunks += 1
            for i, c in enumerate(node.children, 1):
                add(c, node, depth + 1, i, path_titles)

        add(work.root, None, 0, 0, [])
        stats[wid] = {"nodes": seq, "chunks": n_chunks, "words": work.root.total_words}
    db.executemany("INSERT INTO verses (version, book_ord, book, chapter, verse, text) VALUES (?,?,?,?,?,?)",
                   bible.verse_rows(texts))
    db.execute("INSERT INTO verses_fts(verses_fts) VALUES ('rebuild')")
    stats["bibles"] = {"verses": db.execute("SELECT count(*) FROM verses").fetchone()[0]}
    stats["passages"] = {"rows": passages.build(db)}      # which passage each commentary/sermon is on
    stats["places"] = {"rows": places.build(db, texts / "geo")}          # places in the Bible, for maps
    stats["people"] = {"rows": people.build(db, texts / "people")}          # people in the Bible, for family trees
    db.commit()
    db.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('optimize')")
    db.execute("ANALYZE")                 # statistics, so the query planner picks the indexes
    db.commit()
    db.close()
    db = sqlite3.connect(tmp)
    db.execute("INSERT INTO meta VALUES ('build_id', ?)", (uuid.uuid4().hex,))
    db.commit()
    db.close()
    os.replace(tmp, db_path)
    return stats
