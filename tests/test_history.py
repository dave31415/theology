"""Interpretation through the centuries (st.index.history): eras, focus, and the listing."""

from __future__ import annotations

import pytest

from st.bible import parse
from st.index import citations, history
from st.index.database import IndexDb
from st.settings import load


@pytest.fixture
def db():
    return IndexDb(load().index_db).connect()


@pytest.mark.parametrize("year,era", [
    (95, "early"), (599, "early"), (600, "medieval"), (1499, "medieval"), (1500, "reformation"),
    (1599, "reformation"), (1600, "puritan"), (1749, "puritan"), (1750, "eighteenth"),
    (1899, "eighteenth"), (1900, "modern"), (2002, "modern"), (None, None)])
def test_eras_by_year_at_the_boundaries(year, era):
    assert history.era_by_year(year) == era


def test_catalog_eras_override_the_year():
    assert history.era_of("edwards_works1", 1834) == "puritan"          # a later collection
    assert history.era_of("josephus", 94) is None                       # its references are Whiston's
    assert history.era_of("npnf2_09", 350, "npnf2_09.x2.x5") == "early"  # Hilary
    assert history.era_of("npnf2_09", 350, "npnf2_09.x3.x4.b1") == "medieval"   # John of Damascus
    assert history.era_of("hodge", 1871, "hodge.vol2") == "eighteenth"
    assert history.check_catalog() == []


def test_focus_is_the_share_of_references_plus_a_bonus_for_quoting():
    assert history.focus(1, 4, False) == 0.25
    assert history.focus(1, 4, True) == 0.25 + history.QUOTE_BONUS
    assert history.focus(1, 40, False) < history.MIN_FOCUS                # one of forty proof texts
    assert history.focus(2, 0, False) == 1.0                              # never more than all


def test_a_quotation_is_the_verse_s_words_beside_the_reference():
    grams = history._grams("No man can come to me, except the Father which hath sent me draw him")
    text = "As he says, “No man can come to me, except the Father draw him” (John vi. 44)."
    assert history.quoting(text, [text.index("John")], grams) == text.index("John")
    far = "No man can come to me, except the Father draw him. " + "x " * 200 + "John vi. 44."
    assert history.quoting(far, [far.index("John")], grams) is None
    assert history.quoting("See John vi. 44; Rom. ix. 13.", [4], grams) is None


def test_a_reference_in_a_footnote_is_cited_where_its_marker_is():
    text = "He says, “No man can come to me.”[^4] And so on.\n\n[^4]: John vi. 44."
    assert citations.in_body(text, text.index("John")) == text.index("[^4]")
    assert citations.in_body(text, 3) == 3


def test_a_longer_passage_counts_by_its_share_of_the_verses():
    assert citations._share(45, 9001, 9029, 9013, 9013) == pytest.approx(1 / 29)
    assert citations._share(45, 9013, 9013, 9000, 9999) == 1.0


def test_through_the_centuries_by_era(db):
    eras = history.through_the_centuries(db, parse("John 6:44"))
    assert [e["id"] for e in eras] == ["early", "medieval", "reformation", "eighteenth", "modern"]
    reformation = eras[2]["items"]
    assert [i["kind"] for i in reformation] == ["on", "cites"]
    assert reformation[0]["node_id"] == "calvin_john1.ch6.x7.v44"
    augustine = eras[0]["items"][0]
    assert augustine["quotes"] and "cometh to me" in augustine["excerpt"]   # the sentence, not the footnote
    assert all(e["more"] == 0 for e in eras)


def test_cites_are_ranked_by_focus_and_cut_at_the_threshold(db):
    eras = history.through_the_centuries(db, parse("John 6:44"), min_focus=0.06)
    assert "modern" not in [e["id"] for e in eras]                      # Berkhof's "Cf. John 6:44" (0.05)
    cut = history.through_the_centuries(db, parse("Rom 9"), most=0)
    assert all(i["kind"] != "cites" for e in cut for i in e["items"])
    assert sum(e["more"] for e in cut) >= 3


def test_hidden_works_and_proof_texts_are_left_out(db):
    hidden = IndexDb(load().index_db).connect({"npnf1_05"})
    eras = history.through_the_centuries(hidden, parse("John 6:44"))
    assert "early" not in [e["id"] for e in eras]
    proofs = {r["node_id"] for r in citations.cited(db, parse("Rom 1:20"), "proof")}
    listed = {i["node_id"] for e in history.through_the_centuries(db, parse("Rom 1:20")) for i in e["items"]}
    assert proofs and not proofs & listed
