"""Reader-settings comparison: ask the same questions under several reader settings and write the
answers side by side, to check the settings change emphasis and tone, not substance.

Needs a running Theo without sign-in (it asks through the real chat API, so each answer is a real,
billed agent run, unless the response cache already has it):

    uv run theo serve --no-auth --port 8771 &
    uv run python eval/reader_compare.py --port 8771            # every profile × question
    uv run python eval/reader_compare.py -q 0 -p 0,1            # some of them

Profiles and questions are in eval/reader_compare.yaml. The report goes to eval/out/ (not in git):
one section per question, each profile's answer under it, with time and cost.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import httpx
import yaml

HERE = Path(__file__).resolve().parent


async def ask(client: httpx.AsyncClient, prefs: dict, question: str) -> dict:
    """One fresh chat with these settings; → {answer, seconds, cost, error}."""
    sid = (await client.post("/api/sessions", json={"prefs": prefs})).raise_for_status().json()["id"]
    start, done = time.monotonic(), {}
    async with client.stream("POST", f"/api/sessions/{sid}/messages", json={"text": question}) as r:
        r.raise_for_status()
        async for line in r.aiter_lines():
            if line.strip():
                ev = json.loads(line)
                if ev.get("type") == "done":
                    done = ev
    return {"answer": done.get("answer", ""), "seconds": round(time.monotonic() - start),
            "cost": done.get("cost_usd"), "error": done.get("error"), "cached": done.get("cached")}


def pick(spec: str | None, n: int) -> list[int]:
    return list(range(n)) if not spec else [int(x) for x in spec.split(",")]


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("-p", "--profiles", help="profile numbers, e.g. 0,2 (default: all)")
    ap.add_argument("-q", "--questions", help="question numbers, e.g. 0 (default: all)")
    ap.add_argument("-j", "--parallel", type=int, default=3, help="answers at once (the server allows 5)")
    a = ap.parse_args()

    spec = yaml.safe_load((HERE / "reader_compare.yaml").read_text())
    profiles = [spec["profiles"][i] for i in pick(a.profiles, len(spec["profiles"]))]
    questions = [spec["questions"][i] for i in pick(a.questions, len(spec["questions"]))]
    gate = asyncio.Semaphore(a.parallel)
    results: dict[tuple[str, str], dict] = {}

    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{a.port}", timeout=httpx.Timeout(900)) as client:
        async def one(p: dict, q: str) -> None:
            async with gate:
                try:
                    results[(q, p["name"])] = await ask(client, p["prefs"], q)
                except Exception as e:                       # one failure shouldn't lose the rest
                    results[(q, p["name"])] = {"answer": "", "error": f"{type(e).__name__}: {e}"}
                r = results[(q, p["name"])]
                print(f"{p['name']:<34} {q[:44]:<46} {r.get('seconds', '?')}s ${r.get('cost') or 0:.2f}"
                      + (f"  ERROR {r['error']}" if r.get("error") else ""), flush=True)
        await asyncio.gather(*(one(p, q) for q in questions for p in profiles))

    out = HERE / "out" / f"reader_compare_{datetime.now():%Y-%m-%d_%H%M}.md"
    out.parent.mkdir(exist_ok=True)
    lines = ["# Reader settings compared", ""]
    total = sum(r.get("cost") or 0 for r in results.values())
    lines += [f"{len(results)} answers, ${total:.2f}. Settings should change emphasis and tone, not substance.", ""]
    for q in questions:
        lines += [f"## {q}", ""]
        for p in profiles:
            r = results[(q, p["name"])]
            meta = f"{r.get('seconds', '?')}s, ${r.get('cost') or 0:.2f}" + (f", cached: {r['cached']}" if r.get("cached") not in (None, "none") else "")
            lines += [f"### {p['name']}", f"*{json.dumps(p['prefs'])} · {meta}*", ""]
            lines += [r["answer"] or f"**No answer:** {r.get('error')}", ""]
    out.write_text("\n".join(lines))
    print(f"\n{out}")


if __name__ == "__main__":
    asyncio.run(main())
