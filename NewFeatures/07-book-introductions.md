# 07 · Book introductions

A short, cited introduction to each of the 66 books, shown at the top of the book in the Bible
reader: author and date, first readers and setting, structure, themes, key passages, and how the
book points to Christ. It is generated once per book from the library's own introductions
(the commentators' prefaces and "Arguments", and the Bible dictionaries), kept, and shared by
everyone.

**About 66 model calls in all**, run by the owner ahead of time, not on a reader's click.

## Why

Every study Bible opens a book this way, and readers starting Romans or Habakkuk need it. The
library has the material (Calvin's "Argument" to each commentary, Henry's and JFB's
introductions, Barnes's, Wesley's, and Smith and Easton on each book), but it is scattered and
long. The pattern of the commentary summaries (`theo/scripture/summaries.py`) already shows how to
condense sources into cited notes.

## What the reader sees

**At the start of each book** in the reader (`BibleReader.tsx`), above chapter 1, a card,
collapsed by default after the first visit to the book:

> **Introduction to Romans** ▾
>
> **Author and date.** Paul, writing from Corinth about AD 57, near the end of his third journey
> (Calvin, *Argument*; JFB). …
>
> **First readers.** A church Paul had not yet visited, of Jewish and Gentile believers… (Henry;
> Barnes)
>
> **Structure.**
> - 1:1–17 · Greeting and theme ▸
> - 1:18–3:20 · All under sin ▸
> - 3:21–5:21 · Justification by faith ▸
> - …
>
> **Themes.** …  **Key passages.** 1:16–17 ▸ · 3:21–26 ▸ · 8:28–39 ▸ …
>
> **Christ in Romans.** …
>
> *Where they differ:* Smith and JFB date Isaiah 40–66 to Isaiah; George Adam Smith to the exile.
>
> *AI-written from the introductions of Calvin, Henry, JFB and Barnes, and Smith's and Easton's
> dictionaries.* · Sources ▸

- **Section ranges** are `read:` links.
- The **Sources** list (each a `node:` link) opens the introductions it was written from.
- **Disagreement** on authorship and date is stated, not resolved. "Where they differ" names who
  holds which view, especially where the library includes a critical scholar (George Adam Smith on
  Isaiah) beside the traditional ones. The reader's lens setting doesn't change the facts
  reported.
- The **side panel** shows the same introduction when the reader chooses "Introduction" in the
  book picker. The chat can link it as `intro:Romans`.

## Gathering the sources

For each book, `theo/scripture/intros.py` gathers:

1. **The commentaries' introductory nodes**: nodes in commentary works that come before the
   book's first chapter, or are titled "Argument", "Introduction", "Preface", "Prefatory" or
   "The Argument" under the book's heading. That rule needs testing on each commentary (Calvin,
   Henry, JFB, Barnes, Wesley, G. A. Smith, Westcott, Hodge on Ephesians). Add a function in
   `st.index.passages` (`book_intros(db, book) -> list[node_id]`) and golden-test its output for
   five books. Where the rule fails, list the node IDs by hand in `data/book_intros.yaml`.
2. **Dictionary entries** under the book's name (Smith, Easton), matched as places are
   (`places.py`), with "Epistle to the Romans" and similar forms.
3. **Not** the chapters' commentary itself: the introduction is about the book.

Word budget: about 25,000 words per book, shared between the sources. Works whose licence forbids
sending their text to an external service are left out, and so are hidden works.

## Writing

- **Model**: `config.NOTES_MODEL`, one call, no tools, as for the chapter summaries.
- **Prompt**:
  - fixed headings (above);
  - "from these sources only";
  - each point names whose it is;
  - the structure is given as verse ranges the sources support; if the sources disagree on the
    outline, follow the fullest one and say whose it is;
  - "Christ in the book" follows the Reformed reading of the sources (Calvin, Henry), at most 120
    words;
  - about 450–600 words in all.
- **Checking**: every verse range in Structure and Key passages is parsed with `st.bible.parse`
  and must fall inside the book. An introduction that fails is written again once, then flagged
  on the admin page.
- **Kept** in `app.db`, in a new `book_intros` table (columns like `summaries`: book, text,
  sources, model, created, hidden).
- **Version**: a `VERSION` constant in the kept key, raised when the prompt changes, as
  `explain.VERSION` is.

### Generating them

- `uv run theo intros write [BOOK…|--all] [--again]` writes them ahead of time. About 66 × 10–15
  cents, so $7–10 in all, logged as cost kind `intro`.
- The admin page gets a **Book introductions** section like Commentary summaries: list, Hide,
  Write again.
- A book with no introduction yet shows nothing. Readers never trigger a generation.

## Back end

- `GET /api/intro?book=Romans` returns the kept introduction, or 404.
- The owner's admin routes (`routes/admin.py`) handle Hide and Write again, as for summaries.

## Front end

- `web/src/components/BookIntro.tsx`: the card in the reader, collapsed or open per book,
  remembered per browser like the reader's place (`reading.ts`).
- The side panel section reuses `SummaryView`'s rendering (Markdown with sources).

## Tests

- Golden: `book_intros` node selection for Genesis, Psalms, Isaiah, Romans and Hebrews on the real
  library, recorded with `tests/compare_library.py`, or on fixture commentaries with an
  "Argument" node.
- Unit: the range check rejects "Romans 17:1" and accepts "1:18–3:20".
- No golden test of the generated text: it is model output. Review the first ten by hand before
  writing all 66.

## What's New

"Each book of the Bible now opens with a short introduction in the reader: who wrote it and when,
its first readers, an outline you can jump around in, its themes and key passages, and how it
points to Christ, drawn from the commentators' own introductions, with their names on each
point."

## Open questions

- Should the outline come from one commentator consistently (say JFB, which outlines every
  book), to make the 66 consistent with each other? This is worth trying on ten books first.

Answer: Try out

- Do the deuterocanonical books need anything? No: the reader has the 66, and the WCF (1.3) is
  the project's reference point.
