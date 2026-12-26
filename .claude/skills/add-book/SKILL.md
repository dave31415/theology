---
name: add-book
description: Add a book (a work) to the library, from CCEL or elsewhere — choosing and checking it, the catalog.yaml entry, ingest, checking the outline, the docs and What's New. Use whenever asked to add, import or ingest a book, commentary, confession or other source text, or to work through the book queue or backlog of books to add.
---

# Adding a book to the library

A book goes in through its `catalog.yaml` entry; everything after that is scripted (`st fetch`,
`st ingest`, `st index`). The judgement is in choosing the book, writing the entry and checking the
result. Do the steps in order. Keep this file up to date: when a book teaches something new (a
CCEL quirk, a citation problem, a step that was missed), add it under Lessons in the same commit.

## 1. Choose and check the book

- **Look first:** `sources/ccel_titles.yaml` (every CCEL book; `have:` marks what the library holds),
  `improvements/book-queue.md` (what answers recommend, most often first) and
  `data/book-decisions.yaml` (decided already: backlog, unavailable, rejected, buy, added).
- **Copyright: check the translation or edition, not the original.** US public domain = published
  before 1931 (moves forward each January). The original being 1525 doesn't help if CCEL's English
  is a 1931 revision (Luther, *Bondage of the Will*: Atherton 1931, out until 2027). Read the ThML
  `<DC>` / `<electronicEdInfo>` header and CCEL's page for the edition and translator, and note it
  in the catalog `display` or `page_note` when it isn't obvious (the Lutheran *Apology*: Bente/Dau,
  *Triglot Concordia*, 1921). Copyrighted books the owner supplies are owner-only
  (`serve_to_others: false`, `send_to: [answering_model]`); never add one otherwise.
- **Check there is text.** Some CCEL books are page images only (the Treasury of David, all six
  volumes; Pusey's *Minor Prophets*): the XML has ~500 words. Count before anything else:
  `sed 's/<[^>]*>//g' file.xml | wc -w`. Image-only and scan-only books go to the backlog
  (`data/book-decisions.yaml`, status `backlog`, with a note) for the scan importer.
- **Not already held** under another title or inside a collection (Edwards, *End of Creation*, is
  in `edwards_works1`; Augustine's anti-Pelagian works are NPNF1 5). `uv run st works`, and grep
  the catalog.

## 2. Fetch the file

- Download into `texts/<category>/Author_Title[_Qualifier].xml` — underscores between fields,
  hyphens within them (`Owen_Of-Temptation.xml`). Never edit files in `texts/`; fix text errors in
  `data/corrections.yaml`.
- CCEL ThML is `https://ccel.org/ccel/<first letter>/<author>/<book>.xml`, from the `ccel:` path in
  `ccel_titles.yaml` (`owen/temptation` → `…/ccel/o/owen/temptation.xml`). Send a plain
  User-Agent (`st-library`).
- Record `sha256` (`shasum -a 256`) in the entry's `files:`.
- Categories: `theology/systematic`, `theology/monographs`, `standards/confessions`,
  `standards/catechisms`, `standards/church_order`, `commentaries`, `fathers`, `practical`,
  `ministry`, `apologetics`, `history`, `background`, `reference`, `sermons`. Systematic is for
  whole-system works (bodies of divinity); a book on one doctrine is a monograph.

## 3. Write the catalog entry

Copy a neighbour of the same kind (a CCEL monograph: `owen_temptation`; a Fathers volume:
`npnf1_05`; a commentary: Calvin on Romans). Fields: `id` (short, lowercase), `kind: work`,
`author`, `title`, `cite`, `display` (author, title and year as readers see it), `year`,
`tradition`, `category`, `tags`, `pages` / `page_note`, `licence`, `ingest`, `files`. Insert new
works before `- id: wcf`, grouped with their kind.

- **Citations.** Citations use the author's last word unless `cite.name` is set. Set it whenever
  that word isn't a surname: "Augustine of Hippo" → `Augustine`, "Anselm of Canterbury" →
  `Anselm`, an editor's "(ed.)", a translator, a council. Give `cite.abbr` a short title
  (`Temptation`, `NPNF1 5`, `Works 1`), and check it doesn't repeat the name ("Edwards, Edwards,
  Works 1" was a bug).
- **Title.** Keep `title` short enough for the book queue to match the way answers name the book
  (Owen's *Indwelling Sin*: the full CCEL title failed to match); the long form can go in
  `display`.
- **Licence:** public domain is `status: public-domain`, `terms: public domain`,
  `send_to: [answering_model, judges]`.
- **Commentaries:** `ingest: {importer: ccel, commentary: true}` splits at CCEL's
  `<div class="Commentary">` passages, so the Bible reader and `st commentary` find each comment.
  A commentary without those markers (Westcott on Hebrews) is ingested by chapter and retitled with
  its passage ("Chapter 1. Hebrews 1").

## 4. Shape the structure

`ingest: {importer: ccel, levels: […], skip: […], retitle: {…}}` (`src/st/ingest/thml.py`).

- **Look at the division tree first:** list each `<divN>`'s `title`, `id` and `shorttitle` with a
  few lines of Python (lxml), and decide what each depth is. `levels` names them, top down
  (`[Part, Book, Chapter, Section]`); they become IDs and citation labels.
- **Skip** (regexes on div titles) what isn't text: indexes ("Index of Subjects", "Subject
  Indexes"), second title pages, lists of illustrations. Title pages, contents and plain "Index" are
  skipped already; prefaces and dedications are kept as front matter.
- **Retitle** (div title or div `id` → heading) where CCEL's headings are poor: bare numbers,
  "N.M" numbering (Watson), repeated titles ("Justification, continued: …" for the *Apology*'s
  parts). Prefer CCEL's own `shorttitle="Book N"` attributes to counting divisions — counting was
  off by the prefaces in the Augustine volumes. Key by div `id` when titles repeat.
- **Verse tables with Latin:** some of Calvin's commentaries print each passage as the KJV beside his
  Latin, with the Latin translated in the back matter. `own_version: Scripture Translations` shows that
  English in place of the Latin, with the notes on it. Used for Jonah, Micah and Nahum; check another
  volume verse by verse, and that no footnote is lost.
- **Make retitle patterns specific:** a pattern for "I. …" caught "INDEX." and produced
  "Introduction: Ndex" in Westcott.

## 5. Ingest and check

```
uv run st catalog --check
uv run st ingest <id>
uv run st toc <id>             # and st toc <id>.<node> for the big parts
uv run st search '<a phrase from the book>' -w <id>
```

- The outline reads like the book's contents: real titles, no index or title-page nodes, no
  "Ndex"-style mangling, nothing doubled.
- Look at node sizes: a section of 20k+ words is worth a look for a missed level. Some are just
  long (a Watson petition of 52k, an Owen chapter of 21k) — accept those.
- The citation in search results reads right: "Augustine, NPNF1 5 …", not "Hippo, …".
- Then `uv run st index` (only changed chunks are re-embedded; a big batch can take most of an
  hour — run it in the background).

## 6. Bookkeeping, in the same commit

- `uv run python -m st.ccel_titles` re-marks `have:` in `sources/ccel_titles.yaml`.
- `data/book-decisions.yaml`: an `added` entry only if the book queue's name for it doesn't match
  the catalog (a work inside a collection, another spelling of the author); remove any backlog
  entry the book clears.
- `study/CLAUDE.md`: list the book on its shelf, saying what it is good for — this is what makes
  answers use it.
- `texts/README.md` (its category's table), `CLAUDE.md` (the layout list, for notable books) and
  DESIGN.md's "Added so far" in the book backlog.
- `web/src/whatsNew.ts`: one plain-language line under today's date (several books share a line).
- Tests: `uv run pytest tests` and `uv run ruff check src tests eval` if code changed.
- Commit. **Deploy only when the user asks:** `deploy/update.sh` (code), then
  `deploy/push-data.sh` (publishes the library to its bucket, then the server pulls it).

## Lessons

Add to this list as they come up (date them).

- 2026-12-06: the 18-book CCEL batch — translation dates, image-only volumes, `cite.name`, short
  titles for queue matching, `shorttitle` retitles, specific retitle patterns (all folded into the
  steps above).
- 2026-12-06, Owen, *Perseverance*: front matter (left out of search) is decided by the title's
  *start* (`FRONT` in thml.py): "Preface…" is front matter, "A preface to the reader" and
  "Epistle dedicatory" are not. Check `st toc` for `[front_matter]` and retitle (or accept) when
  a preface is substantive — Owen's 38k-word preface argues the doctrine, so it stays searchable.
  A book whose chapters are single divisions with no headings inside (Owen) takes `levels:
  [Chapter]`; long chapters are fine, since search chunks below the node. Re-indexing one book
  takes a minute or two, not the hour a big batch does.
- 2026-12-06, re-sourcing Strong, Boyce and Wright (every file should have a URL and a checksum
  that holds; only books the owner bought have none):
  - **Project Gutenberg** HTML (`/cache/epub/N/pgN-images.html`) is built from TEI: real `<h1>`–`<h6>`
    headings (and `<div class="tei-head">` below h6), and `[pg N]` page markers, some with a
    line break inside (`\[pg\s+(\d+)\]`). Gutenberg sometimes regenerates its files; the bucket
    mirror covers a changed checksum.
  - **A web page** usually changes on every download (Cloudflare injects a per-request script), so
    its checksum can't hold. For a WordPress site fetch the post from its REST API instead
    (`/wp-json/wp/v2/posts?slug=…&_fields=id,date,modified,link,title,content`, saved as .json):
    byte-identical each time. `web_essay` reads it.
  - **A CCEL book that marks only chapters**: `ingest.sections` (a regex, number and title groups)
    starts a section at matching paragraphs (Boyce's "II. CAPITALS" lines).
  - **Replacing a book's source**: build the new one in memory and compare with the current index
    (`select id, page_start, page_end, own_words from nodes where work_id=…`) before writing: node IDs
    must not change (saved answers link to them), and differences in pages or words should be
    checked against the text, not assumed. Then move the new files aside and `st fetch` them, to
    prove the URLs and checksums hold.
