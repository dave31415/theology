"""Notes on how a passage has been read through the centuries: the Bible reader's "How has this
been read over time?", under Through the centuries.

Written the first time someone asks, from the leading items of each era that st.index.history
lists for the passage (the commentary on it, sermons on it, the sections that cite it), by one
call to a model with no tools (theo.scripture.summaries.run); then kept in data/app.db (table
history_notes) for everyone. The model may say only what those sources say, naming whose reading
each point is, and says plainly which eras the library has nothing on. Works whose licence keeps
their text from the answering model are left out (st.licence), and so are works some readers may
not see: a note is shared with everyone. A new note counts against the
reader's commentary summaries a day; the owner can hide one or have it written again (the admin
page).
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from st import licence
from st.bible import Ref, parse
from st.index import history
from st.index import query as Q
from theo import config
from theo.scripture.summaries import Job, Jobs, run
from theo.store import AppDb

# What one note reads: the leading items of each era, each era given an equal share of TOTAL_WORDS
# (no era more than a third of it), each item at most ITEM_WORDS. About 10 cents a note.
TOTAL_WORDS = 30_000
ITEM_WORDS = 2_000
CITE_REACH = 2_500          # characters either side of a citing section's reference

PROMPT = """You write a short note for a church's adult Bible study on how one passage of the
Bible has been read through the history of the church. You are given what writers in the library
say about it, grouped by era (the early church, the Middle Ages, the Reformation, the Puritans and
Reformed orthodox, the 18th and 19th centuries, the 20th century). Summarise them; add nothing of
your own.

- Take the eras in order. For each era the sources cover, one or two plain sentences on how the
  passage was read then, naming whose reading each point is (Augustine; Calvin; Owen). Give the
  main line of each era, not every writer.
- End with one or two sentences saying plainly where the readings agree across the eras, and
  where the reading changed or writers disagreed, without taking sides.
- Make no claim about an era the sources don't cover. Say so in one short line instead, e.g.
  "The library has nothing on this passage from the medieval church."
- Use only these sources: no other knowledge of church history and no interpretation of your own.
  The sources may be cut short; never mention that, or excerpts, or what you were given.
- Plain modern English. Explain a theological term in a few words when you use one. No Greek,
  Hebrew or Latin unless the point depends on it.
- 150 to 250 words in all, never more, in Markdown: a short paragraph per era, each beginning
  with the era in bold (**Early church.**), then the closing sentences. No headings, nothing
  about these instructions."""


def passage(refs: list[Ref]) -> str:
    """The key a note is kept under: 'John 6:44', 'Romans 9', 'Romans 9:1–5, Romans 9:13'."""
    return ", ".join(str(r) for r in refs)


def _record(row) -> dict:
    return {"ref": row["ref"], "text": row["text"], "sources": json.loads(row["sources"]), "model": row["model"],
            "created": row["created"], "user_id": row["user_id"], "hidden": bool(row["hidden"])}


def saved(app: AppDb, ref: str) -> dict | None:
    with app.connect() as db:
        sql = "SELECT * FROM history_notes WHERE ref=?"
        row = db.execute(sql, (ref,)).fetchone()
    return _record(row) if row else None


def written_today(app: AppDb, user_id: int) -> int:
    """Notes this reader had written in the last 24 hours (the ones being written are counted by
    summaries.written_today)."""
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    with app.connect() as db:
        sql = "SELECT count(*) FROM history_notes WHERE user_id=? AND created > ?"
        return db.execute(sql, (user_id, since)).fetchone()[0]


def _words(text: str, most: int) -> list[str]:
    words = text.split()
    return words[:most] + ["[…]"] if len(words) > most else words


def _item_text(db: sqlite3.Connection, item: dict, most: int) -> list[str]:
    """An item's words for the model: a commentary section or sermon from its start; a citing
    section, the part around its reference."""
    if item["kind"] == "cites":
        n = Q.node(db, item["node_id"])
        text = (n["text"] or "") if n else ""
        lo, hi = max(0, item["pos"] - CITE_REACH), item["pos"] + CITE_REACH
        return (["…"] if lo else []) + _words(text[lo:hi], most) + (["…"] if hi < len(text) else [])
    words: list[str] = []
    for row in Q.subtree(db, item["node_id"]):
        words += (row["text"] or "").split()
        if len(words) >= most:
            break
    return _words(" ".join(words), most)


def gather(db: sqlite3.Connection, refs: list[Ref]) -> tuple[list[dict], str]:
    """The leading items of each era: (sources, as the reader lists them; the text for the model,
    era by era, each era cut to its share of TOTAL_WORDS). Only works whose text may go to the
    answering model."""
    eras = history.through_the_centuries(db, refs)
    if not eras:
        return [], ""
    share = min(TOTAL_WORDS // len(eras), TOTAL_WORDS // 3)
    sources: list[dict] = []
    blocks: list[str] = []
    for era in eras:
        used = 0
        parts: list[str] = []
        for item in era["items"]:
            if used >= share:
                break
            if not licence.may_send(item["work_id"], "answering_model"):
                continue
            words = _item_text(db, item, min(ITEM_WORDS, share - used))
            used += len(words)
            how = {"on": f"commentary on {item.get('span')}", "sermon": f"sermon on {item.get('span')}",
                   "cites": "cites it"}[item["kind"]]
            name = item["name"]
            parts.append(f"### {name}: {item['cite']} ({item['year']}; {how})\n"
                         + re.sub(r"\s+", " ", " ".join(words)).strip())
            sources.append({"id": item["node_id"], "author": item["author"], "name": name, "work": item["work"],
                            "span": item.get("span") or ", ".join(item.get("refs", [])), "era": era["id"]})
        if parts:
            blocks.append(f"## {era['name']} ({era['years']})\n\n" + "\n\n".join(parts))
    covered = {s["era"] for s in sources}
    missing = [e.name for e in history.ERAS if e.id not in covered]
    if missing:
        blocks.append("(The library has nothing on this passage from: " + ", ".join(missing) + ".)")
    return sources, "\n\n".join(blocks)


def start(app: AppDb, jobs: Jobs, db: sqlite3.Connection, ref: str, user_id: int | None) -> Job:
    """The job writing this passage's note: the one already running, or a new one."""
    refs = parse(ref)
    key_ref = passage(refs)
    key = ("history", key_ref)
    already = jobs.running(key)
    if already:
        return already
    sources, text = gather(db, refs)
    if not sources:
        job = Job(key, user_id)
        job.error, job.done = "Nothing in the library reads this passage yet.", True
        return job

    def save(job: Job) -> None:
        with app.connect() as db:
            sql = "INSERT OR REPLACE INTO history_notes VALUES (?,?,?,?,?,?,0)"
            db.execute(sql, (key_ref, job.text.strip(), json.dumps(job.sources), config.NOTES_MODEL,
                             datetime.now(timezone.utc).isoformat(), job.user_id))
    prompt = f"How {key_ref} has been read through the centuries, from these sources:\n\n{text}"
    return run(jobs, key, user_id, sources, PROMPT, prompt, "history", save)


def all_saved(app: AppDb) -> list[dict]:
    """Every note, newest first, for the admin page."""
    with app.connect() as db:
        sql = ("SELECT h.*, u.name FROM history_notes h LEFT JOIN users u ON u.id = h.user_id "
               "ORDER BY h.created DESC")
        rows = db.execute(sql).fetchall()
    return [_record(r) | {"name": r["name"]} for r in rows]


def set_hidden(app: AppDb, ref: str, hidden: bool) -> bool:
    with app.connect() as db:
        sql = "UPDATE history_notes SET hidden=? WHERE ref=?"
        return bool(db.execute(sql, (int(hidden), ref)).rowcount)


def forget(app: AppDb, ref: str) -> bool:
    """Delete a note, so the next reader to ask has it written again."""
    with app.connect() as db:
        sql = "DELETE FROM history_notes WHERE ref=?"
        return bool(db.execute(sql, (ref,)).rowcount)
