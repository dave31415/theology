"""Retrieval eval: run each question in eval/retrieval.yaml through search, per expected work,
and report where the first expected node ranks.

    uv run python eval/retrieval.py            # summary + misses
    uv run python eval/retrieval.py -v         # every question
    uv run python eval/retrieval.py --k 10     # how deep to look in each work
    uv run --extra vectors python eval/retrieval.py -m hybrid      # bm25 | vector | hybrid
    uv run --extra vectors --extra jev python eval/retrieval.py -m rerank   # Jev over hybrid top k

Metrics, over (question, work) pairs: hit@1, hit@3, hit@k and MRR (mean reciprocal rank,
0 for a miss), split by style (plain / paraphrase) and by shelf (sermons / everything else).
Searching per work isolates ranking inside a work from the balancing across works.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import yaml

from st.index import query as Q

HERE = Path(__file__).resolve().parent


def matches(node: str, expected: list[str]) -> bool:
    return any(node == e or node.startswith(e + ".") or e.startswith(node + ".") for e in expected)


def ranked(method: str, q: str, work: str, k: int) -> list[str]:
    if method == "bm25":
        return [h.node_id for h in Q.search(q, works=[work], k_per_work=k)]
    from st.index import vectors as V
    if method == "vector":
        return [n for n, *_ in V.search(q, [work], k)]
    if method == "hybrid":
        return [n for n, *_ in V.hybrid(q, [work], k)]
    if method == "rerank":
        from st.rerank import rerank
        return [n for n, *_ in rerank(q, [work], k_per_work=k, candidates=max(k, 20))]
    raise SystemExit(f"unknown method {method}")


def rank(q: str, work: str, expected: list[str], k: int, method: str = "bm25") -> int | None:
    for i, n in enumerate(ranked(method, q, work, k), 1):
        if matches(n, expected):
            return i
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--file", default=str(HERE / "retrieval.yaml"))
    ap.add_argument("-m", "--method", default="bm25", choices=["bm25", "vector", "hybrid", "rerank"])
    a = ap.parse_args()
    qs = yaml.safe_load(Path(a.file).read_text())["questions"]
    groups: dict[str, list[int | None]] = defaultdict(list)
    misses = []
    for item in qs:
        line = []
        for work, exp in item["expect"].items():
            r = rank(item["q"], work, exp, a.k, a.method)
            shelf = "sermons" if work.startswith("spurgeon") else "other"
            for g in ("all", f"style:{item['style']}", f"shelf:{shelf}"):
                groups[g].append(r)
            line.append(f"{work}:{r or '-'}")
            if r is None:
                misses.append(f"{item['id']} / {work}")
        if a.verbose:
            print(f"{item['id']:<24} {' '.join(line)}")

    def fmt(rs: list[int | None]) -> str:
        n = len(rs)
        h = lambda c: sum(1 for r in rs if r is not None and r <= c) / n
        mrr = sum(1 / r for r in rs if r) / n
        return f"n={n:<3} hit@1 {h(1):.2f}  hit@3 {h(3):.2f}  hit@{a.k} {h(a.k):.2f}  MRR {mrr:.2f}"

    print()
    for g in ["all", "style:plain", "style:paraphrase", "shelf:sermons", "shelf:other"]:
        if groups[g]:
            print(f"{g:<18} {fmt(groups[g])}")
    if misses:
        print(f"\nMissed in top {a.k}: " + ", ".join(misses))


if __name__ == "__main__":
    main()
