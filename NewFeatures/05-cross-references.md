# 05 · Cross-references in the reader

Beside any verse in the Bible reader, the passages most often linked to it, ranked, each with its
text and one tap to go there. Proof-text links from the standards are marked. No graph: a ranked
list is more useful for reading.

This covers ideas #5 and #27. It needs no model calls. It uses spec 01's proof-text data to mark
links.

## Data

**OpenBible.info's cross-references**: about 340,000 verse-to-passage links, each with a vote
count from readers, derived from the Treasury of Scripture Knowledge and similar public-domain
sets. Licence CC BY, from the same provider as `texts/geo/`, credited the same way. **Check the
current licence, size and file format** (a TSV of `From Verse`, `To Verse`, `Votes`, with the
"To" side sometimes a range) before building.

- Add it to `catalog.yaml` as a `support_files` entry: `texts/crossrefs/OpenBible_Cross-References.tsv`
  (plus the licence file), with URL and checksum.
- Corrections, `data/crossrefs.yaml`:
  - `drop:` pairs that are wrong, as found;
  - `add:` pairs that are missing, especially the NT quotations of the OT if the data lacks any.

### Index

`src/st/index/sql/crossrefs.sql`, filled by `src/st/index/crossrefs.py`:

```sql
CREATE TABLE IF NOT EXISTS crossrefs (
  book_ord INT, chapter INT, verse INT,           -- from
  to_book_ord INT, to_start INT, to_stop INT,     -- to: chapter*1000 + verse, as in passages
  votes INT
);
CREATE INDEX IF NOT EXISTS crossrefs_from ON crossrefs(book_ord, chapter, verse);
```

- **Keep** pairs with votes ≥ 0. A pair with a negative score is one readers judged wrong.
- **Make links work both ways** only if the data isn't symmetric already. Check whether OpenBible
  already lists both directions; if not, add the reverse pair at index time, flagged
  `reverse = 1`, and rank reversed pairs a little lower.

## What the reader sees

In the reader, choosing a verse (or verses) adds a **Cross-references** group to the side panel's
Commentary section, under "On this passage":

> **Cross-references** for John 1:1
> - **Genesis 1:1** · In the beginning God created the heaven and the earth. ▸
> - **1 John 1:1** · That which was from the beginning … ▸
> - **Revelation 19:13** · … and his name is called The Word of God. ▸ · *also a WCF proof text* (WCF 8.2)
> - …
> [Show more (34)]

- **Ten links** by default, ranked by votes. "Show more" lists the rest.
- **Each one** shows its text in the reader's Bible, cut to about 140 characters for long
  ranges. ▸ opens it in the reader. A long press or hover shows the full passage.
- **Several verses chosen**: merge their cross-references, add up the votes of any repeated
  target, and leave out links that fall inside the chosen verses themselves.
- **Markers**:
  - *also a WCF proof text*, when both verses are proof texts under the same footnote of a
    Westminster standard (`citations`, kind `proof`, the same `node_id` and `marker`), with the
    standard named. This shows that the divines read them together.
  - *parallel* (Gospels, Kings/Chronicles), if a parallels list is added later. Out of scope
    here.
- **Credit**: "Cross-references from OpenBible.info".

The chapter view (no verse chosen) shows nothing new. Cross-references only make sense verse by
verse.

## Back end

- `st.index.crossrefs.of(db, refs, limit) -> list[dict]`, which owns the table, with the proof-text
  marker joined from `citations`.
- `st xref REF [-k N]` prints them, golden-tested.
- `GET /api/crossrefs?ref=…&version=…&limit=…`, with the verse texts from `query.verses`.

## Agent

Add to `study/CLAUDE.md`, under "Scripture": `uv run st xref REF` lists the passages most linked
to a verse. Use it to find related texts for a passage question, and still read and judge each
one, since a cross-reference is a suggestion, not an argument.

## Front end

`web/src/components/CrossRefs.tsx` in the Commentary section. The verse texts come in the same
request, to avoid one request per line.

## Tests

- Golden: `st xref "John 1:1"`, `st xref "Rom 8:28-30"` on the fixture library, with a small
  cross-reference fixture in `tests/fixtures/`.
- Index: negative-vote pairs are dropped; `data/crossrefs.yaml` drops and adds are applied; ranges
  are parsed.
- Web: merging over several verses.

## What's New

"In the Bible reader, choose a verse to see its cross-references: the passages most often linked
to it, with their words, ranked by how many readers found the link helpful. Some are marked
where the Westminster divines cited the two verses together."

## Open questions

- Does the vote ranking put the Treasury's weakest links (single shared words) low enough? Look
  through 20 well-known verses and pick a minimum votes threshold for the first ten shown.
- Phase 2, not in this spec: mark NT quotations of the OT by computing word overlap between the
  SBL Greek NT and the Septuagint (`lxx`) for linked pairs. It would be deterministic and free,
  but needs its own evaluation.

  Answer: leave out of this spec for now

**In progress 2026-12-15 (not committed):** ported from the unmerged `cross-references` branch
(0fb7c31, 0a45297) onto main's own 00/01: `st.versification` brought over, proof marks via
`query.standards_citing`, fixture test on Rom 4:11. `./check` passed. Still to do: check
`st xref "John 1:1"` on the real index, compare_library, commit, push, publish the library, deploy.
Spec 02 is next: port `through-the-centuries` (b901b53, 31a2718, fe3310c) the same way.
