"""Experimental dense retrieval over the same chunks as the keyword index (DESIGN §7, phase 2).

    uv run --extra vectors python -m st.index.vectors      # embed every chunk (a few minutes)

Each chunk is embedded with its heading path, as in the FTS index, using a small local model
(BAAI/bge-small-en-v1.5 through fastembed/ONNX; nothing leaves the machine). Vectors go to
data/vectors/<model>.npz, keyed by chunk id, with a fingerprint of the chunk table so a
rebuilt index is detected. `search` ranks nodes by their best chunk; `hybrid` fuses that
ranking with BM25's by reciprocal rank fusion.
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
import time
from functools import lru_cache

import numpy as np

from st.index.build import DB_PATH
from st.index import query as Q

MODEL = "BAAI/bge-small-en-v1.5"
OUT = DB_PATH.parent / "vectors" / (MODEL.split("/")[-1] + ".npz")
RRF_K = 60


def _rows(db) -> list[tuple[int, str, str, str]]:
    return db.execute("""
        SELECT c.id, c.node_id, n.work_id, f.path_titles || '\n\n' || c.text
        FROM chunks c JOIN nodes n ON n.id = c.node_id JOIN chunks_fts f ON f.rowid = c.id
        ORDER BY c.id""").fetchall()


def _fingerprint(rows) -> str:
    h = hashlib.sha256()
    for cid, nid, _, text in rows:
        h.update(f"{cid}\t{nid}\t{len(text)}\n".encode())
    return h.hexdigest()[:16]


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding
    return TextEmbedding(MODEL)


def build() -> None:
    db = sqlite3.connect(DB_PATH)
    rows = _rows(db)
    t = time.time()
    vecs = np.zeros((len(rows), 384), dtype=np.float32)
    for i, v in enumerate(_model().passage_embed((r[3] for r in rows), batch_size=64)):
        vecs[i] = v
        if i and i % 2000 == 0:
            print(f"  {i:,}/{len(rows):,}  {i / (time.time() - t):.0f} chunks/s", file=sys.stderr)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez(OUT, ids=np.array([r[0] for r in rows]), nodes=np.array([r[1] for r in rows]),
             works=np.array([r[2] for r in rows]), vecs=vecs.astype(np.float16),
             fingerprint=_fingerprint(rows), model=MODEL)
    print(f"{len(rows):,} chunks embedded in {time.time() - t:.0f}s -> {OUT}")


@lru_cache(maxsize=1)
def _load():
    if not OUT.exists():
        raise SystemExit(f"No vectors yet. Run: uv run --extra vectors python -m st.index.vectors")
    z = np.load(OUT)
    db = sqlite3.connect(DB_PATH)
    if str(z["fingerprint"]) != _fingerprint(_rows(db)):
        raise SystemExit("The index was rebuilt since the vectors were made: re-run st.index.vectors")
    return z["ids"], z["nodes"], z["works"], z["vecs"].astype(np.float32)


def search(q: str, works: list[str] | None = None, k_per_work: int = 10) -> list[tuple[str, str, float, int]]:
    """[(node_id, work_id, cosine, chunk_id)] ranked by each node's best chunk, top k per work."""
    ids, nodes, wks, vecs = _load()
    qv = next(iter(_model().query_embed([q])))
    qv = qv / np.linalg.norm(qv)
    mask = np.isin(wks, works) if works else np.ones(len(ids), bool)
    idx = np.nonzero(mask)[0]
    sims = vecs[idx] @ qv
    out, seen, per = [], set(), {}
    for j in idx[np.argsort(-sims)]:
        n, w = str(nodes[j]), str(wks[j])
        if n in seen or per.get(w, 0) >= k_per_work:
            continue
        seen.add(n)
        per[w] = per.get(w, 0) + 1
        out.append((n, w, float(vecs[j] @ qv), int(ids[j])))
        if works and all(per.get(x, 0) >= k_per_work for x in works):
            break
    return out


def hybrid(q: str, works: list[str], k_per_work: int = 10, depth: int = 50) -> list[tuple[str, str, float]]:
    """Reciprocal rank fusion of BM25 and vector node rankings, per work."""
    out = []
    for w in works:
        score: dict[str, float] = {}
        for rank, h in enumerate(Q.search(q, works=[w], k_per_work=depth), 1):
            score[h.node_id] = score.get(h.node_id, 0) + 1 / (RRF_K + rank)
        for rank, (n, _, _, _) in enumerate(search(q, [w], depth), 1):
            score[n] = score.get(n, 0) + 1 / (RRF_K + rank)
        out += [(n, w, s) for n, s in sorted(score.items(), key=lambda x: -x[1])[:k_per_work]]
    return out


if __name__ == "__main__":
    build()
