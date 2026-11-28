"""Save a study-mode conversation as Markdown, from Claude Code's session transcript.

Runs silently as a Stop hook after every reply (see study/.claude/settings.json), so
Claude never has to write the file itself. Each session keeps one file, rewritten
whole each time: conversations/YYYY-MM-DD-<slug>.md.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from st.books import ROOT
from st.model import slugify

CONV_DIR = ROOT / "conversations"
SESSIONS = CONV_DIR / ".sessions.json"
NODE_IN_READ = re.compile(r"\bst\s+read\s+([a-z]\w*(?:\.[\w-]+)*)")
NODE_IN_FIND = re.compile(r"\bst\s+find\b[^;|&\n]*?(?:--within|-i)\s+([a-z]\w*(?:\.[\w-]+)*)")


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


def parse(transcript: Path) -> tuple[str | None, list[dict]]:
    """Returns (title, turns); each turn is {q, time, answer: [text], read: [node ids]}."""
    title, turns = None, []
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
        if t == "user":
            q = _user_text(content)
            if q:
                turns.append({"q": q, "time": d.get("timestamp"), "answer": [], "read": []})
        elif turns and isinstance(content, list):
            for b in content:
                if b.get("type") == "text" and b.get("text", "").strip():
                    turns[-1]["answer"].append(b["text"].strip())
                elif b.get("type") == "tool_use" and b.get("name") == "Bash":
                    turns[-1]["answer"] = []      # text before a lookup is a progress note
                    cmd = b.get("input", {}).get("command", "")
                    for nid in NODE_IN_READ.findall(cmd) + NODE_IN_FIND.findall(cmd):
                        if nid not in turns[-1]["read"]:
                            turns[-1]["read"].append(nid)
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


def render(title: str | None, turns: list[dict]) -> str:
    date = _local_date(turns[0]["time"])
    out = [f"# {title or turns[0]['q'][:60]}", "", f"*{date}*", ""]
    for t in turns:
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
    return "\n".join(out)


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
    path.write_text(render(title, turns), encoding="utf-8")
    return path
