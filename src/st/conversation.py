"""Save a study-mode conversation as Markdown, from Claude Code's session transcript.

Runs silently as a Stop hook after every reply (see study/.claude/settings.json), so
Claude never has to write the file itself. Each session keeps one file, rewritten
whole each time: conversations/YYYY-MM-DD-<slug>.md.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

from st.paths import ROOT
from st.model import slugify

CONV_DIR = ROOT / "conversations"
SESSIONS = CONV_DIR / ".sessions.json"
# session ID -> the reader's settings for each question, in order ([[name, value], ...] or null).
# Theo passes a chat's settings to its Claude Code process as THEO_SETTINGS; terminal study mode
# has none. Kept apart from the Markdown, which is rebuilt from the transcript after every reply.
SETTINGS = CONV_DIR / ".settings.json"
# The Stop hook's failures (st save-conversation never fails loudly: it would break the chat).
# Theo reads the latest line when an answer's conversation turns out not to have been saved.
HOOK_ERRORS = ROOT / "improvements" / "hook-errors.log"
NODE_IN_READ = re.compile(r"\bst\s+read\s+([a-z]\w*(?:\.[\w-]+)*)")
ST_FIND = re.compile(r"\bst\s+find\b")
NODES_IN_SOURCES = re.compile(r"\bst\s+sources\s+((?:[a-z]\w*(?:\.[\w-]+)*\s*)+)")


def _user_text(content) -> str | None:
    if isinstance(content, str):
        text = content
    else:
        parts = [b.get("text", "") for b in content if b.get("type") == "text"]
        if not parts:            # tool results etc.
            return None
        text = "\n".join(parts)
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
    if not text or text.startswith("<"):     # slash-command plumbing, hook output
        return None
    return text


USAGE_BLOCK = re.compile(r"\s*<theo-usage>.*?</theo-usage>\s*", re.S)
FIND_HIT = re.compile(r"^- `([a-z]\w*(?:\.[\w-]+)+)` — ", re.M)


def _result_text(block) -> str:
    c = block.get("content")
    if isinstance(c, str):
        return c
    return "\n".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))


def parse(transcript: Path) -> tuple[str | None, list[dict]]:
    """Returns (title, turns); each turn is {q, time, answer: [text], read: [node ids]}.

    Passages read: the node of each `st read`, and those paragraphs printed by `st find` that
    the answer went on to cite (the IDs given to `st sources`). A find across a whole work is a
    search; listing every hit would bury the passages actually used."""
    title, turns = None, []
    finds: dict[str, int] = {}          # tool_use id of a Bash call containing `st find` -> turn index
    for line in transcript.open(encoding="utf-8"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = d.get("type")
        if t == "ai-title":
            title = d.get("aiTitle") or title
        if d.get("isSidechain") or d.get("isMeta") or t not in ("user", "assistant"):
            continue
        content = (d.get("message") or {}).get("content")
        if content is None:
            continue
        if t == "user" and isinstance(content, list):
            for b in content:
                if b.get("type") == "tool_result" and b.get("tool_use_id") in finds:
                    turn = turns[finds.pop(b["tool_use_id"])]
                    for nid in FIND_HIT.findall(_result_text(b)):
                        if nid not in turn["found"]:
                            turn["found"].append(nid)
        if t == "user":
            q = _user_text(content)
            if q:
                turns.append({"q": q, "time": d.get("timestamp"), "answer": [], "read": [], "found": [],
                              "cited": set()})
        elif turns and isinstance(content, list):
            for b in content:
                if b.get("type") == "text" and b.get("text", "").strip():
                    text = USAGE_BLOCK.sub("\n", b["text"]).strip()   # Theo's hidden usage report
                    if text:
                        turns[-1]["answer"].append(text)
                elif b.get("type") == "tool_use" and b.get("name") == "Bash":
                    turns[-1]["answer"] = []      # text before a lookup is a progress note
                    cmd = b.get("input", {}).get("command", "")
                    if ST_FIND.search(cmd):
                        finds[b.get("id")] = len(turns) - 1
                    for m in NODES_IN_SOURCES.finditer(cmd):
                        turns[-1]["cited"].update(m.group(1).split())
                    for nid in NODE_IN_READ.findall(cmd):
                        if nid not in turns[-1]["read"]:
                            turns[-1]["read"].append(nid)
    def related(a: str, b: str) -> bool:
        return a == b or a.startswith(b + ".") or b.startswith(a + ".")
    for t in turns:
        for nid in t.pop("found"):
            # cited as itself, or through the section around it (or a paragraph inside it)
            if any(related(nid, c) for c in t["cited"]) and nid not in t["read"]:
                t["read"].append(nid)
        t.pop("cited")
    return title, turns


def _local_date(ts: str | None) -> str:
    if not ts:
        return datetime.now().strftime("%Y-%m-%d")
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d")


def _source(node_id: str) -> str:
    """Readable source line linking to the Markdown master copy; falls back to the bare ID."""
    try:
        from st.index import query as Q
        db = Q.connect()
        row = Q.get(db, node_id)
        line = Q.source_line(db, node_id)
        return f"[{line}](../data/books/{row['file']})" if row and row["file"] else line
    except BaseException:
        return f"`{node_id}`"


SMALL = {"a", "an", "and", "the", "of", "to", "in", "on", "for", "or", "with", "by", "about", "what", "how"}


def short_title(question: str, limit: int = 50) -> str:
    """A title from the first question, for a conversation Claude Code gave none: without a
    leading instruction ('Briefly:', 'In one short paragraph:'), cut at a word, with '…'."""
    q = " ".join(question.split())
    if m := re.match(r"([A-Za-z][A-Za-z ,']{0,40}):\s+(\S.*)", q):    # 'Briefly: …' (not 'Rom 8:28')
        if len(m.group(1).split()) <= 5:
            q = m.group(2)
    q = q[:1].upper() + q[1:]
    if len(q) <= limit:
        return q
    if m := re.match(r"(.{12,%d}?[?!])\s" % limit, q):          # the first question, if it fits
        return m.group(1)
    words = q[:limit + 1].split()[:-1] or [q[:limit]]      # drop the word the limit cut
    while len(words) > 1 and words[-1].lower().strip(",;:") in SMALL:
        words.pop()
    return " ".join(words).rstrip(",;:.-—") + "…"


def render(title: str | None, turns: list[dict], settings: list | None = None) -> str:
    """settings: per turn, the reader's settings it was answered with ([[name, value], ...]) or
    None; shown after Passages read."""
    date = _local_date(turns[0]["time"])
    out = [f"# {title or short_title(turns[0]['q'])}", "", f"*{date}*", ""]
    for i, t in enumerate(turns):
        q = t["q"].strip()
        if "\n" in q or len(q) > 120:
            out += ["---", "", "## Question", "", "> " + q.replace("\n", "\n> "), ""]
        else:
            out += ["---", "", f"## {q}", ""]
        if t["answer"]:
            out += ["\n\n".join(t["answer"]), ""]
        if t["read"]:
            out += ["<details><summary>Passages read</summary>", ""]
            out += [f"- {_source(n)}" for n in t["read"]] + ["", "</details>", ""]
        used = settings[i] if settings and i < len(settings) else None
        if used:
            out += ["<details><summary>Settings used</summary>", ""]
            out += [f"- {name}: {value}" for name, value in used] + ["", "</details>", ""]
    return "\n".join(out)


def _settings(session_id: str, n: int) -> list:
    """Each turn's settings, recording the current ones (THEO_SETTINGS) for turns new since the
    last save. Earlier turns keep theirs: a conversation continued later may use other settings."""
    try:
        everything = json.loads(SETTINGS.read_text())
    except (OSError, json.JSONDecodeError):
        everything = {}
    try:
        now = json.loads(os.environ.get("THEO_SETTINGS") or "null")
    except json.JSONDecodeError:
        now = None
    kept = everything.get(session_id, [])
    if len(kept) < n:
        kept += [now] * (n - len(kept))
        everything[session_id] = kept
        SETTINGS.write_text(json.dumps(everything, indent=1))
    return kept


def save(session_id: str, transcript: Path) -> Path | None:
    title, turns = parse(transcript)
    if not turns or not any(t["answer"] for t in turns):
        return None
    CONV_DIR.mkdir(exist_ok=True)
    try:
        sessions = json.loads(SESSIONS.read_text())
    except (OSError, json.JSONDecodeError):
        sessions = {}
    name = sessions.get(session_id)
    if not name:
        date = _local_date(turns[0]["time"])
        slug = slugify(" ".join(turns[0]["q"].split()[:7]))
        name = f"{date}-{slug}.md"
        n = 2
        while (CONV_DIR / name).exists():
            name = f"{date}-{slug}-{n}.md"
            n += 1
        sessions[session_id] = name
        SESSIONS.write_text(json.dumps(sessions, indent=1))
    path = CONV_DIR / name
    path.write_text(render(title, turns, _settings(session_id, len(turns))), encoding="utf-8")
    return path
