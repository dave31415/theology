"""Finding Scripture references in prose (st.findrefs): the forms the old books use, the traps,
and the recall and precision on a hand-marked sample of the library's paragraphs."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from st.findrefs import find_refs

SAMPLE = Path(__file__).parent / "fixtures" / "citations_sample.yaml"


def refs(text: str) -> list[str]:
    return [str(r) for _, _, r in find_refs(text)]


@pytest.mark.parametrize("text, expected", [
    # Hodge, Owen, Henry, the Fathers: Roman chapters
    ("depart from me, ye that work iniquity.” (Matt. vii. 22, 23.) In the last day",
     ["Matthew 7:22", "Matthew 7:23"]),
    ("are Col. iii. 10, and Eph. iv. 24. In the former", ["Colossians 3:10", "Ephesians 4:24"]),
    ("see 1 Corinthians v. 1. Tholuck discusses", ["1 Corinthians 5:1"]),
    ("(Ps. xl. 6, 4; xlviii. 1, 8; lxxxvii. 3), and Matt. xii. 32, and 1 Cor. iii. 15, are quoted",
     ["Psalm 40:6", "Psalm 40:4", "Psalm 48:1", "Psalm 48:8", "Psalm 87:3", "Matthew 12:32", "1 Corinthians 3:15"]),
    ("Christ (Psalms xxvii. 8). Free me", ["Psalm 27:8"]),
    # Calvin, Berkhof, Easton: Arabic, follow-ons that keep the book
    ("thou shalt be saved,” (Rom. 10:5, 6:9). Do you see", ["Romans 10:5", "Romans 6:9"]),
    ("in II Cor. 12:2,4. Acts 1:11; 3:20,21; Heb. 9:28", ["2 Corinthians 12:2", "2 Corinthians 12:4",
                                                      "Acts 1:11", "Acts 3:20", "Acts 3:21", "Hebrews 9:28"]),
    ("Heb. 2:17–18; 4:15–16 and John 3:16, 18.", ["Hebrews 2:17–18", "Hebrews 4:15–16", "John 3:16", "John 3:18"]),
    ("the vale (Gen. 10:19). It was destroyed (19:24; Deut. 29:23).",
     ["Genesis 10:19", "Genesis 19:24", "Deuteronomy 29:23"]),
    ("Hab. 3:16: “When I heard”. So Psal. 119:120: “My flesh”", ["Habakkuk 3:16", "Psalm 119:120"]),
    # JFB's and Spurgeon's abbreviations, Strong's italics, one-chapter books
    ("(Psa 18:26), so Ps 8:6, (Pr 8:25; Ps 90:2). Joh 6:38; 1Co 15:56", ["Psalm 18:26", "Psalm 8:6",
     "Proverbs 8:25", "Psalm 90:2", "John 6:38", "1 Corinthians 15:56"]),
    ("*Heb. 12:29—“our God*; Jude 3 and Philem. 10", ["Hebrews 12:29", "Jude 1:3", "Philemon 1:10"]),
    # later in the paragraph: the last reference's chapter, or book
    ("Paul in Rom. viii. 28 says this. And in ver. 30 again, and vv. 31-33. Compare ch. ix. 11.",
     ["Romans 8:28", "Romans 8:30", "Romans 8:31–33", "Romans 9:11"]),
    ("Rom. 8:28.\n\nver. 5 stands alone in its paragraph.", ["Romans 8:28"]),
    # the comma style, where a text mostly writes it so (Hodge on Ephesians, Melanchthon)
    ("Paul teaches this in Gal. 3, 13, when he says; Rom. 15, 30; 16, 1", ["Galatians 3:13", "Romans 15:30", "Romans 16:1"]),
    ("Romans 9, 10, 11 treat of Israel; Rom. 8:28.", ["Romans 8:28"]),
    # traps: names, whole chapters, the Apocrypha, other books' chapters, verses that don't exist
    ("Mark 3 and John 1 met Job. In Acts the 12 apostles; Romans 8 is grand.", []),
    ("Ecclus. 24:15; Wisd. ii. 23; Ep. 28; Hist. Eccl. Lib. v., c. 23", []),
    ("Psalm 30:1 says. Chasidim (Ber. v. 1 and 32 b).", ["Psalm 30:1"]),
    ("Rom. 17:3 and Obad. 2:1", []),
    ("Rom. 8:28, 1 Cor. 2:9", ["Romans 8:28", "1 Corinthians 2:9"]),
])
def test_find_refs(text, expected):
    assert refs(text) == expected


def test_where_each_reference_stands():
    text = "See Rom. 8:28; 9:4."
    assert [(a, b, text[a:b]) for a, b, _ in find_refs(text)] == [(4, 13, "Rom. 8:28"), (13, 18, "; 9:4")]


def test_recall_and_precision_on_the_library_sample():
    """45 paragraphs drawn from every shelf, their 60 references marked by hand: the finder finds
    at least 95% of them, and at least 98% of what it finds is right."""
    sample = yaml.safe_load(SAMPLE.read_text())
    expected = found = right = 0
    for s in sample:
        got = refs(s["text"])
        expected += len(s["refs"])
        found += len(got)
        right += sum(1 for r in got if r in s["refs"])
    assert right / expected >= 0.95, f"recall {right}/{expected}"
    assert right / found >= 0.98, f"precision {right}/{found}"
