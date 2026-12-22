"""The time limit on Jev's judgments (st.rerank): kept answers are always given; past the limit
nothing is asked."""

import json
import time

import pytest

from st import jev
from st.rerank import INSTRUCTIONS, Judge, OutOfTime, _key, deadline, rerank_hits


def judge(tmp_path) -> Judge:
    j = Judge(jev.Credentials("no-key", tmp_path / "none"), tmp_path / "theology.db")
    j.file.parent.mkdir(parents=True, exist_ok=True)
    j.file.write_text(json.dumps({"key": _key("q", "kept", INSTRUCTIONS), "noul": 0.9}) + "\n")
    return j


def test_out_of_time(tmp_path):
    j = judge(tmp_path)
    past = time.monotonic() - 1
    assert j.ask("q", "kept", until=past) == 0.9              # from the file, whatever the time
    with pytest.raises(OutOfTime):
        j.ask("q", "not kept", until=past)                    # the service is never asked
    assert deadline(5) > time.monotonic() + 4


def test_rerank_counts_what_ran_out(tmp_path, monkeypatch):
    """Candidates left unjudged when the time is up keep their search order, and are counted."""
    from st import rerank as R

    class Hit:
        def __init__(self, node_id): self.node_id, self.work_id = node_id, "w"
    j = judge(tmp_path)
    monkeypatch.setattr(R, "deadline", lambda: time.monotonic() - 1)
    monkeypatch.setattr(R.V, "embed_query", lambda q: None)
    monkeypatch.setattr(R, "best_passage", lambda db, node, qv: {"a": "not kept", "b": "kept"}[node])
    monkeypatch.setattr(R, "_held", lambda w: False)
    out = rerank_hits(None, j, "q", [Hit("a"), Hit("b")], k_per_work=2)
    assert [(h.node_id, p) for h, p in out] == [("b", 0.9), ("a", None)]
    assert j.failures[0] == 1 and "ran out" in j.failures[1]
