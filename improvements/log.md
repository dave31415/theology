# Improvement log

Appended by study mode; triaged in dev mode.

### 2026-11-27 · data-problem · resolved
**What happened:** Hodge's text cites "Rom. vii. 1" for "There is therefore now no condemnation to them which are in Christ Jesus", which is Rom. viii. 1. Probably an OCR/extraction error (viii → vii). Seen twice.
**Suggestion:** Check against the source PDF and fix; grep Hodge for other "vii." / "viii." slips near quoted verses.
**Evidence:** hodge.vol3.part3.ch17.s2 (p. ~121), hodge.vol3.part3.ch16.s8 (p. ~104); question "What does Romans 8 really say about Justification?"
**Resolution (dev, 2026-11-27):** The error is in the CCEL source PDF itself (it reads "vii."), not our extraction, so it can't be fixed by re-extracting. Added `data/corrections.yaml`, which `st ingest` applies after extraction, with both instances corrected to "viii. 1". A search of Hodge found no other "Rom. vii. 1" (other vii./viii. slips would need checking verse by verse; not done).

### 2026-11-27 · data-problem · resolved
**What happened:** Grudem ch. 47 has a heading "D. Should Women be Church Officers?" (pdf p. 821), but it was not split into its own node. It sits inside `grudem.ch47.c` ("Forms of Church Government", 12,214w), so `st read` could not target it and I had to locate it with grep and a byte offset. Other lettered sections in this chapter may also be merged.
**Suggestion:** Fix heading detection for ch. 47 (and check other chapters for lettered headings left in the body text), then re-index.
**Evidence:** question "why can't women be pastors?"; `uv run st toc grudem.ch47 -d 3` shows no D node; the heading text appears inside data/books/grudem/.../04?-ch47*.md under the {#grudem.ch47.c} node.
**Resolution (dev, 2026-11-27):** The importer skipped every outline entry containing "?" to drop each chapter's subtitle question. That also dropped lettered headings ending in "?". It now skips only unlettered and unnumbered question lines. **27 Grudem sections were restored** (342 → 369 nodes), including ch. 47 B and D, ch. 17 D and F (miracles) and ch. 32 A and B (election). Also fixed: headings shorter than 6 letters ("G. Hell") were never located. Grudem now has 4 missing headings (was 6) and Strong 6 (was 9).

### 2026-11-27 · tool-gap · resolved
**What happened:** In "How do we know Jesus even lived?", study mode grepped the raw Markdown four times to find sentences inside long sections (Orr Lect. VI, Bavinck ch. 16, Calvin *Inst.* 1.8). It skipped Butler *Analogy* Pt II ch. 7 and Bavinck *Philosophy of Revelation* Lect. 5, although both were search hits squarely on the question. It also quoted the AI-rendered *Wonderful Works* where the authentic Bavinck was available, and it didn't log any of this. (Found in dev review, not by study mode.)
**Resolution (dev, 2026-11-27):**
- Added `st find "phrase" -i <node|work>`, which returns matching paragraphs with their citation and page.
- Study rules now:
  - forbid grep;
  - start with a whole-library sweep (`-c all -k 1`);
  - include a table of which shelf leads for which kind of question;
  - prefer `bavinck_revelation` over `bavinck`;
  - add a self-check before finishing each answer.
- `research-question` now goes standards, then the leading shelf, then theology, then Scripture and commentaries.
- The conversation saver now records `st find` sections and IDs containing underscores.
**Evidence:** conversations/2026-11-27-how-do-we-know-jesus-even-lived.md; session 5898b15b.

### 2026-11-27 · author-missed · open
**What happened:** Asked "How do we know Jesus even lived?" The library has nothing written on the Christ-myth question (whether Jesus existed at all) or on the non-Christian sources that mention him (Josephus, Tacitus on Christ, Suetonius). Strong answers Strauss, Baur and Renan on the genuineness and credibility of the NT, but all of them took it for granted that Jesus existed. In Strong, Tacitus turns up only for the Neronian persecution (strong.part3.ch2.t4).
**Suggestion:** Add a public-domain work on the historical evidence for Christ, e.g. Paley, *Evidences of Christianity*, which Strong quotes at length, or Lardner, *Jewish and Heathen Testimonies*.
**Evidence:** search "historical Jesus existence testimony gospels genuineness credibility" -c all; st find Tacitus/Josephus in strong, butler_analogy, orr_view.
