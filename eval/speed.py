"""Speed experiments: the same questions asked under several agent set-ups (model, effort, fast
mode, prompt changes), with where each answer's time went, call by call.

It runs the agent exactly as a reader's chat does (theo.chat.options.agent_options: study mode,
the `st` commands only), but straight on the Agent SDK, without Theo's server or its response
cache, so every answer is a real, billed run. Start a lookup service first, as Theo does:

    export ST_DATA=/path/to/data ST_TEXTS=/path/to/texts ST_SOCKET=/some/st.sock
    uv run st server &
    uv run python eval/speed.py -c baseline,sonnet -q 0,1      # some set-ups × questions
    uv run python eval/speed.py --report                       # the table of what has been run

Set-ups and questions are in eval/speed.yaml. Each run is kept in eval/out/speed/<set-up>/<n>-<rep>.json
(not in git): the answer, cost, and a timeline of every API call and lookup.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import os
import statistics
import time
from pathlib import Path

import yaml
from claude_agent_sdk import AssistantMessage, ClaudeSDKClient, ResultMessage, UserMessage
from claude_agent_sdk.types import StreamEvent, TextBlock, ToolResultBlock, ToolUseBlock

from theo import settings, words
from theo.chat.options import READER, agent_options

HERE = Path(__file__).resolve().parent
OUT = HERE / "out" / "speed"


def options(setup: dict, upstream: str):
    """A reader's chat, changed as the set-up says: model, effort, extra prompt, Claude Code settings."""
    append = "\n\n".join(x for x in (words.load(settings.load().gates).web, READER, setup.get("append", "")) if x)
    opts = agent_options(upstream, append=append, reader=True)
    changes: dict = {k: setup[k] for k in ("model", "effort") if k in setup}
    if "settings" in setup:
        changes["settings"] = json.dumps(setup["settings"])
    if "env" in setup:
        changes["env"] = {**opts.env, **{k: str(v) for k, v in setup["env"].items()}}
    return dataclasses.replace(opts, **changes)


async def ask(setup: dict, question: str, upstream: str) -> dict:
    """One fresh chat, one question → the answer and a timeline (seconds from the question)."""
    t0 = time.monotonic()
    client = ClaudeSDKClient(options=options(setup, upstream))
    await client.connect()
    started = time.monotonic() - t0
    q0 = time.monotonic()
    now = lambda: round(time.monotonic() - q0, 2)                       # noqa: E731
    calls: list[dict] = []          # one per API call: asked, first (message_start), text, end, tokens
    tools: dict[str, dict] = {}     # tool_use id → {command, start, end}
    answer: list[str] = []
    out: dict = {}
    asked = 0.0
    models: set[str] = set()
    try:
        await client.query(question)
        async for msg in client.receive_response():
            if isinstance(msg, StreamEvent) and not msg.parent_tool_use_id:
                ev = msg.event
                kind = ev.get("type")
                if kind == "message_start":
                    u = ev["message"].get("usage", {})
                    calls.append({"asked": asked, "first": now(), "input": u.get("input_tokens"),
                                  "cache_read": u.get("cache_read_input_tokens"),
                                  "cache_write": u.get("cache_creation_input_tokens"),
                                  "speed": u.get("speed")})
                elif kind == "content_block_start" and calls:
                    block = ev.get("content_block", {}).get("type")
                    calls[-1].setdefault("blocks", []).append(block)
                    calls[-1].setdefault(f"t_{block}", now())
                elif kind == "message_delta" and calls:
                    calls[-1]["output"] = ev.get("usage", {}).get("output_tokens")
                elif kind == "message_stop" and calls:
                    calls[-1]["end"] = now()
            elif isinstance(msg, AssistantMessage):
                models.add(msg.model)
                for b in msg.content:
                    if isinstance(b, ToolUseBlock):
                        tools[b.id] = {"command": str(b.input.get("command") or b.input)[:300], "start": now(),
                                       "call": len(calls) - 1}
                    elif isinstance(b, TextBlock):
                        answer.append(b.text)
            elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
                for b in msg.content:
                    if isinstance(b, ToolResultBlock) and b.tool_use_id in tools:
                        t = tools[b.tool_use_id]
                        t["end"] = now()
                        t["chars"] = len(str(b.content))
                        t["error"] = bool(b.is_error)
                asked = now()
            elif isinstance(msg, ResultMessage):
                out = {"total": now(), "api_seconds": (msg.duration_api_ms or 0) / 1000, "turns": msg.num_turns,
                       "cost": msg.total_cost_usd, "error": (msg.result or msg.subtype) if msg.is_error else None,
                       "usage": msg.usage}
    finally:
        await client.disconnect()
    # The answer is the text after the last lookup; earlier text is progress notes.
    return {"question": question, "start": round(started, 2), **out, "models": sorted(models), "calls": calls,
            "tools": list(tools.values()), "answer": answer[-1] if answer else "", "notes": answer[:-1]}


def summary(r: dict) -> dict:
    """Where one run's time went."""
    calls, tools = r["calls"], r["tools"]
    wait = sum(c["first"] - c["asked"] for c in calls)                    # until each reply starts
    gen = sum(c.get("end", c["first"]) - c["first"] for c in calls)       # thinking and writing
    last = calls[-1] if calls else {}
    spans = sorted((t["start"], t.get("end", t["start"])) for t in tools)
    tool_s, edge = 0.0, 0.0
    for a, b in spans:                                                    # parallel lookups overlap
        tool_s += max(0.0, b - max(a, edge))
        edge = max(edge, b)
    return {"total": r.get("total"), "start": r["start"], "calls": len(calls), "lookups": len(tools),
            "wait": round(wait, 1), "gen": round(gen, 1), "tools": round(tool_s, 1),
            "final": round(last.get("end", 0) - last.get("asked", 0), 1),
            "first_text": last.get("t_text"), "out_tokens": sum(c.get("output") or 0 for c in calls),
            "final_tokens": last.get("output"), "cost": r.get("cost"), "words": len(r["answer"].split()),
            "cites": r["answer"].count("["), "error": r.get("error"), "models": r.get("models")}


def report() -> None:
    rows: dict[str, list[dict]] = {}
    for f in sorted(OUT.glob("*/*.json")):
        rows.setdefault(f.parent.name, []).append(summary(json.loads(f.read_text())))
    cols = ("total", "first_text", "calls", "lookups", "wait", "gen", "tools", "final", "out_tokens", "words",
            "cites", "cost")
    print(f"{'set-up':<22}{'n':>3}" + "".join(f"{c:>11}" for c in cols))
    for name, rs in rows.items():
        ok = [r for r in rs if not r["error"] and r["total"]]
        if not ok:
            print(f"{name:<22}  0  (errors: {rs[0]['error']})")
            continue
        med = {c: statistics.median(r[c] or 0 for r in ok) for c in cols}
        print(f"{name:<22}{len(ok):>3}" + "".join(f"{med[c]:>11.2f}" for c in cols)
              + f"  {','.join(sorted({m for r in ok for m in r['models']}))}")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--setups", help="set-up names, comma-separated (default: all)")
    ap.add_argument("-q", "--questions", help="question numbers, e.g. 0,2 (default: all)")
    ap.add_argument("-r", "--repeat", type=int, default=1)
    ap.add_argument("-j", "--parallel", type=int, default=3)
    ap.add_argument("--redo", action="store_true", help="run again what is already kept")
    ap.add_argument("--max-cost", type=float, help="dollars: start no answer that could take the total past this "
                    "(answers already kept count; use with -j 1)")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--file", default="speed.yaml", help="the set-ups and questions, in eval/")
    a = ap.parse_args()
    if a.report:
        return report()
    spec = yaml.safe_load((HERE / a.file).read_text())
    names = a.setups.split(",") if a.setups else list(spec["setups"])
    qs = [int(x) for x in a.questions.split(",")] if a.questions else range(len(spec["questions"]))
    upstream = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com")   # eval script: its own entry point
    gate = asyncio.Semaphore(a.parallel)
    costs = [json.loads(f.read_text()).get("cost") or 0 for f in OUT.glob("*/*.json")]

    async def one(name: str, q: int, rep: int) -> None:
        path = OUT / name / f"{q}-{rep}.json"
        if path.exists() and not a.redo:
            return
        async with gate:
            if a.max_cost and sum(costs) + max(costs, default=0) > a.max_cost:
                print(f"{name:<22} q{q} r{rep} not run: ${sum(costs):.2f} spent, limit ${a.max_cost:.2f}", flush=True)
                return
            try:
                r = await ask(spec["setups"][name] or {}, spec["questions"][q], upstream)
            except Exception as e:                       # one failure shouldn't lose the rest
                r = {"question": spec["questions"][q], "start": 0, "calls": [], "tools": [], "answer": "",
                     "error": f"{type(e).__name__}: {e}"}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(r, indent=1))
            costs.append(r.get("cost") or 0)
            s = summary(r)
            print(f"{name:<22} q{q} r{rep} {s['total']}s first text {s['first_text']}s, {s['calls']} calls, "
                  f"{s['lookups']} lookups, wait {s['wait']} gen {s['gen']} tools {s['tools']}, "
                  f"${s['cost'] or 0:.2f} {s['models']}" + (f"  ERROR {s['error']}" if s["error"] else ""), flush=True)

    await asyncio.gather(*(one(n, q, rep) for rep in range(a.repeat) for i, q in enumerate(qs)
                           for n in names[i % len(names):] + names[:i % len(names)]))   # each set-up goes first in turn
    report()


if __name__ == "__main__":
    asyncio.run(main())
