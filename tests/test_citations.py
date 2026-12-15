"""The citation index (st.index.citations): the standards' proof texts with their clauses, the
references in prose, what a section is on left out, hidden works, and GET /api/cited."""

from __future__ import annotations

from fastapi.testclient import TestClient

from st import bible
from st.findrefs import plausible
from st.index import citations
from st.index import query as Q
from st.index.database import IndexDb
from st.settings import load
from tests.theo_app import app


def _db(hidden=frozenset()):
    return IndexDb(load().index_db).connect(hidden)


def test_a_proof_text_keeps_the_words_its_footnote_is_attached_to():
    body = ("There is but one only,[^2.1a] living, and true God,[^2.1b] who is infinite.\n\n"
            "[^2.1a]: Deut. 6:4\n[^2.1b]: 1 Thess. 1:9")
    rows = citations._rows("wcf.2.1", "wcf", body, True, plausible)
    assert [(r[2], r[6], r[7]) for r in rows] == [("proof", "2.1a", "There is but one only"),
                                                  ("proof", "2.1b", "living, and true God")]


def test_a_footnote_on_a_whole_paragraph_takes_its_opening_words():
    """The 1689 puts one footnote after each paragraph, with no marker in the text."""
    body = "The most wise, righteous, and gracious God doth oftentimes leave his children.\n\n[^5.5]: Rom. 8:28"
    rows = citations._rows("lbcf.5.5", "lbcf", body, True, plausible)
    assert rows[0][6:8] == ("5.5", "The most wise, righteous, and gracious God doth oftentimes leave his children.")


def test_a_section_does_not_cite_the_passage_it_is_on():
    text = "Joh 3:1-21. Night Interview of Nicodemus. Compare Ro 8:28."
    own = [(43, 3001, 3021)]                       # John 3:1-21
    rows = citations._rows("jfb.x", "jfb", text, False, plausible, own)
    assert [citations.span(r[3], r[4], r[5]) for r in rows] == ["Romans 8:28"]


def test_the_fixture_library_s_citations():
    db = _db()
    proofs = citations.cited(db, bible.parse("Rom 3:20"), ("proof",))
    assert [(r["node_id"], r["marker"], r["clause"]) for r in proofs] == [
        ("hc.ld2.q3", "q3a", "Out of the law of God."), ("hc.ld2.q5", "q5a", "In no wise")]
    text = citations.cited(db, bible.parse("Acts 4:36"), ("text",))
    assert {r["work_id"] for r in text} == {"easton", "smith_dict"}
    # Easton's "(13:1)" after "Acts 4:36" is Acts 13:1
    assert any(r["node_id"] == "easton.b.barnabas" for r in citations.cited(db, bible.parse("Acts 13:1")))


def test_hidden_works_cite_nothing():
    assert {w["work_id"] for w in Q.cited_listing(_db(frozenset({"easton"})), bible.parse("Acts 4:36"))} == {"smith_dict"}


def test_cited_endpoint():
    c = TestClient(app)
    works = c.get("/api/cited", params={"ref": "Acts 4:36"}).json()
    assert [w["work_id"] for w in works] == ["smith_dict", "easton"]
    node = works[1]["nodes"][0]
    assert node["id"] == "easton.b.barnabas" and node["times"] == 2 and "Levite (Acts 4:36)" in node["words"]
    proof = c.get("/api/cited", params={"ref": "Rom 3:20", "kind": "proof"}).json()
    assert proof[0]["nodes"][0]["words"] == "Out of the law of God."
    assert c.get("/api/cited", params={"ref": "Rom 3:20", "category": "reference"}).json() == []
    assert c.get("/api/cited", params={"ref": "Nowhere 1:1"}).status_code == 400
    assert c.get("/api/cited", params={"ref": "Rom 3:20", "kind": "sermons"}).status_code == 400


def test_a_section_s_proof_texts_footnote_by_footnote():
    found = citations.proofs(_db(), "hc.ld2")             # a Lord's Day: the questions under it
    assert [(f["node_id"], f["marker"]) for f in found][:2] == [("hc.ld2.q3", "q3a"), ("hc.ld2.q4", "q4a")]
    assert found[0]["clause"] == "Out of the law of God." and str(found[0]["refs"][0]) == "Romans 3:20"
    assert citations.proofs(_db(), "hc.ld2.q3") == found[:1]
    assert citations.proofs(_db(), "hodge") == []


def test_proof_texts_carry_their_verses():
    from st.index.scripture import proof_texts
    q5 = proof_texts(_db(), "hc.ld2.q5")
    refs = {r["ref"]: r["verses"] for r in q5[0]["refs"]}
    assert q5[0]["marker"] == "q5a" and len(refs) == 12
    assert refs["Romans 3:10"] == []                          # Romans 3 isn't in the fixture's Bible
    assert refs["Romans 8:7"][0]["text"].startswith("Because the carnal mind is enmity against God")
    import pytest
    from st.errors import NotFound
    with pytest.raises(NotFound):
        proof_texts(_db(), "wcf.99.1")
    with pytest.raises(ValueError):
        proof_texts(_db(), "hc.ld2.q3", "nonesuch")


def test_the_standards_citing_a_verse(monkeypatch):
    found = Q.standards_citing(_db(), bible.parse("Rom 3:20"))
    assert [(s["id"], s["group"], s["cite"]) for s in found] == [
        ("hc.ld2.q3", "Three Forms of Unity", "HC Q. 3 (LD 2)"), ("hc.ld2.q5", "Three Forms of Unity", "HC Q. 5 (LD 2)")]
    # a work shown in place of another is left out for a reader who can see that other
    from dataclasses import replace
    from st import catalog
    entries = catalog.entries()
    monkeypatch.setattr(catalog, "entries", lambda: {**entries, "hc": replace(entries["hc"], alternative_to="creeds")})
    assert Q.standards_citing(_db(), bible.parse("Rom 3:20")) == []
    assert len(Q.standards_citing(_db(frozenset({"creeds"})), bible.parse("Rom 3:20"))) == 2


def test_standards_and_proofs_endpoints():
    c = TestClient(app)
    assert [s["id"] for s in c.get("/api/standards", params={"ref": "Rom 3:20"}).json()] == ["hc.ld2.q3", "hc.ld2.q5"]
    assert c.get("/api/standards", params={"ref": "Nowhere 1:1"}).status_code == 400
    q5 = c.get("/api/proofs/hc.ld2.q5", params={"version": "kjv"}).json()
    assert q5[0]["refs"][5]["ref"] == "Romans 8:7" and q5[0]["refs"][5]["verses"][0]["verse"] == 7
    assert c.get("/api/proofs/hodge").json() == []
    assert c.get("/api/proofs/wcf.99.1").status_code == 404
    assert c.get("/api/proofs/hc.ld2.q3", params={"version": "nonesuch"}).status_code == 400
