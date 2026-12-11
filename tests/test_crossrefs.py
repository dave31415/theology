"""Cross-references (st.index.crossrefs): OpenBible.info's data read, corrected and made to work
both ways, the lookup over several verses with the Westminster proof-text marker, and
/api/crossrefs."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from st.bible import parse
from st.index import crossrefs
from st.index.database import IndexDb
from st.settings import load
from tests.theo_app import app

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def db() -> sqlite3.Connection:
    return IndexDb(load().index_db).connect()


def test_reading_the_data(tmp_path):
    f = tmp_path / crossrefs.DATA
    f.write_text("From Verse\tTo Verse\tVotes\t#www.openbible.info CC-BY 2026-12-07\n"
                 "Gen.1.1\tProv.8.22-Prov.8.30\t79\n"
                 "Rom.1.7\tEph.6.23-Phil.1.2\t3\n"
                 "Gen.1.1\tPhlm.1.3\t-4\n", encoding="utf-8")
    rows = crossrefs.read_data(f)
    assert rows[0] == ((1, 1, 1), (20, 8022, 8030), 79)              # a range
    assert [t for _, t, _ in rows[1:3]] == [(49, 6023, 6024), (50, 1001, 1002)]   # across books: two
    assert rows[3] == ((1, 1, 1), (57, 1003, 1003), -4)               # Philemon


def test_links_drop_add_and_reverse():
    data = [
        ((43, 1, 1), (1, 1001, 1001), 90),          # John 1:1 -> Gen 1:1, and back
        ((1, 1, 1), (43, 1001, 1001), 50),          # (the data has Gen 1:1 -> John 1:1 already)
        ((43, 1, 1), (19, 33006, 33006), -3),       # voted down: left out
        ((43, 1, 1), (20, 8022, 8023), 12),         # a range: reversed from each verse
        ((43, 1, 1), (66, 19013, 19013), 7),        # dropped
        ((43, 1, 1), (20, 8001, 8036), 9),          # too long to reverse
    ]
    drop = [((66, 19, 13), (43, 1001, 1001))]       # given the other way round: dropped both ways
    add = [((43, 1, 2), (1, 1001, 1001), 20), ((43, 1, 1), (20, 8022, 8023), 40)]
    rows = {(f, t): (n, rev) for f, t, n, rev in crossrefs.links(data, drop, add)}
    assert rows[((43, 1, 1), (1, 1001, 1001))] == (90, 0)
    assert rows[((1, 1, 1), (43, 1001, 1001))] == (50, 0)           # not added again as a reverse
    assert ((43, 1, 1), (19, 33006, 33006)) not in rows
    assert not any(t == (66, 19013, 19013) or f == (66, 19, 13) for f, t in rows)
    assert rows[((43, 1, 1), (20, 8022, 8023))] == (40, 0)           # the added pair's votes
    assert rows[((20, 8, 22), (43, 1001, 1001))] == (20, 1)          # its votes shared out
    assert rows[((20, 8, 23), (43, 1001, 1001))] == (20, 1)
    assert not any(f == (20, 8, 5) for f, t in rows)                 # Prov 8:1-36 isn't reversed
    assert rows[((43, 1, 2), (1, 1001, 1001))] == (20, 0)
    assert rows[((1, 1, 1), (43, 1002, 1002))] == (20, 1)


def test_corrections_file():
    drop, add = crossrefs.load_corrections(FIXTURES / "crossrefs.yaml")
    assert drop == [((43, 3, 16), (43, 3015, 3015))]
    assert add[0] == ((39, 4, 2), (40, 1021, 1021), 25)
    assert add[1][2] == crossrefs.ADDED_VOTES


def test_the_fixture_index():
    d = db()
    neg = "SELECT count(*) FROM crossrefs WHERE votes < 0"
    assert d.execute(neg).fetchone()[0] == 0
    # data/crossrefs.yaml's drops and adds are applied
    found = {r["ref"]: r for r in crossrefs.of(d, parse("John 3:16"))}
    assert "John 3:15" not in found
    assert "John 3:16" not in {r["ref"] for r in crossrefs.of(d, parse("John 3:15"))}
    assert found["Romans 8:32"]["votes"] == 519 and not found["Romans 8:32"]["reverse"]
    assert "Matthew 1:21" in {r["ref"] for r in crossrefs.of(d, parse("Mal 4:2"))}
    assert "Malachi 4:2" in {r["ref"] for r in crossrefs.of(d, parse("Matt 1:21"))}    # reversed


def test_several_verses_merged():
    d = db()
    one = {r["ref"]: r for r in crossrefs.of(d, parse("Rom 8:28"))}
    two = {r["ref"]: r for r in crossrefs.of(d, parse("Rom 8:29"))}
    both = crossrefs.of(d, parse("Rom 8:28-30"))
    merged = {r["ref"]: r for r in both}
    shared = set(one) & set(two) - {"Romans 8:28", "Romans 8:29", "Romans 8:30"}
    assert shared
    for ref in shared:
        assert merged[ref]["votes"] >= one[ref]["votes"] + two[ref]["votes"]
        assert {"Romans 8:28", "Romans 8:29"} <= set(merged[ref]["from"])
    # links within the chosen verses are left out
    assert not any(r["book_ord"] == 45 and r["start"] <= 8030 and r["stop"] >= 8028 for r in both)
    scores = [r["score"] for r in both]
    assert scores == sorted(scores, reverse=True)
    assert len(crossrefs.of(d, parse("Rom 8:28-30"), limit=3)) == 3


def test_westminster_proof_marker():
    d = db()
    rows = crossrefs.of(d, parse("Rom 1:20"))
    marked = [r for r in rows if r["proof"]]
    assert marked and all(p["node_id"].startswith("wcf1647.") for r in marked for p in r["proof"])
    # hidden works mark nothing
    hidden = IndexDb(load().index_db).connect(frozenset({"wcf1647", "wlc1647", "wsc1647"}))
    assert not any(r["proof"] for r in crossrefs.of(hidden, parse("Rom 1:20")))


def test_first_shown():
    links = [{"votes": v} for v in (90, 40, 12, 6, 5, 4, 3, 2, 1, 0, 0, 0)]
    assert crossrefs.first(links) == 5
    assert crossrefs.first([{"votes": 1}] * 8) == crossrefs.FIRST_LEAST
    assert crossrefs.first([{"votes": 1}]) == 1
    assert crossrefs.first([{"votes": 50}] * 30) == crossrefs.FIRST


def test_crossrefs_endpoint():
    c = TestClient(app)
    r = c.get("/api/crossrefs", params={"ref": "Rom 8:28-30", "version": "kjv", "limit": 5}).json()
    assert r["credit"] == crossrefs.CREDIT and len(r["links"]) == 5 and r["total"] > 5
    assert 1 <= r["first"] <= 5
    r = c.get("/api/crossrefs", params={"ref": "Rom 8:28-30"}).json()
    quoted = [x for x in r["links"] if x["text"]]      # those in the fixture's chapters
    assert quoted and all(x["verses"] >= 1 for x in quoted)
    assert not all(x["text"] for x in r["links"])
    assert c.get("/api/crossrefs", params={"ref": "Nowhere 1:1"}).status_code == 400
    assert c.get("/api/crossrefs", params={"ref": "Psalm 23"}).status_code == 400     # a chapter
    assert c.get("/api/crossrefs", params={"ref": "Rom 8:28", "version": "niv"}).status_code == 400
