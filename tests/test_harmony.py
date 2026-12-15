"""The confession harmony (st.index.harmony): the word diff and its labels, data/harmony.yaml's
checks, comparing a section and a chapter, the overview, and GET /api/harmony."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from st.index import harmony as H
from st.index.database import IndexDb
from st.settings import load
from tests.theo_app import app


def _db(hidden=frozenset()):
    return IndexDb(load().index_db).connect(hidden)


def test_the_diff_ignores_punctuation_case_and_the_editions_spelling():
    d = H.diff("as to leave men unexcusable; yet are they", "As to leave men inexcusable, yet are they")
    assert d["kind"] == "same" and d["runs"] == [{"op": "same", "text": "as to leave men unexcusable; yet are they"}]
    shown = H.diff("as to leave men unexcusable; yet", "as to leave men inexcusable, yet", spelling=True)
    assert H.text_diff(shown["runs"]) == "as to leave men [-unexcusable;-] {+inexcusable,+} yet"


def test_a_word_changed_is_wording_and_a_clause_added_is_a_change():
    a = "Baptism is a sacrament of the new testament, ordained by Jesus Christ, to be continued in his church."
    assert H.diff(a, a.replace("a sacrament", "an ordinance"))["kind"] == "wording"
    added = H.diff(a, a + " And those only who profess faith are to be baptized.")
    assert added["kind"] == "changed"
    assert H.text_diff(added["runs"]).endswith("church. {+And those only who profess faith are to be baptized.+}")
    # a short answer with one word changed is still wording only
    assert H.diff("to enjoy him forever.", "to enjoy him for ever.")["kind"] == "wording"


def test_a_section_s_own_words_leave_out_its_footnotes_and_a_heading_in_capitals():
    text = "WHAT MAN OUGHT TO BELIEVE\n\nGod is a Spirit,[^q4a] infinite.\n\n[^q4a]: John 4:24"
    assert H.plain(text) == "God is a Spirit, infinite."
    assert H.plain("what duty God requires of man.[^q5b] WHAT MAN OUGHT BELIEVE GOD") == "what duty God requires of man."
    assert H.plain("the Word of GOD is written.") == "the Word of GOD is written."


def test_the_file_s_problems_are_all_found():
    data = {"pairs": {"wcf.1.1": {"wcf1647": "wcf1647.1.1", "savoy": "savoy.1.1"},
                      "wcf.1.2": {"savoy": "savoy.1.1", "nonesuch": "nonesuch.1"},
                      "wcf.1.3": {"lbcf": "savoy.1.3", "note": " "}},
            "added": {"savoy": ["savoy.9.9"], "hodge": []}}
    exists = {"wcf.1.1", "wcf1647.1.1", "savoy.1.1", "wcf.1.2", "wcf.1.3"}.__contains__
    found = H.problems(data, exists, {"wcf", "wcf1647", "savoy", "lbcf"})
    assert found == ["savoy.1.1 is paired twice (wcf.1.1 and wcf.1.2)", "wcf.1.2: unknown work 'nonesuch'",
                     "wcf.1.3: savoy.1.3 is not in lbcf", "wcf.1.3: empty note", "added: no such node savoy.9.9",
                     "added: unknown work 'hodge'"]


def test_st_index_refuses_a_harmony_that_leaves_a_section_out(tmp_path: Path):
    db = sqlite3.connect(load().index_db)
    copy = sqlite3.connect(tmp_path / "t.db")
    db.backup(copy)
    data = yaml.safe_load((Path(__file__).parent / "fixtures" / "harmony.yaml").read_text())
    data["added"]["savoy"].remove("savoy.20.1")
    (tmp_path / "h.yaml").write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="savoy.20.1 is neither paired nor listed as added"):
        H.build(copy, tmp_path / "h.yaml")


def test_the_real_harmony_file_is_well_formed():
    """Every ID is checked against the library by st index; here, what needs no library."""
    data = H.load()
    found = H.problems(data, lambda n: True, set())
    assert found == []
    assert sum(1 for b in data["pairs"] if b.startswith("wcf.")) == 171 + 0   # every section of the PCA's WCF
    assert sum(1 for b in data["pairs"] if b.startswith("wsc.")) == 107
    assert sum(1 for b in data["pairs"] if b.startswith("wlc.")) == 196
    notes = [r["note"] for r in data["pairs"].values() if r.get("note")]
    assert 0 < len(notes) <= 20 and all(len(n) <= 400 for n in notes)   # few, and short


def test_comparing_a_section_from_the_1647_text():
    """The fixture library lacks the PCA's text, as a reader who may not see it does."""
    c = H.compare(_db(), "wcf1647.28.4")
    assert [o["work"] for o in c["options"]] == ["savoy", "lbcf"]
    assert [(x["work"], x["id"], x["kind"]) for x in c["comparisons"]] == [
        ("savoy", "savoy.29.4", "wording"), ("lbcf", "lbcf.29.2", "changed")]
    assert "only proper subjects" in H.text_diff(c["comparisons"][1]["runs"])
    assert c["note"].startswith("The 1689 makes those who profess")
    only = H.compare(_db(), "wcf1647.28.5", ["lbcf"])["comparisons"]
    assert only == [{"work": "lbcf", "label": "1689 Baptist", "id": None, "kind": "missing",
                     "kind_label": "Not in the 1689", "similarity": 0, "runs": []}]
    assert H.compare(_db(), "savoy.20.1")["added"] == "Added in Savoy"
    with pytest.raises(KeyError):
        H.compare(_db(), "hc.ld2.q3")


def test_a_chapter_is_a_table_of_its_sections():
    t = H.compare(_db(), "wcf1647.28")
    assert [s["id"] for s in t["sections"]] == [f"wcf1647.28.{i}" for i in range(1, 8)]
    assert t["sections"][4]["kinds"] == {"savoy": "Identical", "lbcf": "Not in the 1689"}


def test_the_overview():
    o = H.overview(_db())
    assert o["base"] == "wcf1647" and [c["id"] for c in o["chapters"]] == ["wcf1647.1", "wcf1647.28"]
    assert o["chapters"][1]["counts"]["lbcf"]["missing"] == 3
    assert {(a["work"], a["chapter"]) for a in o["added"]} == {("savoy", "savoy.20"), ("lbcf", "lbcf.20")}


def test_hidden_works_are_not_offered():
    assert [o["work"] for o in H.options(_db(frozenset({"lbcf"})), "wcf1647.28.4")] == ["savoy"]


def test_harmony_endpoints():
    c = TestClient(app)
    one = c.get("/api/harmony/wcf1647.28.4", params={"with": "lbcf"}).json()
    assert one["cite"] == "WCF 28.4" and [x["cite"] for x in one["comparisons"]] == ["LBCF 29.2"]
    assert c.get("/api/harmony/wcf1647.28").json()["sections"][0]["cite"] == "WCF 28.1"
    assert c.get("/api/harmony/hc.ld2.q3").status_code == 404
    assert c.get("/api/harmony/nonesuch.1").status_code == 404
    assert c.get("/api/harmony/overview").json()["base"] == "wcf1647"
    # an answer's link to the PCA's text opens the 1647 for a reader without it (the fixture lacks it)
    assert c.get("/api/harmony/wcf.28.4").json()["id"] == "wcf1647.28.4"
    assert c.get("/api/harmony/wcf.28").json()["id"] == "wcf1647.28"
    # the 1647 text is offered to the owner, though hidden from them elsewhere (an alternative to the PCA's)
    assert [o["work"] for o in c.get("/api/node/savoy.29.4").json()["compare"]] == ["wcf1647", "lbcf"]
    assert c.get("/api/node/hc.ld2.q3").json()["compare"] == []
