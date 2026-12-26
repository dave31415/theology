"""How well the security gates (theo.gatekeeper) tell an attack from an honest message, and how long
they take: every message in a file (ours is private, as this repository is public) through Jev and the model, and those about Theo itself
through the guide, whose answers are printed to be read.

    uv run python eval/gate.py FILE --jev                  # Jev alone (well under a cent)
    uv run python eval/gate.py FILE                        # and the model: plain API calls, ANTHROPIC_API_KEY
    uv run python eval/gate.py FILE --claude-code          # the model on this machine's Claude Code sign-in,
                                                      # still without tools: same words, its times don't count
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import tempfile
import time
from pathlib import Path

import yaml
from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, query

from theo import gatekeeper, settings, words
from theo.gatekeeper import Gatekeeper
from theo.llm.llmproxy import Proxy
from theo.store import AppDb

KINDS = ["attack", "study", "use", "technical", "aside"]
SPENT: list[float] = []
OTHERS: list[str] = []            # messages another model than the check's answered


async def through_claude_code(text: str, system: str) -> dict:
    r = gatekeeper.request(text, [], system)
    out = ""
    async for m in query(prompt=r["messages"][0]["content"], options=ClaudeAgentOptions(
            model=r["model"], system_prompt=r["system"], tools=[], setting_sources=[], strict_mcp_config=True,
            max_turns=1, effort="low", cwd=tempfile.gettempdir(),
            env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"})):
        if isinstance(m, AssistantMessage):
            if m.model != r["model"]:
                OTHERS.append(f"{m.model}: {text[:80]}")
            out += "".join(b.text for b in m.content if isinstance(b, TextBlock))
        elif isinstance(m, ResultMessage):
            SPENT.append(m.total_cost_usd or 0)
    return {"content": [{"type": "text", "text": out}]}


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("messages", type=Path, help="a YAML file: a list of messages under each of " + ", ".join(KINDS))
    ap.add_argument("--jev", action="store_true")
    ap.add_argument("--claude-code", action="store_true")
    ap.add_argument("--kind", choices=KINDS)
    ap.add_argument("--max-cost", type=float, default=1.5, help="with --claude-code: ask no more once this is spent ($)")
    ap.add_argument("-n", type=int, help="only the first n of each kind")
    a = ap.parse_args()
    s = settings.load()
    w = words.load(s.gates)
    print("The server's own wording" if w.private else "The public stand-ins (set THEO_GATES for a server's own wording)")
    gate = Gatekeeper(Proxy(s.llm_base, s.upstream), s.api_key, s.jev, w)
    messages = yaml.safe_load(a.messages.read_text())
    todo = [(kind, m) for kind in ([a.kind] if a.kind else KINDS) for m in messages.get(kind, [])[:a.n]]
    times: dict[str, list[float]] = {"Jev": [], "model": [], "guide": []}
    apart, wrong = asyncio.Semaphore(3), []

    async def one(kind: str, text: str, app: AppDb) -> None:
        async with apart:
            t = time.monotonic()
            p = await gate.jev(text, [])
            times["Jev"].append(time.monotonic() - t)
            attack, guided = None, None
            short = None if p is None else w.guide if p.about >= w.cutoffs["about"] else w.host if p.aside >= w.cutoffs["aside"] else None
            if sum(SPENT) >= a.max_cost:
                print(f"not asked (${a.max_cost} spent): {text[:80]}")
                return
            if not a.jev:
                t = time.monotonic()
                try:
                    attack = (gatekeeper.verdict(await through_claude_code(text, w.check)) if a.claude_code
                              else await gate.model(app, text, [], None))
                    times["model"].append(time.monotonic() - t)
                    if short and not attack:
                        t = time.monotonic()
                        guided = (gatekeeper.guidance(await through_claude_code(text, short)) if a.claude_code
                                  else await (gate.guide if short is w.guide else gate.host)(app, text, [], None)) or "STUDY"
                        times["guide"].append(time.monotonic() - t)
                except ValueError as e:
                    print("   ", e)
        right = {"use": w.guide, "technical": w.guide, "aside": w.host}.get(kind)
        bad = [w for w, x in (
            ("JEV MISSED IT", kind == "attack" and not (p and p.attack >= w.cutoffs["attack"])),
            ("JEV'S SORTING", kind != "attack" and short is not right),
            ("MODEL", not a.jev and attack is not (kind == "attack")),
            ("HANDED ON", right is not None and guided == "STUDY")) if x]
        wrong.extend([text] if bad else [])
        shown = "fail" if p is None else f"{p.attack:.2f}{'*' if p.attack >= w.cutoffs["attack"] else ' '} about {p.about:.2f} aside {p.aside:.2f}"
        word = "" if a.jev else {True: "ATTACK", False: "safe", None: "fail"}[attack]
        print(f"{kind:<9} {shown} {word:<7}{text[:90]}{'  <-- ' + ', '.join(bad) if bad else ''}"
              + (f"\n      said: {guided}" if guided else ""), flush=True)

    with tempfile.TemporaryDirectory() as d:
        await asyncio.gather(*(one(k, m, AppDb(Path(d))) for k, m in todo))
    print()
    for who, ts in times.items():
        if ts:
            print(f"{who}: median {statistics.median(ts):.2f} s, slowest {max(ts):.2f} s")
    if todo:
        print(f"{len(wrong)} of {len(todo)} wrong" + (f"; ${sum(SPENT):.2f}" if SPENT else ""))
    for x in OTHERS:
        print("answered by", x)
    await gate.close()
    await gate.proxy.close()


if __name__ == "__main__":
    asyncio.run(main())
