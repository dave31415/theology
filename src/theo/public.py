"""Public links: a question and its answer, published at /pub/<key> for anyone with the link.

"Create public link" under an answer saves a snapshot of it (data/app.db, table public_pages): the
question and answer exactly as the server recorded them in that chat (agent.Session.answers), never
text sent by a browser, so nothing can be published under Theo's name that Theo didn't write. The
page is rendered from the snapshot: later changes to Theo don't alter it. It shows no name or
account. Keys are short and random, so the pages can't be found by counting. Pages are kept out
of search engines for now (noindex). The person who made a link, or the owner (admin page), can
unpublish it.
"""

from __future__ import annotations

import html
import re
import secrets
from datetime import datetime, timezone

from markdown_it import MarkdownIt

from theo import accounts

SCHEMA = """
CREATE TABLE IF NOT EXISTS public_pages (
  key TEXT PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL, created TEXT NOT NULL,
  user_id INTEGER, conversation TEXT, views INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS public_by_user ON public_pages (user_id);
"""
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"      # no 0/o, 1/l/i: easy to read out or retype
KEY = re.compile(rf"^[{ALPHABET}]{{8}}$")


def connect():
    db = accounts.connect()
    db.executescript(SCHEMA)
    return db


def _new_key(db) -> str:
    while True:
        k = "".join(secrets.choice(ALPHABET) for _ in range(8))
        if not db.execute("SELECT 1 FROM public_pages WHERE key=?", (k,)).fetchone():
            return k


def publish(question: str, answer: str, user_id: int | None, conversation: str | None) -> str:
    """The key of the public page for this answer: the one this reader already made for the same
    answer, or a new one."""
    with connect() as db:
        row = db.execute("SELECT key FROM public_pages WHERE question=? AND answer=? AND user_id IS ?",
                         (question, answer, user_id)).fetchone()
        if row:
            return row["key"]
        k = _new_key(db)
        db.execute("INSERT INTO public_pages (key, question, answer, created, user_id, conversation) "
                   "VALUES (?,?,?,?,?,?)",
                   (k, question, answer, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    user_id, conversation))
    return k


def get(key: str, count: bool = False) -> dict | None:
    if not KEY.match(key):
        return None
    with connect() as db:
        row = db.execute("SELECT * FROM public_pages WHERE key=?", (key,)).fetchone()
        if row and count:
            db.execute("UPDATE public_pages SET views = views + 1 WHERE key=?", (key,))
    return dict(row) if row else None


def unpublish(key: str) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM public_pages WHERE key=?", (key,)).rowcount > 0


def everyone() -> list[dict]:
    """Every public page, newest first, with who made it (for the admin page)."""
    with connect() as db:
        rows = db.execute("""SELECT p.key, p.question, p.created, p.views, p.user_id, u.name
                             FROM public_pages p LEFT JOIN users u ON u.id = p.user_id
                             ORDER BY p.created DESC""").fetchall()
    return [dict(r) for r in rows]


# ---- the page

_md = MarkdownIt("commonmark", {"html": False}).enable("table")   # the model's HTML is shown as text
_INNER_LINK = re.compile(r"\[((?:\\.|[^\]\\])*)\]\(#[^)]*\)")      # [Hodge …](#node:…): app-only


def _plain_links(markdown: str) -> str:
    """Links into the app's side panel become their text: a visitor can't open the library."""
    return _INNER_LINK.sub(lambda m: re.sub(r"\\(.)", r"\1", m.group(1)), markdown)


def _description(answer: str, n: int = 200) -> str:
    text = re.sub(r"[#*_`>\[\]]|\(#[^)]*\)", "", _plain_links(answer))
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def _date(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def page(p: dict, site: str) -> str:
    """The public page for a snapshot: standalone HTML, styled to match Theo."""
    q, e = p["question"], html.escape
    url = f"{site}/pub/{p['key']}" if site else f"/pub/{p['key']}"
    home = site or "/"
    body = _md.render(_plain_links(p["answer"]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{e(q)} · Theo</title>
<meta name="description" content="{e(_description(p['answer']))}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Theo">
<meta property="og:title" content="{e(q)}">
<meta property="og:description" content="{e(_description(p['answer']))}">
<meta property="og:url" content="{e(url)}">
<meta name="twitter:card" content="summary">
<style>
:root {{ --bg: #fbf8f3; --text: #2b2622; --muted: #7a6f66; --accent: #8a2c2c; --border: #e6ddd2; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --bg: #1d1a18; --text: #ece6df; --muted: #a79d93; --accent: #d98a7e; --border: #3a3430; }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--text);
  font: 18px/1.65 Georgia, "Iowan Old Style", "Times New Roman", serif; }}
main {{ max-width: 44rem; margin: 0 auto; padding: 2rem 1.25rem 3rem; }}
header {{ margin-bottom: 2rem; }}
.brand {{ display: inline-flex; align-items: center; gap: 8px; color: var(--accent); text-decoration: none;
  font-weight: 600; font-size: 1.5rem; line-height: 1; }}
.brand-mark {{ width: 2.27em; height: 1.14em; background: var(--accent);
  -webkit-mask: url("/book-mark.png") center / contain no-repeat; mask: url("/book-mark.png") center / contain no-repeat; }}
h1 {{ font-size: 1.6rem; line-height: 1.3; margin: 0 0 1.5rem; }}
.answer h1, .answer h2, .answer h3 {{ font-size: 1.15rem; margin: 1.6rem 0 .5rem; }}
a {{ color: var(--accent); }}
blockquote {{ margin: 1rem 0; padding: 0 1rem; border-left: 3px solid var(--border); color: var(--muted); }}
table {{ border-collapse: collapse; font-size: .9rem; }} td, th {{ border: 1px solid var(--border); padding: .3rem .5rem; }}
.note {{ font: 14px/1.5 system-ui, sans-serif; color: var(--muted); }}
footer {{ margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid var(--border); }}
footer p {{ margin: .4rem 0; }}
footer .about {{ margin-top: 1.5rem; color: var(--accent); font-size: 16px; }}
footer .visit {{ font-size: 16px; margin-top: .9rem; }}
</style>
</head>
<body>
<main>
<header><a class="brand" href="{e(home)}" aria-label="Theo"><span class="brand-mark" aria-hidden="true"></span>Theo</a></header>
<h1>{e(q)}</h1>
<div class="answer">
{body}
</div>
<footer class="note">
<p>Answered by Theo on {_date(p['created'])}.</p>
<p class="about">Theo is a study tool that answers questions from a library of Scripture, the Reformed
confessions and catechisms, and historic Christian writers. Its answers are written by AI from that
library: check the sources.</p>
<p class="visit"><a href="{e(home)}">Visit Theo</a></p>
</footer>
</main>
</body>
</html>
"""
