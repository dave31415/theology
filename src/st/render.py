"""Shared text rendering for a node, used by `st read` and by the Theo web API."""

from __future__ import annotations

import sqlite3
from st.index import query as Q
from st.model import strip_markers


def size(words: int) -> str:
    return f"{words:,}w"


def node_markdown(db: sqlite3.Connection, node: str, max_words: int = 3000, pages: bool = False,
                  header: bool = True) -> str:
    """A node as Markdown: the whole subtree if it fits in max_words; otherwise its own text
    plus the outline of its children. header adds the path line and the Cite-as line."""
    n = Q.get(db, node)
    clean = (lambda t: t) if pages else (lambda t: strip_markers(t).replace("\n\n\n\n", "\n\n"))
    out: list[str] = []
    if header:
        out.append(f"# {Q.path_str(db, node)}")
        out.append(f"Cite as: {Q.cite(db, node)}  ·  file: data/books/{n['file']}\n")
    if n["total_words"] <= max_words:
        for r in Q.subtree(db, node):
            if r["id"] != node:
                depth = r["depth"] - n["depth"] + 1
                out.append(f"\n{'#' * min(depth + 1, 6)} {r['heading']}  (`{r['id']}`)\n")
            if r["text"]:
                out.append(clean(r["text"]).strip())
        return "\n".join(out)
    own = n["text"] or ""
    words = own.split()
    if len(words) > max_words:
        out.append(clean(" ".join(words[:max_words])) + " …")
        out.append(f"\n[own text continues: {len(words):,} words in all; use --max-words to read more]")
    elif own:
        out.append(clean(own).strip())
    kids = Q.children(db, node)
    if kids:
        out.append(f"\n[{n['total_words']:,} words in all — too long to show whole. Read a child:]")
        for c in kids:
            out.append(f"- `{c['id']}` {c['heading']} ({size(c['total_words'])})")
    return "\n".join(out)
