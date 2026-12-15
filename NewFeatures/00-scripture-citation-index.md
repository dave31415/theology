# 00 · Scripture citation index

**Done 2026-12-15:** `st.findrefs`, `st.index.citations`, `st cited`, `GET /api/cited`. What was
built and measured is in DESIGN.md §13 ("Scripture index"). Departures from this spec: `pos` is
the reference's character offset in the node's text, and a reference in prose stores no sentence
(the words around it are cut from the node's text when shown), which keeps the table at 36 MB;
no `nodes.refs` column (`citations.counts()` counts a node's citations when asked); and the
finder is its own module, `st.findrefs`, rather than part of `st.bible`.

**Infrastructure.** This has no screen of its own; it answers *"where in the library is this
verse cited?"* for specs 01 (proof texts), 02 (interpretation through the centuries) and 05
(cross-references). DESIGN.md's M7 lists it as "Scripture index".

## Why

The `passages` table records which nodes are *on* a passage: a commentary section headed
"Romans 8:28–30", or a sermon on a text. It doesn't record the far larger number of places a verse
is *cited*: the proof texts under every WCF paragraph, Hodge's "Rom. viii. 1", or Augustine
quoting John 6. With those indexed, any verse in the reader can show every use of it in the
library, with no model involved.

## Data

A new table in the library index, filled by `st index`:

```sql
-- src/st/index/sql/citations.sql
-- Every Scripture reference in the library's text (st.index.citations).
CREATE TABLE IF NOT EXISTS citations (
  node_id TEXT, work_id TEXT,
  kind TEXT,                      -- proof (a confession's footnote) | text (a reference in prose)
  book_ord INT, start INT, stop INT, -- chapter*1000 + verse, as in passages
  marker TEXT,                    -- proof: the footnote's label ('1.1a'); text: NULL
  clause TEXT,                    -- proof: the words the footnote is attached to; text: the sentence
  pos INT                         -- order within the node, for 'the first reference' and for snippets
);
CREATE INDEX IF NOT EXISTS citations_ref ON citations(book_ord, start, stop);
CREATE INDEX IF NOT EXISTS citations_node ON citations(node_id);
```

Also, per node, a count of how many references it has (`nodes.refs INT`, or a small side table),
so spec 02 can tell a section *about* Romans 8 from one that lists Romans 8:1 among forty proof
texts.

## Extraction

`src/st/index/citations.py`, run by `st index` after the nodes are built:

1. **Proof texts.** The standards carry them as Markdown footnotes: `[^1.1a]: Rom. 2:14–15;
   Rom. 1:19–20; …`. For every footnote definition in the `standards/` works, parse its
   references with `st.bible.parse`, split on `;`. Keep "See" and "With" references (`See
   Rom. 1:32–2:1`, `With Gen. 2:24`) and flag them in `clause`'s prefix only if needed. The
   `clause` is the text in the paragraph between the previous footnote marker (or the paragraph's
   start) and this one: *"which maketh the Holy Scripture to be most necessary"*.
   - Which works carry footnotes has to be checked work by work. WCF, WLC, WSC, LBCF and
     Heidelberg do; the 1647 texts, Savoy and the others need checking.
   - Index the PCA texts (`wcf`, `wlc`, `wsc`) and give the 1647 copies (`wcf1647`, …) a
     `kind` of `proof` too, but spec 01 shows the PCA text first and the 1647 one only where
     it differs.
2. **References in prose**, in every other node: a new finder, `st.bible.find_refs(text) ->
   list[(start, end, Ref)]`, which shares the book list and alias table with `st.bible.parse`. It
   must handle the forms the old books use:
   - Roman chapter numerals: `Rom. viii. 1`, `1 Cor. xv. 22`, `Ps. cx. 4`;
   - follow-ons that keep the book: `Heb. 2:17–18; 4:15–16`, `John 3:16, 18`, `ver. 5`,
     `v. 12` (the book and chapter of the previous reference, within the same paragraph only);
   - `ch.`, `chap.`, `cf.`, `comp.`;
   - a list closed by `etc.`.
   
   The web client's `scripture.ts` has the same rules for linking, so its unit tests are a
   starting set of cases. Two risks:
   - **False positives**: "Job" as a common noun, "Acts" in prose, "Mark" as a name, "John"
     alone. Like `scripture.ts`, require a chapter for a full name, and a chapter *and* verse for
     an abbreviation.
   - **Missed references**: measure how many there are with a sample (below).
3. Commentaries also go through step 2. Their own passage (from `passages`) is the reference a
   section is *on*, and the references inside it are what it *cites*. Spec 02 uses both.

## Tools

- `st cited REF [-c category] [-k N] [--kind proof|text]`: the nodes that cite a passage,
  grouped by work, each with the clause or sentence. Golden-tested.
- The lookup server (`st server`) serves it like the other commands.
- `GET /api/cited?ref=…&kind=…` in `src/theo/routes/library.py`, with hidden works filtered out.

## Checks

- Unit tests for `find_refs` on a table of real sentences taken from Hodge, Strong, Calvin,
  Henry, Augustine and Spurgeon, including the false-positive traps above.
- **Recall sample**: pick 50 random paragraphs from across the shelves and mark their references
  by hand, once. The test keeps the finder's recall at 95% or above and its precision at 98%
  or above.
- `tests/compare_library.py` reports the new table's row counts by work, so a regression in the
  finder shows up as a drop.
- Index size: expect a few hundred thousand rows, a few tens of MB. Measure it and note it in
  DESIGN.md.

## What's New

None: this is behind the scenes. Specs 01, 02 and 05 have their own lines.

## Open questions

- Should a reference to a whole chapter ("Romans 8") count as citing every verse in it? Suggestion:
  store it as `start = ch*1000, stop = ch*1000+999`, as `passages` does, and let each feature
  decide (02 ranks whole-chapter citations below verse citations).

  Answer: No. Probably want to limit it to smaller chunks of verses.

- The fathers cite the Old Testament by LXX numbering (the Psalms especially). The Brenton
  importer already has `st.bible.lxx_psalm`. Apply it to the NPNF/ANF texts, which do it
  inconsistently? Probably not: those translations mostly give English (Hebrew) numbering.
  Check a sample.

  Answer: IDK. Try it out. 
