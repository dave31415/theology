"""Which passage a commentary heading is on (st.index.passages._refs)."""

from st.index.passages import _refs


def refs(heading: str, book: str | None = None) -> list[str]:
    return [str(r) for r in _refs(heading, None, book, False)]


def test_a_passage_in_brackets_wins_over_the_chapter_number():
    # George Adam Smith's chapters are essays on the passage he names, not Isaiah's chapters
    assert refs("Chapter II. The Three Jerusalems (Isaiah 2–4)", "Isaiah") == ["Isaiah 2–4"]
    assert refs("Chapter XI. Drifting to Egypt (Isaiah 20; Isaiah 21:1–10; Isaiah 38–39)") == [
        "Isaiah 20", "Isaiah 21:1–10", "Isaiah 38–39"]


def test_a_chapter_heading_without_a_book_is_on_nothing():
    assert refs("Chapter VII. The Messiah") == []


def test_headings_already_understood_are_unchanged():
    assert refs("Romans 8:28-30") == ["Romans 8:28–30"]
    assert refs("Matthew 5:1–12; Luke 6:20–26") == ["Matthew 5:1–12", "Luke 6:20–26"]
    assert refs("Chapter VIII", "Romans") == ["Romans 8"]
    assert refs("The Sacred Oblations (Lev. 24:5-9)") == ["Leviticus 24:5–9"]
