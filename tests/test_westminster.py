"""The Westminster PDFs' footnotes: every marker gets its own proof texts."""

from __future__ import annotations

from pathlib import Path

import pytest

from st.ingest.confessional import westminster
from st.ingest.confessional.westminster import CAT, parse

BODY, MARK, NOTE, REF = 9.2, 6.46, 7.38, 7.42


def page(monkeypatch, *words):
    monkeypatch.setattr(westminster, "_words", lambda pdf: [(1, 100.0, h, w) for h, w in words])
    return parse([Path("x.pdf")], CAT)


def test_a_word_ending_a_quoted_verse_is_not_a_footnote(monkeypatch):
    text, proofs = page(monkeypatch, (BODY, "chastity"), (MARK, "a"), (BODY, "words"), (MARK, "b"),
                        (NOTE, "a."), (REF, "Ps."), (REF, "16:5."), (NOTE, "follow"), (NOTE, "me."), (REF, "Job"), (REF, "31:1."),
                        (NOTE, "b."), (REF, "Col."), (REF, "4:6."))
    assert text == "chastity[m0] words[m1]"
    assert proofs == {"m0": "Ps. 16:5; Job 31:1", "m1": "Col. 4:6"}


def test_a_misprinted_letter_does_not_shift_the_notes_after_it(monkeypatch):
    _, proofs = page(monkeypatch, (BODY, "one"), (MARK, "i"), (BODY, "two"), (MARK, "k´"), (BODY, "three"), (MARK, "aa"),
                     (NOTE, "j."), (REF, "Gen."), (REF, "1:1."), (NOTE, "k."), (REF, "Gen."), (REF, "2:1."),
                     (NOTE, "aa."), (REF, "Gen."), (REF, "3:1."))
    assert list(proofs.values()) == ["Gen. 1:1", "Gen. 2:1", "Gen. 3:1"]


def test_the_import_stops_when_markers_and_footnotes_differ(monkeypatch):
    with pytest.raises(ValueError, match="2 footnote markers but 1 footnotes"):
        page(monkeypatch, (BODY, "one"), (MARK, "a"), (BODY, "two"), (MARK, "b"), (NOTE, "a."), (REF, "Gen."), (REF, "1:1."))
