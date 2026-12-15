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
