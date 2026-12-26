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

### 2026-11-28 · data-problem · open
**What happened:** Calvin's Institutes chapters (e.g. calvin_inst.b3.ch21-24) are not split into their numbered sections, so citations stop at chapter level and section numbers have to be read from paragraph text; page numbers jump into the 2000s in Bk 3 ch. 7 onward (e.g. 2202).
**Suggestion:** Split Institutes chapters into section nodes (calvin_inst.b3.ch21.s5) during ingest and check the CCEL page-break mapping after Bk 3 ch. 6.
**Evidence:** Question on Calvin and predestination; st find in calvin_inst.b3.ch21/ch23 returned paragraphs starting '5.' and '4.' with no section node; toc shows b3.ch6 p.582 then b3.ch7 p.2005

### 2026-11-28 · slow-lookup · open
**What happened:** Comparing the systematics on predestination took about 19 st calls; Berkhof's verdict paragraph inside a 4,253-word section took four st find guesses to reach.
**Suggestion:** Have st find accept several terms with OR, or add a 'last paragraph' / --tail option to st read, so an author's conclusion is quick to reach.
**Evidence:** Follow-up to Calvin on predestination; berkhof.part1.d2.ch2.e; queries 'deserves preference', 'Infralapsarianism deserves', 'neither', 'element of truth'

### 2026-11-28 · author-missed · open
**What happened:** Hodge's main statement that 'all who die in infancy are saved' sits under ST I Introduction ch. II § 3 'Insufficiency of Natural Theology', not under soteriology; topic search didn't surface it, only st find across the whole work did.
**Suggestion:** Add a topic alias or index note mapping 'infant salvation' to hodge.vol1.intro.ch2.s3.
**Evidence:** Question on babies who die; st search 'infants dying in infancy salvation' -c theology returned hodge.vol3.part3.ch20.s12 (baptism) instead; found via st find 'all who die in infancy' -i hodge

### 2026-11-28 · tool-gap · open
**What happened:** Vectors out of date: --rerank silently fell back to keyword search with no jev scores. Also the Bible-reference query 'Matt 22:30' -c sermons returned unrelated sermons (Ps 22:8, Gen 22:14, Gal 5:22) after the one correct hit, so '22' seems to match loosely.
**Suggestion:** Rebuild vectors (st index); make reference-only queries return only sermons/passages actually on that verse; warn clearly when --rerank is skipped.
**Evidence:** Study question: Spurgeon on marriage in the afterlife; queries 'Matt 22:30' and 'Luke 20:35' -c sermons; spurgeon_mtp.v14.s842

### 2026-11-28 · tool-gap · open
**What happened:** st find matches substrings, so 'Paris' returned hundreds of 'parish' hits and couldn't be narrowed; filtering st output with grep was (rightly) blocked.
**Suggestion:** Add a whole-word option to st find (e.g. -W / --word) and perhaps an AND filter with a second term.
**Evidence:** Study question: Spurgeon on novels / pastimes in Paris; st find 'Paris' -i spurgeon_mtp (328 hits, mostly 'parish')

### 2026-11-29 · slow-lookup · open
**What happened:** Regeneration-before-faith comparison needed ~20 st calls; Boyce ch32 and Calvin Inst 3.3 are single long nodes with no subsections, so the key paragraphs (Boyce pdf p. 309 numbered arguments; Calvin 3.3.1) needed several find guesses
**Suggestion:** Split Boyce chapters and Calvin Institutes chapters into numbered sections; consider an ordo-salutis topic covering regeneration/faith order
**Evidence:** Q: is regeneration prior to faith; nodes boyce.ch32, calvin_inst.b3.ch3; finds 'precede','logical','follows faith'

### 2026-11-29 · data-problem · open
**What happened:** st topic lists hodge.vol3.part3.ch17.s2 at p. 132, but st read/st cite give p. 118 (sources: pp. 118–134)
**Suggestion:** Make st topic use the same start page as st cite for a node
**Evidence:** Question 'What is justification?'; st topic justification vs st read hodge.vol3.part3.ch17.s2

### 2026-11-29 · data-problem · open
**What happened:** Berkhof heading typo: 'The Present Sttatus of the Covenant of Works'
**Suggestion:** Add a corrections.yaml entry: Sttatus -> Status
**Evidence:** covenant of works question; node berkhof.part2.d1.ch4.d

### 2026-11-29 · slow-lookup · open
**What happened:** Full research on the covenant of works took ~16 st calls. st topic covenant-of-works was excellent, but it missed WLC Q31/Q92/Q93/Q97 and LBCF 20.1 (which use the term or are directly relevant), and the 1689's deliberate omission of WCF 7.2 only showed up through manual find across lbcf.
**Suggestion:** Let st topic include all standards nodes containing the topic's exact phrase (st find), and maybe add a 'compare parallel sections' command (wcf.7.2 vs savoy.7.2 vs lbcf.7.2) to show confessional variants side by side.
**Evidence:** covenant of works deep-dive; nodes wlc.q97, lbcf.20.1, lbcf.7.2, lbcf.19.1; queries: st topic covenant-of-works, st find 'covenant of works' -i lbcf/wcf/wlc

### 2026-11-30 · data-problem · fixed (readers can't see Grudem, which is in copyright; their chats are now told which works aren't available)
**What happened:** Grudem is listed in study-mode instructions but is not in the library (st toc grudem: no such node; st works omits it); a user asked specifically for Grudem on justification
**Suggestion:** Re-ingest Grudem or update the study CLAUDE.md shelf list
**Evidence:** Justification question; st search -w grudem returned 'No matches'

### 2026-12-01 · data-problem · fixed (CCEL mislabel; retitled in catalog.yaml)
**What happened:** In Schaff Creeds II, node schaff_creeds2.x5.x2.x1 (labelled 'The Orthodox Confession of the Eastern Church, A.D. 1643') holds text from Vatican I's Dei Filius ch. 3 ('without faith no one has ever attained justification... God has instituted the Church'). The section boundaries look wrong, so a Catholic text is cited as Orthodox.
**Suggestion:** Check the section boundaries in the Schaff vol. 2 ingest around the Greek/Russian creeds and the Vatican decrees
**Evidence:** Justification question; st find 'persevered in faith' -i schaff_creeds2.x5.x2.x1, p. 245

### 2026-12-01 · tool-gap · fixed (split_table: one node per article, ec1fa8d)
**What happened:** Formula of Concord in Schaff Creeds III is one 31,028-word node; Art. XI (election) has no node of its own, and st find can't reach its Negativa (rejected errors) without guessing phrases
**Suggestion:** Split schaff_creeds3.pt1.x4 into per-article nodes (and Affirmativa/Negativa), as done for WCF/Dort
**Evidence:** Q: Does God choose who will be saved? (Lutheran lens); st find 'Negativa', 'in us there is' in schaff_creeds3.pt1.x4 returned other articles

### 2026-12-01 · tool-gap · fixed (a reference list can change book)
**What happened:** st verse failed on a semicolon list containing '1 Cor. 6:17' (parsed as '1 Cor: 6:17'), though it worked alone
**Suggestion:** Fix multi-reference parsing so abbreviations with periods survive splitting on ';'
**Evidence:** union with Christ; st verse "John 15:5; 1 Cor. 6:17; Gal. 2:20"

### 2026-12-02 · data-problem · fixed (reindexed; push-data.sh now refuses stale vectors)
**What happened:** Vectors out of date: st topic refused to run and search fell back to keyword only
**Suggestion:** Run uv run st index; maybe warn at session start
**Evidence:** Rom 3:25 propitiation question; st topic nature-of-atonement

### 2026-12-05 · slow-lookup · open
**What happened:** Question on Gospel/Acts/Paul discrepancies needed ~15 st calls; no topic covers biblical difficulties/harmonization, so each classic case had to be looked up passage by passage
**Suggestion:** Add an 'alleged-discrepancies' (harmonization) topic to st topic, mapping classic cases (Judas' death, Acts 9:7/22:9, Matt 27:9, genealogies, Passover chronology, Gal 2/Acts 15) to the commentary nodes
**Evidence:** queries: 'apparent discrepancies contradictions between the gospels'; nodes strong.part3.ch3.t5.p2, hodge.vol1.intro.ch6.s2, calvin_harmony_gospels3.x2.x36.v9, calvin_acts2.ch22.x2.v9

### 2026-12-10 · tool-gap · open
**What happened:** Mapping Jesus' whole life needed ~16 st calls: st place takes one name at a time and st places one passage at a time, so gathering ~20 place IDs took many lookups (a shell loop was blocked in study mode).
**Suggestion:** Let st place / st places accept several names or references in one call (e.g. st place Bethlehem Nazareth Cana, or st places 'Matt 2; John 2; Mark 7'). A curated 'life of Christ' itinerary would also help.
**Evidence:** Question: full path of Jesus' life with miracle stars. Calls: st places Matt 2, John 2, Mark 5, Mark 7, John 4, Luke 7, Matt 8:28, John 1:28, Mark 8, John 11, Luke 24, Luke 18:35-19:1, Luke 9:10; st place Gergesa.

### 2026-12-10 · tool-gap · open
**What happened:** Asked to build a clickable family-tree viewer (Abraham–Jacob, Gen 11–36). Study mode can only run 'uv run st', so it can't write the HTML file; it had to be given inline for the reader to save by hand.
**Suggestion:** Give study mode a way to save artifacts (for example 'st artifact save NAME.html' writing to a gitignored artifacts/ folder), or let Theo render an html/artifact block in the answer.
**Evidence:** Patriarchs family tree request; verses read: Gen 11:10-32, 16:15, 17:5, 17:15, 19:15, 19:36-38, 20:12, 21:3, 22:20-24, 24:29, 25:1-26, 26:34, 28:9, 29:16, 29:31-35, 30:1-24, 32:28, 35:16-26, 36:1-19

### 2026-12-26 · data-problem · fixed · from a reader's chat
**What happened:** WLC Q. 141 proof-text footnotes look misaligned (restitution of goods cites Neh. 8:8; Acts 26:18; later ones are texts on reading the Word)
**Suggestion:** Check the proof-text numbering for wlc.q141 against the source
**Evidence:** uv run st read wlc.q141
**Fixed (2026-12-26):** the Westminster texts are now made from public-domain sources with their own proof texts, and the PDF importer that misread the footnotes is gone. In the library once it is rebuilt and published.
