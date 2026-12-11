"""The citation index: references found in prose (st.bible.find_refs), proof-text footnotes
(st.index.citations), and the lookups over them (st cited, /api/cited, /api/proofs)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from st.bible import find_refs, hebrew_psalm, parse
from st.index import citations
from st.index.database import IndexDb
from st.settings import load
from tests.theo_app import app

SAMPLE = Path(__file__).resolve().parent / "fixtures" / "citations_sample.json"


def refs(text: str, **kw) -> list[str]:
    return [str(r) for _, _, r in find_refs(text, **kw)]


# Real sentences from the library, and what they cite.
CASES = [
    # Hodge: Roman chapters, the comma style of his Ephesians
    ("as it is expressed in Gal. iii. 13. See also Jer. xviii. 7-10.", ["Galatians 3:13", "Jeremiah 18:7–10"]),
    ("“I take pleasure in infirmities, in distresses for Christ’s sake.” (2 Cor. xii. 10.)", ["2 Corinthians 12:10"]),
    ("Tychicus and Onesimus. Comp. Eph. 6, 21. Col. 4, 7-9. Philem. v. 12.",
     ["Ephesians 6:21", "Colossians 4:7–9", "Philemon 1:12"]),
    ("That the apostleship was a gift, or grace from God, Rom. 1, 5. Eph. 3, 7. 8.",
     ["Romans 1:5", "Ephesians 3:7", "Ephesians 3:8"]),
    ("one members one of another.\" Rom. 12, 5. 1 Cor. 10, 17; 12, 12.",
     ["Romans 12:5", "1 Corinthians 10:17", "1 Corinthians 12:12"]),
    # Strong: emphasis around references
    ("*Prov. 5:22*—“*His own iniquities shall take the wicked*”; *Heb. 12:29*—“*our God*",
     ["Proverbs 5:22", "Hebrews 12:29"]),
    ("from justice—see *Ez. 28:22*—“*I shall have executed judgments*", ["Ezekiel 28:22"]),
    # Calvin's Institutes
    ("that they were cursed until their guilt was expiated by the sacrifice of Christ (Gal. 3:10, 13)",
     ["Galatians 3:10", "Galatians 3:13"]),
    # Henry: Roman chapters, lists, '&c.'
    ("the visions of the Almighty, Dan. viii. 17; x. 9, 15; Rev. i. 17. Or, 2.",
     ["Daniel 8:17", "Daniel 10:9", "Daniel 10:15", "Revelation 1:17"]),
    ("*the Spirit was poured out* (Acts ii. 1, &c.), and thousands were converted", ["Acts 2:1"]),
    # Augustine (NPNF), footnotes
    ("[^1]: Rom ii. 13.\n[^2]: Rom. viii. 3, 4.", ["Romans 2:13", "Romans 8:3", "Romans 8:4"]),
    ("he would fall back upon what “the seed of David according to the flesh” (Rom. i. 3)", ["Romans 1:3"]),
    # Spurgeon, Jamieson-Fausset-Brown (the Online Bible's abbreviations)
    ("for in Rev 21:8 we are told that certain sinners", ["Revelation 21:8"]),
    ("{a} \"generation of Jesus Christ\" Lu 3:33 {b} \"son of David\" Ps 132:11; Mt 22:45; Ac 2:30",
     ["Luke 3:33", "Psalm 132:11", "Matthew 22:45", "Acts 2:30"]),
    ("away\" (Na 2:9; compare Joe 1:4).", ["Nahum 2:9", "Joel 1:4"]),
    # follow-ons that keep the book; verses alone in the same paragraph
    ("Heb. 2:17–18; 4:15–16 and John 3:16, 18; see ver. 5 and v. 12",
     ["Hebrews 2:17–18", "Hebrews 4:15–16", "John 3:16", "John 3:18", "John 3:5", "John 3:12"]),
    ("Matt. 10:22, and 13:4-8, with verses 19-23, and 25:8",
     ["Matthew 10:22", "Matthew 13:4–8", "Matthew 13:19–23", "Matthew 25:8"]),
    ("as in Rom. viii. 1 and 1 Cor. xv. 22; Ps. cx. 4.", ["Romans 8:1", "1 Corinthians 15:22", "Psalm 110:4"]),
    ("(Rev. 1:8; cf. 4:8)", ["Revelation 1:8", "Revelation 4:8"]),
    ("Colossians 3 and 4:1-6", ["Colossians 4:1–6"]),
    ("EXPOSITION BY C. H. SPURGEON LUKE 11:1-26", ["Luke 11:1–26"]),
    ("Rom. 1:32–2:1", ["Romans 1:32–2:1"]),
    ("Jude 3; Obad. 4", ["Jude 1:3", "Obadiah 1:4"]),
    # false references: names and words, dates, other works' titles, whole chapters
    ("Job was a man. John went. Mark 2 says that Acts 4 records it.", []),
    ("Romans 8, 9 and 10", []),
    ("Delivered on Lord’s-day morning, Mar. 25, 1857, by C. H. Spurgeon", []),
    ("Eusebius, Hist. Eccl. iii. 5; Socr. ii. 17; Strom. 7. 1; Orat. 25, 16", []),
    ("Augustine says (De Civ. De. x, 20): \"Christ Himself", []),
    ("the Babylonian Talmud (1 Chron 9:32; *Mish. Shekal.* v. 1)", ["1 Chronicles 9:32"]),
    ("Hopkins, Works, 1:235; Shedd, Dogm. Theol., 2:549", []),
]


@pytest.mark.parametrize("text,want", CASES)
def test_find_refs(text, want):
    assert refs(text) == want


def test_find_refs_positions():
    text = "See John 3:16, 18."
    got = [(text[a:b], str(r)) for a, b, r in find_refs(text)]
    assert got == [("John 3:16", "John 3:16"), ("18", "John 3:18")]


def test_verses_alone_and_commentaries():
    # a verse alone keeps the chapter of the reference before it, in the same paragraph only
    assert refs("Rom. 8:1.\n\nver. 5") == ["Romans 8:1"]
    # in a commentary a verse alone is its own passage's; a chapter and verse alone are in its book
    assert refs("Dan. viii. 17. See ver. 5 and *ch.* xxiv. 45.", within="Matthew") == \
        ["Daniel 8:17", "Matthew 24:45"]
    assert refs("as afterwards (18:11-31)", within="Judges") == ["Judges 18:11–31"]


def test_vulgate_numbering():
    # Aquinas: the Psalms and the books of Kings as the Vulgate numbers and names them
    assert refs("it is written (Ps. 118:105)", numbering="vulgate") == ["Psalm 119:105"]
    assert refs("Solomon refers (3 Kings 8:27)", numbering="vulgate") == ["1 Kings 8:27"]
    assert refs("(1 Kings 16:7)", numbering="vulgate") == ["1 Samuel 16:7"]
    assert refs("(Ps. 118:105)") == []               # read in English numbering, Psalm 118 has 29 verses
    assert hebrew_psalm(118, 105) == (119, 105) and hebrew_psalm(9, 22) == (10, 1)


def test_recall_and_precision_on_a_hand_marked_sample():
    """50 paragraphs drawn at random from every shelf (36 with something like a reference in
    them, 14 without), their references marked by hand once (tests/fixtures/citations_sample.json).
    The finder must keep its recall at 95% and its precision at 98% or above."""
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    assert len(sample) == 50
    hits = found = wanted = 0
    for p in sample:
        got = refs(p["text"], verses_alone=p["shelf"] not in ("commentaries", "sermons"),
                   numbering="vulgate" if p["node"].startswith("aquinas_summa") else "english")
        want = list(p["refs"])
        found += len(got)
        wanted += len(want)
        for r in got:
            if r in want:
                want.remove(r)
                hits += 1
    assert hits / wanted >= 0.95, f"recall {hits}/{wanted}"
    assert hits / found >= 0.98, f"precision {hits}/{found}"


def test_proof_refs():
    got, unread = citations.proof_refs("Rom. 2:14–15; Rom. 1:19–20; Ps. 19:1–4; See Rom. 1:32–2:1")
    assert [str(r) for r in got] == ["Romans 2:14–15", "Romans 1:19–20", "Psalm 19:1–4", "Romans 1:32–2:1"]
    got, _ = citations.proof_refs("Gen. 2:3; Compared with Ex. 20:11")
    assert [str(r) for r in got] == ["Genesis 2:3", "Exodus 20:11"]
    got, _ = citations.proof_refs("Rom. 3:10–12; (see verses 13–19). Eph. 2:1–3")
    assert [str(r) for r in got] == ["Romans 3:10–12", "Romans 3:13–19", "Ephesians 2:1–3"]
    got, _ = citations.proof_refs("Rom. 9:15, 18; 11:33; Eph. 1:11")
    assert [str(r) for r in got] == ["Romans 9:15", "Romans 9:18", "Romans 11:33", "Ephesians 1:11"]
    got, unread = citations.proof_refs("See chapter 5, section 4")
    assert got == [] and unread
    got, _ = citations.proof_refs("Lev. 18; Amos 2:7")           # whole chapters are kept here
    assert [str(r) for r in got] == ["Leviticus 18", "Amos 2:7"]


def test_footnotes_and_clauses():
    text = ("Although the light of nature … as to leave men inexcusable;[^1.1.1] yet are they not "
            "sufficient.[^1.1.2]\n\n[^1.1.1]: Ps. 19:1–3; Rom. 1:19–20\n[^1.1.2]: 1 Cor. 1:21\n")
    fs = citations.footnotes(text)
    assert [(f.marker, f.clause) for f in fs] == [
        ("1.1.1", "Although the light of nature … as to leave men inexcusable;"),
        ("1.1.2", "yet are they not sufficient.")]
    # the 1689's footnotes have no marker: the clause is the paragraph's start
    fs = citations.footnotes("The Holy Scripture is the only rule.\n\n[^1.1]: 2 Tim. 3:15–17")
    assert fs[0].clause == "The Holy Scripture is the only rule." and not fs[0].marked


def test_index_and_lookup(library):
    assert library["citations"]["rows"] > 0
    db = IndexDb(load().index_db).connect()
    rows = citations.cited(db, parse("Rom 1:20"), "proof")
    by_work = {r["work_id"] for r in rows}
    assert {"wcf1647", "savoy", "lbcf"} <= by_work
    first = rows[0]
    assert first["node_id"] == "wcf1647.1.1" and first["marker"] == "1.1.1"
    assert first["clause"].endswith("inexcusable;") and first["cite"] == "WCF 1.1 (1647)"
    # whole chapters and long ranges aren't indexed
    sql = "SELECT COUNT(*) FROM citations WHERE stop - start > 1000 + 30 OR start % 1000 = 0"
    assert db.execute(sql).fetchone()[0] == 0
    text = citations.cited(db, parse("Isa 40:1"), "text")
    assert text and all(r["kind"] == "text" and r["excerpt"] for r in text)
    assert citations.counts(db, ["hc.ld1.q1", "no.such"])["no.such"] == 0
    # a hidden work's citations aren't seen
    hidden = IndexDb(load().index_db).connect(frozenset({"wcf1647"}))
    assert all(r["work_id"] != "wcf1647" for r in citations.cited(hidden, parse("Rom 1:20")))


def test_cited_and_proofs_endpoints():
    c = TestClient(app)
    rows = c.get("/api/cited", params={"ref": "Rom 1:20", "kind": "proof"}).json()
    assert rows and all(r["kind"] == "proof" for r in rows)
    assert "wcf1647" not in {r["work_id"] for r in rows}      # the owner sees the PCA text instead
    assert c.get("/api/cited", params={"ref": "Nowhere 1:1"}).status_code == 400
    assert c.get("/api/cited", params={"ref": "Rom 1:20", "kind": "x"}).status_code == 400
    p = c.get("/api/proofs/hc.ld1.q1", params={"version": "kjv"}).json()
    first = p["footnotes"][0]
    assert first["marker"] == "q1a" and first["refs"][0]["ref"] == "Romans 14:7–8"
    assert c.get("/api/proofs/no.such").status_code == 404
    assert c.get("/api/proofs/hc.ld1.q1", params={"version": "niv"}).status_code == 400


# ---- The confession harmony (st.index.harmony) -----------------------------------------------------

def test_harmony_diff_runs_and_labels():
    from st.index.harmony import as_text, diff
    same = diff("as to leave men unexcusable; yet", "as to leave men inexcusable: yet", {"unexcusable": "inexcusable"})
    assert same.label == "Identical"
    # spelling and punctuation shown on request
    shown = diff("as to leave men unexcusable; yet", "as to leave men inexcusable: yet", {}, show_spelling=True)
    assert shown.label != "Identical" and "[-unexcusable;-] {+inexcusable:+}" in as_text(shown.runs)
    small = diff("There is no other Head of the Church but the Lord Jesus Christ.",
                 "There is no other head of the church but our Lord Jesus Christ.", {})
    assert small.label == "Wording only" and as_text(small.runs) == (
        "There is no other head of the church but [-the-] {+our+} Lord Jesus Christ.")
    clause = diff("He may not do it.", "He may not do it, tolerating a false religion.", {})
    assert clause.label == "Changed"
    # same + ins gives back the other text (same + del, the base's words in the other's spelling)
    other = "".join(r["text"] for r in clause.runs if r["op"] != "del")
    assert other == "He may not do it, tolerating a false religion."


def test_harmony_is_checked_when_the_index_is_built(tmp_path):
    import sqlite3
    from st.index import harmony
    from st.settings import load
    db = sqlite3.connect(tmp_path / "copy.db")
    sqlite3.connect(load().index_db).backup(db)
    bad = tmp_path / "harmony.yaml"
    bad.write_text("pairs:\n  wcf1647.1.1: {savoy: savoy.1.99, lbcf: lbcf.1.1}\n  wcf1647.1.2: {lbcf: lbcf.1.1}\n")
    with pytest.raises(ValueError) as e:
        harmony.build(db, bad)
    assert "no node savoy.1.99" in str(e.value) and "lbcf.1.1 is paired twice" in str(e.value)


def test_harmony_compare():
    index = IndexDb(load().index_db).connect()
    from st.index import harmony
    got = harmony.compare(index, "savoy.29.4")             # any member finds its group
    assert got["base"]["node_id"] == "wcf1647.28.4" and got["base"]["cite"].endswith("(1647)")
    by = {o["work"]: o for o in got["others"]}
    assert by["savoy"]["label"] == "Changed" and by["lbcf"]["label"] == "Changed"   # Savoy adds a clause
    assert [n["work"] for n in got["notes"]] == ["lbcf"]   # the note on the PCA's revision isn't shown beside the 1647
    assert got["prev"] == "wcf1647.28.3" and got["next"] == "wcf1647.28.5"
    only = harmony.compare(index, "wcf1647.28.5", "lbcf")
    assert [(o["work"], o["label"]) for o in only["others"]] == [("lbcf", "Not in the 1689")]
    assert harmony.compare(index, "wsc1647.q1") is not None
    assert harmony.compare(index, "hc.ld1.q1") is None


def test_harmony_endpoints():
    c = TestClient(app)
    # the owner's search hides the 1647 text (they see the PCA's), but the harmony still compares it
    r = c.get("/api/harmony/savoy.1.1", params={"with": "lbcf"})
    assert r.status_code == 200
    assert r.json()["base"]["node_id"] == "wcf1647.1.1" and r.json()["base"]["label"] is None
    assert [o["work"] for o in r.json()["others"]] == ["lbcf"]
    assert c.get("/api/harmony/savoy.1.1", params={"with": "nonsense"}).status_code == 400
    assert c.get("/api/harmony/hc.ld1.q1").status_code == 404
    assert [ch["chapter"] for ch in c.get("/api/harmony/overview").json()] == ["wcf1647.1", "wcf1647.28"]


def test_harmony_overview():
    index = IndexDb(load().index_db).connect()
    from st.index import harmony
    overview = harmony.overview(index)
    assert [c["chapter"] for c in overview] == ["wcf1647.1", "wcf1647.28"]
    assert overview[1]["sections"][4]["labels"] == {"savoy": "Identical", "lbcf": "Not in the 1689"}
