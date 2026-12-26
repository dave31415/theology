"""The American Westminster text, made from the 1647 one and data/westminster-american.yaml."""

from __future__ import annotations

import pytest
import yaml

from st.bible import parse
from st.errors import CatalogError
from st.ingest.confessional import creeds_json
from st.ingest.confessional.westminster import CHANGES, american


def confession(*sections):
    return {"Metadata": {"CreedFormat": "Confession"}, "Data": [{"Chapter": 31, "Title": "Of Synods", "Sections": [
        {"Section": n, "Content": "", "ContentWithProofs": text, "Proofs": [{"Id": 1, "References": ["Acts.15.2"]}]}
        for n, text in sections]}]}


def built(d, wid="wcf"):
    root = creeds_json.from_data(d, wid, "T", 1647, "standards/confessions", "WCF").root
    return {n.id: n.text for top in root.children for n in (top.children or [top])}


def test_changes_rewritten_sections_and_numbering():
    d = confession((1, "Old.[1]"), (2, "Magistrates may call a synod."), (3, "It belongs to our neighbour.[1]"))
    out = built(american(d, {"changes": {"31.3": [["belongs", "belongeth"]]}, "drop": ["31.2"], "renumber": {"31.3": "31.2"},
                             "sections": {"31.1": {"text": "New.[1]", "proofs": {1: "Acts 20:17"}}}}, {"neighbour": "neighbor"}))
    assert out == {"wcf.31.1": "New.[^31.1.1]\n\n[^31.1.1]: Acts 20:17",
                   "wcf.31.2": "It belongeth to our neighbor.[^31.2.1]\n\n[^31.2.1]: Acts 15:2"}


def test_a_catechisms_proof_texts_are_placed_after_their_words():
    d = {"Metadata": {"CreedFormat": "Catechism"}, "Data": [
        {"Number": 1, "Question": "What is it?", "Answer": "To glorify God, and to enjoy him for ever."}]}
    out = built(american(d, {"proofs": {"q1": {"God": "Rom. 11:36", "for ever": "Ps. 73:25–26"}}}, {}), "wsc")
    assert out["wsc.q1"].startswith("To glorify God,[^q1.1] and to enjoy him for ever.[^q1.2]\n\n[^q1.1]: Rom. 11:36\n")


@pytest.mark.parametrize("changes", [{"changes": {"31.1": [["not there", "x"]]}}, {"changes": {"31.9": [["a", "b"]]}},
                                     {"changes": {"31.1": [["o", "x"]]}}])
def test_a_change_that_does_not_fit_stops_the_import(changes):
    with pytest.raises(CatalogError):
        american(confession((1, "Too good.")), changes, {})


def test_the_shorter_catechism_has_readable_proofs_for_every_question():
    d = yaml.safe_load(CHANGES.read_text(encoding="utf-8"))
    assert list(d["wsc"]["proofs"]) == [f"q{n}" for n in range(1, 108)]
    refs = [r for q in d["wsc"]["proofs"].values() for r in q.values()]
    refs += [r for s in d["wcf"]["sections"].values() for r in s["proofs"].values()]
    assert len(refs) > 200 and all(parse(r) for r in refs)
