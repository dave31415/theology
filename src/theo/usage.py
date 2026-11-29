"""Learning what context the agent actually uses ("learning from regret").

At the end of each answer that used the library, the agent adds a hidden block naming the
passages it relied on:

    <theo-usage>{"used": [{"id": "wcf.7.2", "as": "cited"}, ...], "wish": "..."}</theo-usage>

It has already read everything, so the report costs only a few output tokens. Theo strips the
block from what the reader sees (and the save-conversation hook strips it from the .md file).
It logs it to data/usage.db with every chunk the `st` tools delivered during that answer. A
delivered chunk the report doesn't name was sent but not used. Free signals are logged alongside
(cited via `st sources`, quoted word for word in the answer), so the self-report can be checked.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone

from st.books import ROOT

DB_PATH = ROOT / "data" / "usage.db"
TAG = "theo-usage"
ROLES = ("quoted", "cited", "informed", "navigated")

INSTRUCTION = f"""# Usage report (hidden from the reader)

At the very end of every answer for which you ran `st` commands, after everything else
(including Sources and Beyond your library), add one line:

<{TAG}>{{"used": [{{"id": "<node id>", "as": "<role>"}}, ...], "wish": "<optional>"}}</{TAG}>

- `used`: every node ID, as `st` printed it during this answer, whose text you relied on. Roles:
  `quoted` (you quoted its words), `cited` (you cited it without quoting), `informed` (it shaped
  the answer but isn't cited), `navigated` (a search hit or outline entry that led you to what
  you used). Leave out everything else; anything not listed counts as unused.
- `wish`: optionally, a few words on what you looked for and didn't find.

The reader never sees this line. Don't mention it, and leave it out when you ran no `st` command."""

BLOCK = re.compile(rf"\s*<{TAG}>(.*?)</{TAG}>\s*", re.S)
NODE = r"[a-z]\w*(?:\.[\w-]+)+"
HIT = re.compile(rf"^\s*- `({NODE})`", re.M)
READ_CMD = re.compile(rf"\bst\s+read\s+({NODE}|[a-z]\w*)")
SOURCES_CMD = re.compile(r"\bst\s+sources\s+((?:[a-z]\w*(?:\.[\w-]+)*\s*)+)")
ST_SUB = re.compile(r"\bst\s+([a-z][a-z-]*)")
QUOTE = re.compile(r"[\"“]([^\"”]{30,400})[\"”]")


# ---------------------------------------------------------------- the block in the answer

class StreamFilter:
    """Passes streamed text through until the usage block starts, then holds the rest back.
    A partial `<theo-usage` at the end of a piece is held until the next piece decides it."""

    OPEN = f"<{TAG}>"

    def __init__(self) -> None:
        self.held = ""
        self.hiding = False

    def feed(self, text: str) -> str:
        if self.hiding:
            return ""
        buf = self.held + text
        i = buf.find(self.OPEN)
        if i >= 0:
            self.hiding, self.held = True, ""
            return buf[:i].rstrip()
        # keep back any tail that could be the start of the tag
        for k in range(min(len(self.OPEN) - 1, len(buf)), 0, -1):
            if self.OPEN.startswith(buf[-k:]):
                self.held = buf[-k:]
                return buf[:-k]
        self.held = ""
        return buf

    def flush(self) -> str:
        """Whatever was held back and turned out not to be the tag."""
        out, self.held = ("" if self.hiding else self.held), ""
        return out

    def reset(self) -> None:
        self.held, self.hiding = "", False


def split_report(answer: str) -> tuple[str, dict | None]:
    """The answer without the block, and the parsed report (None if absent or malformed)."""
    m = None
    for m in BLOCK.finditer(answer):
        pass
    clean = BLOCK.sub("\n", answer).strip()
    if not m:
        return clean, None
    try:
        report = json.loads(m.group(1))
    except ValueError:
        return clean, {"malformed": m.group(1)[:500]}
    if not isinstance(report, dict):
        return clean, {"malformed": m.group(1)[:500]}
    return clean, report


# ---------------------------------------------------------------- what was delivered

@dataclass
class Chunk:
    node_id: str
    kind: str          # the st subcommand: search, find, toc, read, topic, ...
    call: int          # which tool call in this answer
    rank: int          # position in that call's output (0 for a read)
    chars: int
    text: str = field(default="", repr=False)


# Each st listing prints its entries as "- `id` ...", in its own format:
#   search, topic:  - `id` (Level, 1,234w) — cite
#   find:           - `id` — cite                 (then an indented "> paragraph")
#   toc:            - `id` Heading (1,234w ...)
ENTRY_KIND = [
    (re.compile(rf"^\s*- `{NODE}` \([^)]*\d[\d,]*w\) — "), "search"),
    (re.compile(rf"^\s*- `{NODE}` — "), "find"),
    (re.compile(rf"^\s*- `{NODE}` "), "toc"),
]
READ_HEAD = re.compile(r"^# .*\nCite as: ", re.M)


def _entry_kind(line: str) -> str:
    return next((k for rx, k in ENTRY_KIND if rx.match(line)), "listing")


def delivered(calls: list[tuple[str, str]]) -> list[Chunk]:
    """Chunks the st tools put into the context during one answer, from (command, output)
    pairs. A listing entry is its "- `id`" line plus the indented lines under it; each read is
    the text from its "# heading / Cite as:" lines to the next read or entry."""
    out: list[Chunk] = []
    for i, (cmd, result) in enumerate(calls):
        if not ST_SUB.search(cmd):
            continue
        lines = result.split("\n")
        rank, n = 0, 0
        while n < len(lines):
            if HIT.match(lines[n]):
                j = n + 1
                while j < len(lines) and lines[j].startswith((" ", "\t")) and not HIT.match(lines[j]):
                    j += 1
                block = "\n".join(lines[n:j])
                rank += 1
                out.append(Chunk(HIT.match(lines[n]).group(1), _entry_kind(lines[n]), i, rank, len(block), block))
                n = j
            else:
                n += 1
        reads = READ_CMD.findall(cmd)
        if not reads:
            continue
        heads = [m.start() for m in READ_HEAD.finditer(result)]
        if len(heads) == len(reads):              # one "# … / Cite as:" header per read, in order
            for nid, a, b in zip(reads, heads, heads[1:] + [len(result)]):
                seg = result[a:b]
                cut = HIT.search(seg)             # a listing printed after this read isn't part of it
                seg = seg[:cut.start()] if cut and READ_HEAD.search(seg[cut.start():]) is None else seg
                out.append(Chunk(nid, "read", i, 0, len(seg), seg))
        else:                                     # can't tell them apart: share the output
            for nid in reads:
                out.append(Chunk(nid, "read", i, 0, len(result) // len(reads), result))
    return out


def cited(commands: list[str]) -> set[str]:
    return {nid for c in commands for m in SOURCES_CMD.finditer(c) for nid in m.group(1).split()}


def quoted_in(answer: str, text: str) -> int:
    """How many of the answer's quotations (30+ characters) appear word for word in text."""
    norm = lambda s: re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip().lower()
    body = norm(text)
    return sum(1 for q in QUOTE.findall(answer) if norm(q).strip(" .,;:…") and norm(q).strip(" .,;:…") in body)


# ---------------------------------------------------------------- the log

def _db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS answers (
        id INTEGER PRIMARY KEY, at TEXT, conversation TEXT, question TEXT, prefs TEXT,
        cost_usd REAL, report TEXT, wish TEXT, report_ok INTEGER, answer_chars INTEGER);
    CREATE TABLE IF NOT EXISTS chunks (
        answer_id INTEGER, node_id TEXT, work_id TEXT, kind TEXT, call INTEGER, rank INTEGER,
        chars INTEGER, reported_as TEXT, cited INTEGER, quotes INTEGER);
    """)
    return db


def related(a: str, b: str) -> bool:
    return a == b or a.startswith(b + ".") or b.startswith(a + ".")


def record(*, conversation: str | None, question: str, prefs: dict | None, cost: float | None,
           answer: str, report: dict | None, calls: list[tuple[str, str]], commands: list[str]) -> int:
    """Log one answer and its delivered chunks. Returns the answer's row id."""
    chunks = delivered(calls)
    used = {}
    if report and isinstance(report.get("used"), list):
        for u in report["used"]:
            if isinstance(u, dict) and isinstance(u.get("id"), str):
                used[u["id"]] = u.get("as") if u.get("as") in ROLES else "informed"
    cites = cited(commands)
    ok = int(bool(report) and "malformed" not in report)
    with _db() as db:
        cur = db.execute(
            "INSERT INTO answers (at, conversation, question, prefs, cost_usd, report, wish, report_ok, answer_chars) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), conversation, question,
             json.dumps(prefs) if prefs else None, cost, json.dumps(report) if report else None,
             (report or {}).get("wish") if ok else None, ok, len(answer)))
        aid = cur.lastrowid
        db.executemany(
            "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?)",
            [(aid, c.node_id, c.node_id.split(".")[0], c.kind, c.call, c.rank, c.chars,
              used.get(c.node_id) or next((r for n, r in used.items() if c.kind == "read" and related(n, c.node_id)), None),
              int(any(related(c.node_id, x) for x in cites)),
              quoted_in(answer, c.text) if c.kind in ("read", "find") else 0)
             for c in chunks])
    return aid
