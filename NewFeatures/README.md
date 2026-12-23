# New features: specs

These are specs for the features chosen in `BestNewFeatures.md` (from `PossibleFeaturesClaude.md`).
Each file stands alone: what the reader sees, the data, the back end (`st`, `theo`), the front end,
the agent's rules (`study/CLAUDE.md`), cost, tests, the What's New line, and open questions.

| Spec | Feature | Model calls per use | Depends on |
|---|---|---|---|
| [00](00-scripture-citation-index.md) | Scripture citation index (infrastructure, no screen of its own) | none | — |
| [01](01-confession-harmony-and-proof-texts.md) | Confession harmony and proof texts | none | 00 |
| [02](02-interpretation-through-the-centuries.md) | Interpretation through the centuries | none (optional note: one, cached) | 00 |
| [03](03-timelines.md) | Timelines | none | — (uses 04's links when built) |
| [04](04-person-and-place-pages.md) | Person and place pages | none | — |
| [05](05-cross-references.md) | Cross-references in the reader | none | 01 (marks proof texts) |
| [06](06-export.md) | Export an answer or conversation | none | — |
| [07](07-book-introductions.md) | Book introductions | 66 in all, once | — |
| [08](08-glossary.md) | Glossary | none | — |
| [09](09-library-search.md) | Library search for readers | none | — |
| [10](10-search-past-conversations.md) | Search past conversations | none | — |
| [11](11-bible-journaling.md) | Bible journaling | none | — |

## Suggested order

1. **00 then 01**: the index first, then proof texts in the reader. The confession diffs are
   independent and can go in parallel.
2. **09 and 10**: small, self-contained, and they take load off the daily allowances.
3. **06**: small; reuses the public-page rendering.
4. **04, then 03**: person/place pages first, so timeline events can link to them.
5. **05, 02, 07, 08**: in any order. 02 needs 00.

## Rules every spec follows

These come from the project's CLAUDE.md and are not repeated in every spec:

- **Never edit `texts/`.** New data goes in under `catalog.yaml` (with URL, checksum and
  licence, as a `support_files` entry), and fixes go in `data/*.yaml`.
- **SQL** tables are defined in `.sql` files (`src/st/index/sql/`, `src/theo/store/app.sql`), and
  queries live only in the module that owns the table, each named before it is run.
- **Settings** come from `st.settings` / `theo.settings` only. Routes get the databases with
  `Depends(...)`, and what reads the index takes an `IndexDb`.
- **Hidden works** (`hidden_for(user)`, owner-only works) are never shown
  to readers who can't see them. A work whose licence forbids sending its text to an external
  service is never put in a model prompt.
- **Tests:** golden output for any new or changed `st` command (`uv run pytest --update-golden`,
  then review the diff), a fixture in `tests/fixtures/` for any new data, and
  `tests/compare_library.py` after any change to `src/st/ingest/` or `src/st/index/`. Run `./check`
  before committing.
- **What's New:** each spec gives a draft line for `web/src/whatsNew.ts`, in plain words, for the
  day it ships.
- **Credit** the data's provider wherever its data is shown (OpenBible.info, Theographic).
- **Answer blocks** (`map`, `family`, and here `timeline`) are the agent's only way to draw.
  `study/CLAUDE.md` says when to draw one, and the agent never draws in HTML, SVG or ASCII.
