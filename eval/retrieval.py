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

--scope library instead runs each question once over the whole library, as study mode's first
sweep does (`st search Q -c all -k K`, hybrid or with --rerank), and checks, for each expected
work, whether an expected node is among that work's K results; rank is the position in the
whole result list. Use it with a small K (1 to 3).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import yaml

from st import jev
from st.index.database import IndexDb
from st.index import query as Q
from st.rerank import Judge
from st.settings import load as load_settings

HERE = Path(__file__).resolve().parent


def matches(node: str, expected: list[str]) -> bool:
    return any(node == e or node.startswith(e + ".") or e.startswith(node + ".") for e in expected)


def ranked(db, judge, method: str, q: str, work: str, k: int) -> list[str]:
    if method == "bm25":
        return [h.node_id for h in Q.search(db, q, works=[work], k_per_work=k)]
    from st.index import vectors as V
    if method == "vector":
        return [n for n, *_ in V.search(db.path, q, [work], k)]
    if method == "hybrid":
        return [n for n, *_ in V.hybrid(db, q, [work], k)]
    if method == "rerank":
        from st.rerank import rerank
        return [n for n, *_ in rerank(db, judge, q, [work], k_per_work=k, candidates=max(k, 20))]
    raise SystemExit(f"unknown method {method}")


def rank(db, judge, q: str, work: str, expected: list[str], k: int, method: str = "bm25") -> int | None:
    for i, n in enumerate(ranked(db, judge, method, q, work, k), 1):
        if matches(n, expected):
            return i
    return None


POOL = 400


def library_ranks(db, judge, method: str, q: str, k: int) -> list[tuple[str, str]]:
    """[(node_id, work_id)] for one search over all shelves, in display order, as `st search -c all`."""
    from st.index import vectors as V
    if method == "bm25":
        hits = Q.search(db, q, k_per_work=k)
    elif method == "hybrid":
        hits = V.hybrid_search(db, q, k_per_work=k)
    elif method == "rerank":
        from st.cli import rerank_search
        hits = [h for h, _ in rerank_search(db, judge, q, None, None, k, False, None, None, POOL)]
    else:
        raise SystemExit("library scope supports bm25, hybrid and rerank")
    return [(h.node_id, h.work_id) for h in hits]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--file", default=str(HERE / "retrieval.yaml"))
    ap.add_argument("-m", "--method", default="bm25", choices=["bm25", "vector", "hybrid", "rerank", "topic"])
    ap.add_argument("--topic-questions", action="store_true",
                    help="Only the questions that have a topic (to compare other methods with -m topic)")
    ap.add_argument("--scope", default="work", choices=["work", "library"])
    ap.add_argument("--pool", type=int, default=400, help="rerank: most candidates judged (library scope)")
    a = ap.parse_args()
    global POOL
    POOL = a.pool
    qs = yaml.safe_load(Path(a.file).read_text())["questions"]
    settings = load_settings()
    db = IndexDb(settings.index_db).connect(settings.hidden)
    judge = Judge(jev.credentials(settings), settings.index_db)
    groups: dict[str, list[int | None]] = defaultdict(list)
    misses = []
    topic_results: dict[str, dict[str, list[str]]] = {}
    for item in qs:
        if (a.method == "topic" or a.topic_questions) and not item.get("topic"):
            continue
        if a.method == "topic" and item["topic"] not in topic_results:
            from st import topics as T
            pairs, _ = T.find(db, judge, T.lookup(item["topic"]), k=a.k, threshold=0.0)
            by_work: dict[str, list[str]] = {}
            for h, _p in pairs:
                by_work.setdefault(h.work_id, []).append(h.node_id)
            topic_results[item["topic"]] = by_work
        line = []
        lib = library_ranks(db, judge, a.method, item["q"], a.k) if a.scope == "library" else None
        for work, exp in item["expect"].items():
            if lib is not None:
                r = next((i for i, (n, w) in enumerate(lib, 1) if w == work and matches(n, exp)), None)
            elif exp == [work]:
                continue                      # whole-work expectation: only meaningful library-wide
            elif a.method == "topic":
                lst = topic_results[item["topic"]].get(work, [])
                r = next((i for i, n in enumerate(lst, 1) if matches(n, exp)), None)
            else:
                r = rank(db, judge, item["q"], work, exp, a.k, a.method)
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
        if a.scope == "library":
            found = sum(1 for r in rs if r is not None) / n
            return f"n={n:<3} found {found:.2f}  in first 5 {h(5):.2f}  first 10 {h(10):.2f}  first 20 {h(20):.2f}"
        mrr = sum(1 / r for r in rs if r) / n
        return f"n={n:<3} hit@1 {h(1):.2f}  hit@3 {h(3):.2f}  hit@{a.k} {h(a.k):.2f}  MRR {mrr:.2f}"

    print()
    if a.scope == "library":
        print(f"(library: one search over all shelves, k={a.k} per work; 'found' = the work's expected "
              "node is among its results; 'first N' = position in the whole list)")
    for g in ["all", "style:plain", "style:paraphrase", "shelf:sermons", "shelf:other"]:
        if groups[g]:
            print(f"{g:<18} {fmt(groups[g])}")
    if misses:
        print("\nMissed: " + ", ".join(misses))


if __name__ == "__main__":
    main()
