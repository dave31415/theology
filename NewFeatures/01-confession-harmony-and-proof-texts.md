# 01 · Confession harmony and proof texts

**Done 2026-12-15.** Part A: `st proofs`, `GET /api/proofs/{node}`, `GET /api/standards?ref=`
(the Bible reader's "In the standards"; a flat list in group order, rather than `/api/cited`
grouped by work), footnote buttons in the Passage section (`ProofTexts.tsx`). Part B:
`data/harmony.yaml` (proposed by `st.index.harmony.propose`, every pair then checked reading the
sections side by side; 12 notes), the `harmony` tables built by `st index`, `st harmony`, `GET
/api/harmony/{node}` and `/api/harmony/overview`, `HarmonyView.tsx`. Departures:

- The module is `st.index.harmony` (it reads the index, and SQL lives in `st/index/`).
- The diff compares words: punctuation, case, hyphens and the editions' spellings are ignored
  unless "Show spelling differences" is on (`;` for `,` was most of every diff otherwise).
  "Wording only" also covers a difference of two words or fewer (a short catechism answer).
- The 1647 texts are alternatives to the PCA's (shown only to readers who can't see those), so
  search never shows both; the harmony shows them to everyone (`st.licence.comparable`), and a
  link to `wcf.28.1` opens the 1647's section for a reader without the PCA's text.
- Clicking a proof text in "In the standards" opens the section with its paragraph marked, not
  the clause alone.
- The 1689's footnotes have no markers in its text (one per paragraph): its proof texts are listed
  after the text, one button per paragraph.

Open questions answered: Savoy (Apache-2.0, from Creeds.json) has proof texts, with the WCF's
markers (`[^1.1a]`); the 1689 has one footnote per paragraph. The PCA's WCF 1.2 lists the books of
the Bible in a jumbled order (a two-column table read across), so its comparison shows them all as
changed: a correction for `data/corrections.yaml`, not done here.

Two connected views of the standards, both computed from text we already hold:

- **A. Proof texts in both directions.** From a verse to the confession and catechism sections
  that cite it, and from a confession paragraph to its proof texts, shown inline.
- **B. Confession harmony.** A word-level comparison of the WCF with Savoy (1658) and the 1689
  Baptist Confession, and of the PCA text with the 1647 original, so a reader can see exactly
  where the traditions, and the American revisions, changed Westminster's wording.

No model calls. Depends on **00** (the citation index) for part A only.

---

## A. Proof texts

### What the reader sees

**In the Bible reader**, the side panel's "On this passage" (`OnThisPassage` in
`BibleView.tsx`) gains a group, **In the standards**, above the commentaries:

> **In the standards**
> - **WCF 1.1**: "which maketh the Holy Scripture to be most necessary" ▸
> - **WSC Q. 2**: "The Word of God … is the only rule to direct us" ▸
> - **HC Q. 21** (Heidelberg) ▸

- It lists every standard citing a verse in the passage shown, or in the verses chosen. The PCA
  Westminster Standards come first, then the other confessions grouped by tradition (Three Forms
  of Unity, Baptist, Congregational).
- Each line shows the *clause* the footnote is attached to, not the whole paragraph. ▸ opens the
  section in the Passage section (`node:wcf.1.1`), with that clause highlighted.
- If nothing cites the passage, the group isn't shown.
- If more than 8 standards cite it, show the Westminster ones and "and N more".

**In the confession reader** (a WCF, WLC, WSC, LBCF or Heidelberg node opened in the Passage
section), the footnote markers become buttons. Choosing `[^1.1a]` opens a small panel under the
paragraph with the proof texts' verses in the reader's Bible (the Answers setting), each with
"Open in the reader". A **Show all proof texts** toggle at the top of the node expands them all,
for anyone studying a chapter.

### Back end

- `GET /api/cited?ref=…&kind=proof` (spec 00) returns `{node_id, work_id, cite, clause,
  marker}`, with `cite` in the short form `st cite` prints (`WCF 1.1`, `WSC Q. 2`, `HC Q. 21
  (LD 7)`).
- `GET /api/proofs/{node_id}` returns, for each footnote in the node, its marker, references
  and verse texts in the requested version (`?version=kjv|bsb`). It reads the footnotes from
  `citations` (rows with `kind = 'proof'` and this `node_id`) and the verses through
  `st.index.query.verses`. The BSB's omitted verses get the KJV with the usual note
  (`st.index.scripture.omitted`).
- `st proofs NODE` prints the same, for the agent and the golden tests.

### Agent

In `study/CLAUDE.md`, under "Confessions and catechisms", add: `uv run st cited REF --kind
proof` lists the standards that use a verse as a proof text, for questions such as "is this verse
used for that doctrine?" or "what do the standards do with Romans 9?".

---

## B. Confession harmony

### What the reader sees

A **Compare** button on any WCF, WLC or WSC section (and chapter) opened in the Passage section
offers:

- **Original (1647)**: PCA text against 1647;
- **Savoy (1658)**;
- **1689 Baptist**;
- **All three**.

**Two texts** are shown as one paragraph with a word-level diff: words only the WCF has are struck
through in red, words only the other has are underlined in green, and unchanged text is plain. A
line above it says what kind of difference it is:

- *Identical*;
- *Wording only* (similarity ≥ 0.9 and no clause added or dropped);
- *Changed* (anything else);
- *Added in Savoy* or *Not in the 1689*, for sections with no counterpart.

**At the chapter level**, a table lists each section with that label, so a reader can see at a
glance that WCF 25 (the church) and 28 (baptism) changed and ch. 2 didn't.

**At the confession level**, from the WCF's entry in Sources: an overview, **Where the
confessions differ**, listing every chapter with *Changed* sections and a one-line hand-written
note (below). This is the page to link from answers about Baptist versus Presbyterian differences.

The **1647-against-PCA** view, from the same button, shows the American revisions (WCF 20.4,
23.3, 31.1–2, and WLC 109 on images of Christ) and the PCA's later amendments.

### Data: the alignment

The numbering doesn't match:

- Savoy inserts ch. 20, "Of the Gospel", so its chapters after 19 are off by one.
- The 1689 also inserts ch. 20, merges and splits the chapters on the sacraments (28 "Of Baptism
  and the Lord's Supper", 29, 30) and drops some sections.

So the alignment is a file, `data/harmony.yaml`, made once by a script and then checked by hand:

```yaml
# Which section of each confession corresponds to which WCF section. A script proposes the
# pairs by text similarity (st.harmony.propose); every pair is then checked by hand.
# note: a short, factual description of a substantive difference, written by hand, citing nothing
# beyond the texts compared. Optional.
pairs:
  wcf.1.1:   {wcf1647: wcf1647.1.1, savoy: savoy.1.1, lbcf: lbcf.1.1}
  wcf.20.1:  {wcf1647: wcf1647.20.1, savoy: savoy.21.1, lbcf: lbcf.21.1}
  wcf.28.1:  {wcf1647: wcf1647.28.1, savoy: savoy.29.1, lbcf: lbcf.29.1,
              note: "The 1689 defines baptism as for believers, and drops the seal of the covenant of grace."}
added:          # sections with no WCF counterpart
  savoy: [savoy.20.1, savoy.20.2, …]   # "Of the Gospel"
  lbcf:  [lbcf.20.1, …]                # likewise; a section the 1689 rewrote heavily (1.1) is
                                       # still paired, and its label will say "Changed"
```

- Catechisms: `wsc` against `wsc1647` and `wlc` against `wlc1647`, by question number (they
  correspond one for one; check it).
- `st index` checks that every ID in the file exists, and fails loudly if one doesn't.
- The notes are editorial. Keep them few, short and factual ("drops", "adds", "replaces"), and
  show them in a different style from the confessions' text, marked *Note*.

### Diff

Computed in Python (`src/st/harmony.py`, using `difflib.SequenceMatcher` on word tokens, with
punctuation as separate tokens and curly and straight quotes treated as equal). Spelling
differences between editions ("unexcusable"/"inexcusable", "-our"/"-or", "doth"/"does") would
otherwise drown out the real changes. Normalise them with a small list of variants in the same
file, and give the reader an option, "Show spelling differences", off by default.

- `st harmony NODE [--with savoy|lbcf|wcf1647|all]` prints the diff as text (`[-old-]{+new+}`)
  with the label. It is golden-tested, and the agent can use it.
- `GET /api/harmony/{node_id}?with=…` returns the token runs (`[{op: "same"|"del"|"ins", text}]`)
  and the label, for the client to render.
- `GET /api/harmony/overview` returns the chapter table.

### Agent

Add to `study/CLAUDE.md`: for questions about how the Baptist, Congregational or original 1647
text differs from the WCF, run `uv run st harmony wcf.N.M --with all` and quote the difference
exactly rather than describing it from memory. Link the reader to the comparison as
`[Compare WCF 28.1 with the 1689](#harmony:wcf.28.1)`, a new link kind that opens the Compare
view in the side panel.

---

## Front end

- `web/src/components/ProofTexts.tsx`: the footnote buttons and the inline verse panel.
- `web/src/components/HarmonyView.tsx`: the diff for one section and the chapter table.
  The side panel's Passage section hosts it (`harmony:<node>` link kind, handled where
  `node:` is).
- `OnThisPassage`: the new "In the standards" group.
- The diff colours must work in both themes, and must not rely on colour alone: strike-through
  and underline as well.

## Tests

- `st proofs`, `st cited --kind proof` and `st harmony`: golden output for WCF 1.1, WCF 28.1 (with
  all) and WSC Q. 1.
- `data/harmony.yaml` is valid: every ID exists, no WCF section is paired twice, and every
  Savoy/1689 section is either paired or listed as added.
- Fixture: a two-chapter WCF, Savoy and 1689 in `tests/fixtures/` (regenerated with `make.py`).
- Web: a component test for the diff rendering (struck, underlined and plain runs).

## What's New

- "In the Bible reader, the commentary list now starts with the confessions and catechisms that use
  the verses you're reading as a proof text, showing the very words each one supports."
- "Reading the Westminster Confession, tap a footnote to see its proof texts; Show all proof
  texts opens every one."
- "Compare the Westminster Confession with the Savoy Declaration, the 1689 Baptist Confession or
  its own 1647 original: the Compare button marks every word that changed."

## Open questions

- Which Savoy and 1689 editions are in the library, and do their footnotes (if any) follow the
  WCF's markers? If Savoy has no proof texts, part A covers it only through the harmony.

  Answer: IDK. See what you can find.

- Is it worth comparing the Heidelberg, Belgic or Thirty-Nine Articles with the WCF by topic? Not
  in this spec: that is a hand-made topical table, not a diff, and it can come later.

  Answer: No.
