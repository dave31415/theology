"""Response cache for the agent's Anthropic API calls (POST /v1/messages), keyed on the request.

The key is a hash of the whole request body plus the headers that change the response. Any
change to what the model is sent, whether the study prompt, a skill, a passage `st` returned or
the model, means a different key and a fresh call. Only these parts are left out of the key,
because they change by themselves without changing what is being asked:
  - `metadata` (it holds a per-run session ID);
  - the line "Today's date is YYYY-MM-DD." in the Claude Code system prompt.

Only complete, successful responses are stored (status 200, and a stream that reached
message_stop). Entries live in data/llm_cache.db. Turn the cache off with `theo serve --no-cache`
(or THEO_CACHE=0) and empty it with `theo cache clear`.
"""

from __future__ import annotations

from theo.store import schema

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from datetime import datetime, timezone




def db_file(data_dir: Path) -> Path:
    """The database, in Theo's data folder (theo.settings: data)."""
    return data_dir / "llm_cache.db"
KEY_HEADERS = ("anthropic-version", "anthropic-beta")
DATE_LINE = re.compile(r"Today's date is \d{4}-\d{2}-\d{2}\.?")


def _strip_dates(x):
    if isinstance(x, str):
        return DATE_LINE.sub("Today's date is <date>.", x)
    if isinstance(x, list):
        return [_strip_dates(v) for v in x]
    if isinstance(x, dict):
        return {k: _strip_dates(v) for k, v in x.items()}
    return x


def key(path: str, body: bytes, headers: dict[str, str]) -> str | None:
    """The cache key for a request, or None if it isn't cacheable."""
    if path.strip("/") != "v1/messages":
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    data.pop("metadata", None)
    material = {
        "path": "v1/messages",
        "headers": {h: headers.get(h, "") for h in KEY_HEADERS},
        "body": _strip_dates(data),
    }
    canon = json.dumps(material, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode()).hexdigest()


def complete(content_type: str, payload: bytes) -> bool:
    """Whether a response is whole: a stream must have reached message_stop."""
    if "text/event-stream" in content_type:
        return b"event: message_stop" in payload or b'"type":"message_stop"' in payload
    return True


def _db(data_dir: Path) -> sqlite3.Connection:
    db_file(data_dir).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_file(data_dir))
    db.executescript(schema("llm_cache"))
    columns = "PRAGMA table_info(responses)"
    cols = {r[1] for r in db.execute(columns)}
    if "chat" not in cols:                       # before responses were tagged with their chat
        add_chat = "ALTER TABLE responses ADD COLUMN chat TEXT"
        db.execute(add_chat)
        add_conversation = "ALTER TABLE responses ADD COLUMN conversation TEXT"
        db.execute(add_conversation)
    return db


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get(data_dir: Path, k: str) -> tuple[str, bytes] | None:
    with _db(data_dir) as db:
        select_responses = "SELECT content_type, body FROM responses WHERE key=?"
        row = db.execute(select_responses, (k,)).fetchone()
        if row:
            update_responses = "UPDATE responses SET hits=hits+1, last_hit=? WHERE key=?"
            db.execute(update_responses, (_now(), k))
    return (row[0], row[1]) if row else None


def put(data_dir: Path, k: str, model: str, content_type: str, payload: bytes, chat: str | None = None) -> None:
    """Store a response; chat: the Theo chat it was for (tagged with its conversation later)."""
    with _db(data_dir) as db:
        sql = ("INSERT OR REPLACE INTO responses (key, model, content_type, body, created, chat) "
               "VALUES (?, ?, ?, ?, ?, ?)")
        db.execute(sql, (k, model, content_type, payload, _now(), chat))


def tag(data_dir: Path, chat: str, conversation: str) -> None:
    """Mark a chat's cached responses as its conversation's, once the conversation's ID is known,
    so deleting the conversation deletes them (forget)."""
    if not db_file(data_dir).exists():
        return
    with _db(data_dir) as db:
        sql = "UPDATE responses SET conversation=? WHERE chat=? AND conversation IS NULL"
        db.execute(sql, (conversation, chat))


def forget(data_dir: Path, conversation: str) -> int:
    """Remove a deleted conversation's cached responses (theo.chat.forget). Returns how many."""
    if not db_file(data_dir).exists():
        return 0
    with _db(data_dir) as db:
        sql = "DELETE FROM responses WHERE conversation=?"
        return db.execute(sql, (conversation,)).rowcount


def info(data_dir: Path) -> dict:
    if not db_file(data_dir).exists():
        return {"entries": 0, "bytes": 0, "hits": 0, "oldest": None, "newest": None, "path": str(db_file(data_dir))}
    with _db(data_dir) as db:
        sql = ("SELECT COUNT(*), COALESCE(SUM(LENGTH(body)),0), COALESCE(SUM(hits),0), "
               "MIN(created), MAX(created) FROM responses")
        n, size, hits, oldest, newest = db.execute(sql).fetchone()
    return {"entries": n, "bytes": size, "hits": hits, "oldest": oldest, "newest": newest,
            "path": str(db_file(data_dir))}


def clear(data_dir: Path) -> int:
    """Deletes every entry; returns how many there were."""
    if not db_file(data_dir).exists():
        return 0
    n = info(data_dir)["entries"]
    db_file(data_dir).unlink()
    return n


class Stats:
    """Per-chat hit/miss counts for the current turn, and a bypass flag for Refresh."""

    def __init__(self) -> None:
        self.hits: dict[str, int] = {}
        self.misses: dict[str, int] = {}
        self.bypass: set[str] = set()

    def start_turn(self, sid: str, bypass: bool = False) -> None:
        self.hits[sid] = self.misses[sid] = 0
        (self.bypass.add if bypass else self.bypass.discard)(sid)

    def record(self, sid: str, hit: bool) -> None:
        d = self.hits if hit else self.misses
        d[sid] = d.get(sid, 0) + 1

    def summary(self, sid: str) -> str:
        """'all' if every API call this turn came from the cache, 'some', or 'none'."""
        h, m = self.hits.get(sid, 0), self.misses.get(sid, 0)
        return "all" if h and not m else "some" if h else "none"

    def forget(self, sid: str) -> None:
        self.hits.pop(sid, None)
        self.misses.pop(sid, None)
        self.bypass.discard(sid)

