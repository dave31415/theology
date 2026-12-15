# 08 · Glossary

Definitions of theological and biblical terms (*infralapsarian*, *ordo salutis*, *federal
headship*, *communicatio idiomatum*, *propitiation*, *ephod*), **quoted from the library's own
authors**, with their citations. They are shown when the reader points at a term in an answer, in
the side panel, and on an A–Z Glossary page.

No model calls when it is used. The definitions are quotations, not generated text.

## Why

The readers include church members new to theology. Answers quote Hodge and Berkhof, who use
technical vocabulary freely. A definition in the author's own words, a hover away, keeps the
reader reading instead of asking a follow-up question that uses up their allowance.

## What the reader sees

- **In answers**: the first occurrence of a glossary term in each answer gets a dotted underline.
  - Hovering (or tapping, on a phone) shows a card with the short definition, its citation and
    "More ▸":
    > **Infralapsarianism**: "…the decree of election … logically follows the decree to permit
    > the fall…" (Berkhof, *ST* I.ii.4.D, p. …) · More ▸
  - **More** opens the side panel's Glossary section, `term:<id>`, with:
    - every definition in the library for the term (Berkhof, Hodge, Strong, Easton…), each with
      its citation and a `node:` link to read it in context;
    - **related terms** (*supralapsarianism*, *decree*, *election*);
    - **Ask Theo about this**.
- **A Glossary page** (from the sidebar, beside Sources): an A–Z list with a filter box, grouped
  into Theology, Bible, Church and worship, and Latin and Greek terms.
- **Display setting**: Settings › Display › "Underline terms with a definition" (on by default).
- **What isn't underlined**: everyday words with a theological sense (*grace*, *faith*, *sin*,
  *church*) are in the glossary but marked `underline: false`, so answers don't look like a
  dictionary. They are found on the Glossary page and through `term:` links.

## Data: `data/glossary.yaml`

```yaml
# The glossary: theological and biblical terms with definitions quoted from the library.
# Each definition is an exact quotation from a node; st index checks that the quotation is
# there (after the same normalisation as st find) and fails loudly if it isn't.
terms:
- id: infralapsarianism
  term: Infralapsarianism
  aka: [infralapsarian, sublapsarianism]
  group: theology
  underline: true
  short: berkhof                       # which definition the hover card shows
  defs:
  - node: berkhof.part1.d2.ch2.e       # node ID
    quote: "…"                         # exact words, 15–80 words
  - node: hodge.vol2.part3.ch1.s4
    quote: "…"
  related: [supralapsarianism, decree, election]
- id: ephod
  term: Ephod
  group: bible
  defs:
  - node: easton.ephod
    quote: "…"
```

**Building the list** is a dev-mode job, done once and then added to:

1. **Candidate terms** from:
   - the synonyms and names in `data/loci.yaml`;
   - Berkhof's headings;
   - the Latin phrases that appear across the systematics.

   Aim for about 250 terms at first.
2. **Definitions**, found for each term with `st search` / `st find` in Berkhof, Hodge, Strong
   and Easton. Pick the clearest sentence or two, preferring a definition stated as one
   ("Justification is a judicial act of God, in which…"). This can be done by a dev-mode agent
   session working through the list, but every entry is checked by hand before it is committed.
   The test checks the quotation exists. A person checks that it actually defines the term.
3. **Quote only works every reader may see** (`CLAUDE.md`): no owner-only or copyrighted works.

## Index and tools

- `src/st/index/sql/glossary.sql` defines `glossary(id, term, aka, grp, underline, short,
  related)` and `glossary_defs(term_id, node_id, quote, ord)`. `src/st/index/glossary.py` fills
  them and checks every quotation.
- `st term NAME` prints the definitions with citations, golden-tested. The agent can use it too:
  `study/CLAUDE.md` says to define a technical term in an answer by quoting the library, and that
  `st term` is the quick way.
- `GET /api/glossary` returns the term list, with ids, names, aliases, underline flags and short
  definitions; it is small enough to load once.
- `GET /api/glossary/{id}` returns the full entry.

## Front end

- `web/src/glossary.ts` builds one regular expression from the terms and their aliases (whole
  words only, case-insensitive except for all-capital entries) and marks the first match per
  answer, after `scripture.ts` has linked references. It skips code, links, headings and
  quotations of Scripture. It works like `scripture.ts` and has unit tests like it.
- `web/src/components/TermCard.tsx` is the hover card (focusable, Escape closes it).
  `GlossaryView.tsx` is the side panel section and the A–Z page.
- **Public pages** (`/pub/`) show the underline and a plain `title` tooltip with the short
  definition. The server renders the HTML, so add the marking to that rendering, or leave it out
  of public pages in v1.

## Tests

- Index: every quotation is found in its node (this test does most of the work), every
  `related` ID exists, and no alias is claimed by two terms.
- Golden: `st term infralapsarianism`, `st term ephod`.
- Web: marking takes the first occurrence only, never inside links or code, and respects
  `underline: false`.

## What's New

"A glossary: technical words in answers (like 'infralapsarian' or 'propitiation') are underlined.
Point at one to see its definition in the words of Berkhof, Hodge or the Bible dictionaries, and
choose More for every definition and related terms. The Glossary page lists them all."

## Open questions

- Should Greek and Hebrew words (*hilasterion*, *hesed*) be in the glossary? Only when a library
  author defines them. That can wait until there is original-language data.

  Answer: Only when a library author defines them

- Should the agent link terms itself (`[federal headship](#term:federal-headship)`) instead of the
  client marking them? Client marking is more consistent and costs nothing. Agent links could be
  added later for terms the regular expression misses.

  Answer: Will leave up to you. 
