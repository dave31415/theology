"""What the API costs, call by call, and who it was for.

Every request the agent (or the summarizer) makes goes through Theo's pass-through
(theo.llm.llmproxy), which knows from the request's path which chat, user and purpose it serves.
After each response, record() stores the model and the token counts Anthropic reported
(input, cache writes, cache reads, output) with a cost from PRICES, in data/app.db
(table api_calls). A reply replayed from Theo's own cache costs nothing and is stored as such.

report() and report_text() sum it by user, purpose and day: `theo costs`, and the owner's
Usage dialog. The Anthropic Console's Usage and Cost pages for the workspace remain the bill;
these figures should agree with it to within a few percent (PRICES must follow price changes).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta, timezone


# $ per million tokens: (input, output, cache read). Cache writes cost 1.25x input for the default
# 5-minute cache and 2x for the 1-hour one. Anthropic's list prices, 2026-11.
PRICES: dict[str, tuple[float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-opus-5": (5.00, 25.00, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-sonnet-5": (2.00, 10.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-fable-5-2": (8.00, 40.00, 0.20),
}
KINDS = {"answer": "Answers", "deeper": "Go deeper", "refresh": "Refreshed answers",
         "restore": "Restoring a chat (refresh)", "summary": "Terse summaries", "notes": "Commentary summaries",
         "explain": "Quick explanations", "other": "Other"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS api_calls (
  at TEXT NOT NULL, user_id INTEGER, chat TEXT, kind TEXT NOT NULL, model TEXT,
  input INTEGER, cache_write INTEGER, cache_read INTEGER, output INTEGER,
  cost REAL, cached INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS api_calls_at ON api_calls(at);
CREATE TABLE IF NOT EXISTS answer_times (
  at TEXT NOT NULL, user_id INTEGER, chat TEXT, kind TEXT NOT NULL,
  total REAL, start REAL, model REAL, tools REAL, turns INTEGER, tool_calls INTEGER,
  cost REAL, cached TEXT, outcome TEXT, error TEXT, session TEXT, saved INTEGER
);
CREATE INDEX IF NOT EXISTS answer_times_at ON answer_times(at);
"""
# Columns added to answer_times since it was made: how each answer ended (ok, error, stopped,
# empty), the error, the Claude Code session, and whether the conversation was saved.
ADDED = {"outcome": "TEXT", "error": "TEXT", "session": "TEXT", "saved": "INTEGER"}


def connect(data_dir: Path) -> sqlite3.Connection:
    db_path = data_dir / "app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    have = {r[1] for r in db.execute("PRAGMA table_info(answer_times)")}
    for col, kind in ADDED.items():
        if col not in have:
            db.execute(f"ALTER TABLE answer_times ADD COLUMN {col} {kind}")
    return db


def price(model: str) -> tuple[float, float, float] | None:
    """The model's prices, also for an ID with a date or other suffix."""
    for name in sorted(PRICES, key=len, reverse=True):
        if model == name or model.startswith(name + "-") or model.startswith(name + "@"):
            return PRICES[name]
    return None


def usage_from(content_type: str, payload: bytes) -> tuple[str, dict] | None:
    """(model, usage) from a Messages API response, streamed (SSE) or not."""
    model = ""
    usage: dict = {}
    try:
        if "text/event-stream" in content_type:
            for line in payload.decode("utf-8", "replace").splitlines():
                if not line.startswith("data:"):
                    continue
                ev = json.loads(line[5:].strip() or "{}")
                if ev.get("type") == "message_start":
                    msg = ev.get("message", {})
                    model = msg.get("model", model)
                    usage.update(msg.get("usage") or {})
                elif ev.get("type") == "message_delta":
                    # the final counts: output always, input fields when the server sends them
                    usage.update({k: v for k, v in (ev.get("usage") or {}).items() if v is not None})
        else:
            d = json.loads(payload)
            model, usage = d.get("model", ""), d.get("usage") or {}
    except (ValueError, AttributeError):
        return None
    return (model, usage) if usage else None


def cost(model: str, usage: dict) -> float | None:
    p = price(model)
    if p is None:
        return None
    inp, out, read = p
    created = usage.get("cache_creation") or {}
    write_1h = created.get("ephemeral_1h_input_tokens") or 0
    write_5m = (usage.get("cache_creation_input_tokens") or 0) - write_1h
    dollars = ((usage.get("input_tokens") or 0) * inp + write_5m * inp * 1.25 + write_1h * inp * 2
               + (usage.get("cache_read_input_tokens") or 0) * read + (usage.get("output_tokens") or 0) * out)
    return dollars / 1e6


def record(data_dir: Path, meta: dict, model: str, usage: dict, cached: bool = False) -> None:
    """Store one API call. meta: {"user_id", "chat", "kind"} from the pass-through's key."""
    with connect(data_dir) as db:
        db.execute("INSERT INTO api_calls VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
            datetime.now(timezone.utc).isoformat(), meta.get("user_id"), meta.get("chat"),
            meta.get("kind") or "other", model, usage.get("input_tokens") or 0,
            usage.get("cache_creation_input_tokens") or 0, usage.get("cache_read_input_tokens") or 0,
            usage.get("output_tokens") or 0, 0.0 if cached else cost(model, usage), int(cached)))


def record_answer(data_dir: Path, meta: dict, timing: dict, cost_usd: float | None, cached: str, outcome: str = "ok",
                  error: str | None = None, session: str | None = None, saved: bool | None = None) -> None:
    """Store how one answer went (theo.chat.session): where its time went (seconds in total, starting the
    process, in the model, in tools; the turns and tool calls), how it ended (outcome: ok, error,
    stopped or empty, with the error), its Claude Code session, and whether the conversation was
    saved (None: no save was due, as after an error)."""
    with connect(data_dir) as db:
        db.execute("""INSERT INTO answer_times (at, user_id, chat, kind, total, start, model, tools, turns,
                      tool_calls, cost, cached, outcome, error, session, saved)
                      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            datetime.now(timezone.utc).isoformat(), meta.get("user_id"), meta.get("chat"),
            meta.get("kind") or "answer", timing.get("total"), timing.get("start"), timing.get("model"),
            timing.get("tools"), timing.get("turns"), timing.get("tool_calls"), cost_usd, cached,
            outcome, (error or "")[:2000] or None, session, None if saved is None else int(saved)))


def answers_of(data_dir: Path, session: str) -> list[dict]:
    """The answers recorded for one Claude Code session, oldest first: when each was recorded (at,
    as it finished), its timing, cost, cache and outcome. A saved conversation shows them (theo.chat.saved).
    Answers from before the session was recorded (2026-12-08) have none, so aren't found."""
    with connect(data_dir) as db:
        return [dict(r) for r in db.execute(
            "SELECT at, kind, total, start, model, tools, turns, tool_calls, cost, cached, outcome "
            "FROM answer_times WHERE session=? ORDER BY at", (session,))]


OUTCOMES = {"ok": "Answered", "error": "Error", "stopped": "Stopped", "empty": "No answer written"}


def problems(data_dir: Path, days: int = 7, most: int = 100) -> dict:
    """For the owner's admin page: how the answers of the last `days` days ended, and the latest
    that went wrong (an error, no answer written, or a conversation that wasn't saved), newest
    first. Answers from before outcomes were recorded aren't counted."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with connect(data_dir) as db:
        counts = {r["outcome"]: r["n"] for r in db.execute(
            "SELECT outcome, count(*) AS n FROM answer_times WHERE at > ? AND outcome IS NOT NULL "
            "GROUP BY outcome", (since,))}
        unsaved = db.execute("SELECT count(*) FROM answer_times WHERE at > ? AND saved = 0",
                             (since,)).fetchone()[0]
        try:
            names = {r[0]: r[1] for r in db.execute("SELECT id, name FROM users")}
        except sqlite3.OperationalError:          # no accounts here (theo serve --no-auth)
            names = {}
        rows = db.execute("""SELECT at, user_id, kind, outcome, error, session, saved, total FROM answer_times
                             WHERE at > ? AND (outcome IN ('error', 'empty') OR saved = 0)
                             ORDER BY at DESC LIMIT ?""", (since, most)).fetchall()
    items = [dict(r) | {"who": names.get(r["user_id"]) or ("Local (no sign-in)" if r["user_id"] is None else "?"),
                        "label": KINDS.get(r["kind"], r["kind"]),
                        "what": "Not saved" if r["outcome"] == "ok" else OUTCOMES.get(r["outcome"], r["outcome"])}
             for r in rows]
    return {"days": days, "counts": counts, "unsaved": unsaved, "problems": items}


def speed(data_dir: Path, days: int = 7, user_id: int | None = None) -> list[dict]:
    """Average timing by purpose over the last `days` days. Answers replayed wholly from Theo's
    cache are left out: they take seconds and would flatter the averages."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    only, args = ("AND user_id = ?", (since, user_id)) if user_id is not None else ("", (since,))
    with connect(data_dir) as db:
        rows = db.execute(f"""
            SELECT kind, count(*) AS answers, avg(total) AS total, max(total) AS slowest, avg(start) AS start,
                   avg(model) AS model, avg(tools) AS tools, avg(turns) AS turns, avg(tool_calls) AS tool_calls
            FROM answer_times WHERE at > ? {only} AND coalesce(cached, 'none') != 'all' AND coalesce(outcome, 'ok') != 'error'
            GROUP BY kind ORDER BY answers DESC""", args).fetchall()
    out = []
    for r in rows:
        d = dict(r) | {"label": KINDS.get(r["kind"], r["kind"])}
        known = sum(x or 0 for x in (d["start"], d["model"], d["tools"]))
        d["other"] = max(0.0, (d["total"] or 0) - known)        # Claude Code's own work, hooks, network
        out.append(d)
    return out


# What to tell readers to expect, before there is enough history: measured on real answers
# (regular answers about a minute, Go deeper about two and a half).
TYPICAL_DEFAULTS = {"answer": (75.0, 180.0), "deeper": (150.0, 300.0)}


def typical_times(data_dir: Path, days: int = 60, least: int = 5) -> dict:
    """{"answer": {"usual", "long", "answers"}, "deeper": {...}}: the median and the 90th percentile
    of how long answers took lately (seconds), or TYPICAL_DEFAULTS while fewer than `least` were
    recorded. Answers replayed wholly from the cache are left out."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    out = {}
    with connect(data_dir) as db:
        for kind, (usual, long_) in TYPICAL_DEFAULTS.items():
            times = sorted(r[0] for r in db.execute(
                "SELECT total FROM answer_times WHERE kind=? AND at > ? AND total IS NOT NULL "
                "AND coalesce(cached, 'none') != 'all' AND coalesce(outcome, 'ok') != 'error'", (kind, since)))
            if len(times) >= least:
                usual, long_ = times[len(times) // 2], times[min(len(times) - 1, int(len(times) * 0.9))]
            out[kind] = {"usual": round(usual), "long": round(max(long_, usual)), "answers": len(times)}
    return out


# ---------------------------------------------------------------------- reports

def report(data_dir: Path, days: int = 7, user_id: int | None = None) -> dict:
    """Totals for the last `days` days: overall, by user, by purpose, by day and by model.
    With user_id, only that user's calls (what a reader sees of their own usage)."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    only, args = ("AND user_id = ?", (since, user_id)) if user_id is not None else ("", (since,))
    sums = ("count(*) AS calls, coalesce(sum(cost), 0) AS cost, sum(input) AS input, "
            "sum(cache_write) AS cache_write, sum(cache_read) AS cache_read, sum(output) AS output, "
            "sum(cached) AS cached, sum(cost IS NULL) AS unpriced")
    with connect(data_dir) as db:
        users = {r["id"]: r for r in db.execute("SELECT id, username, name FROM users")} \
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone() else {}
        asked = dict(db.execute(f"SELECT user_id, count(*) FROM questions WHERE at > ? {only} GROUP BY user_id",
                                args).fetchall()) \
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='questions'").fetchone() else {}
        total = dict(db.execute(f"SELECT {sums} FROM api_calls WHERE at > ? {only}", args).fetchone())
        by_user = []
        for r in db.execute(f"SELECT user_id, {sums} FROM api_calls WHERE at > ? {only} GROUP BY user_id "
                            "ORDER BY cost DESC", args):
            u = users.get(r["user_id"])
            d = dict(r)
            d["name"] = u["name"] if u else ("Local (no sign-in)" if r["user_id"] == 0 else "Unknown")
            d["username"] = u["username"] if u else None
            d["questions"] = asked.get(r["user_id"], 0)
            d["per_question"] = d["cost"] / d["questions"] if d["questions"] else None
            by_user.append(d)
        by_kind = [dict(r) | {"label": KINDS.get(r["kind"], r["kind"])} for r in db.execute(
            f"SELECT kind, {sums} FROM api_calls WHERE at > ? {only} GROUP BY kind ORDER BY cost DESC", args)]
        by_day = [dict(r) for r in db.execute(
            f"SELECT substr(at, 1, 10) AS day, {sums} FROM api_calls WHERE at > ? {only} GROUP BY day ORDER BY day DESC",
            args)]
        by_model = [dict(r) for r in db.execute(
            f"SELECT model, {sums} FROM api_calls WHERE at > ? {only} GROUP BY model ORDER BY cost DESC", args)]
    return {"days": days, "total": total, "users": by_user, "kinds": by_kind, "daily": by_day,
            "models": by_model, "speed": speed(data_dir, days, user_id)}


def _tokens(n) -> str:
    n = n or 0
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e3 else str(n)


def report_text(data_dir: Path, days: int = 7) -> str:
    r = report(data_dir, days)
    t = r["total"]
    out = [f"API cost, last {days} days: ${t['cost']:.2f} over {t['calls']:,} calls "
           f"({t['cached'] or 0:,} replayed from Theo's cache at no cost)"]
    if t["unpriced"]:
        out.append(f"  {t['unpriced']} calls used a model with no price in theo.llm.costs.PRICES (not counted)")
    out += ["", "By user:"]
    for u in r["users"]:
        per = f", ${u['per_question']:.2f} a question" if u["per_question"] is not None else ""
        out.append(f"  {u['name']:<24} ${u['cost']:>7.2f}  {u['questions']:>4} questions{per}")
    out += ["", "By purpose:"]
    out += [f"  {k['label']:<28} ${k['cost']:>7.2f}  {k['calls']:>5} calls" for k in r["kinds"]]
    out += ["", "By model:"]
    out += [f"  {m['model'] or '?':<28} ${m['cost']:>7.2f}  in {_tokens(m['input'])}, cache write "
            f"{_tokens(m['cache_write'])}, cache read {_tokens(m['cache_read'])}, out {_tokens(m['output'])}"
            for m in r["models"]]
    out += ["", "By day:"]
    out += [f"  {d['day']}  ${d['cost']:>7.2f}  {d['calls']:>5} calls" for d in r["daily"]]
    if r["speed"]:
        out += ["", "Speed (average seconds per answer; answers wholly from Theo's cache left out):"]
        for s in r["speed"]:
            out.append(f"  {s['label']:<28} {s['answers']:>4} answers  total {s['total'] or 0:5.1f}s "
                       f"(slowest {s['slowest'] or 0:.0f}s) = model {s['model'] or 0:.1f} + tools {s['tools'] or 0:.1f} "
                       f"+ start {s['start'] or 0:.1f} + other {s['other']:.1f};  "
                       f"{s['turns'] or 0:.1f} turns, {s['tool_calls'] or 0:.1f} tool calls")
    return "\n".join(out)
