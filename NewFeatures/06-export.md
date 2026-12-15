# 06 · Export an answer or conversation

Download an answer, or a whole conversation, as **Markdown** or **PDF**, with its sources and
passages read, for a reader preparing a lesson, a paper or notes of their own.

No model calls. It reuses the public-link machinery, which already rebuilds a conversation from
its transcript on the server.

## What the reader sees

Under each answer, beside "Create public link", an **Export** menu:

- **This answer, as Markdown**: a `.md` file;
- **This answer, as PDF**: opens a print-ready page and the browser's print dialog ("Save as
  PDF");
- **The whole conversation, as Markdown / as PDF**.

The same menu is on a conversation opened from Past conversations.

The answer exported is the version being shown (Terse, Regular or Extended), as public links
already decide.

### The document

```
# What does the Westminster Confession say about assurance?

*From Theo (theo.study), 10 December 2026. Answers centre on: Reformed. Bible: KJV.*

<the answer, as Markdown>

## Sources
- Westminster Confession of Faith (PCA), 18.1–4.
- Charles Hodge, Systematic Theology, vol. III, part III, ch. 18, § 4, pp. 106–110.
- …

## Passages read
- …

---
Quotations of Scripture are from the King James Version. The sources are in the public domain
except where noted. Maps: OpenBible.info (CC BY 4.0). Family trees: Theographic (CC BY-SA 4.0).
```

- **Links**:
  - Scripture links become plain references.
  - `node:` links become their text, followed by the short citation in brackets if the text
    doesn't already carry it.
  - `read:`, `map:` and other side-panel links become plain text.
- **Blocks**:
  - A `map` block becomes a line: *Map: Paul's second journey: Antioch, Derbe, Lystra, … (see
    the conversation in Theo)*.
  - A `family` block becomes *Family tree: Abraham's family (see Theo)*.
  - A `timeline` block (spec 03) becomes its event list with dates.
  - Pictures of maps are out of scope for v1 (see Open questions).
- **No personal details**: no username. The settings line lists only the answer settings, which
  are fixed choices.
- **Whole conversations**: each question is a `##` heading, and the sources are listed once at
  the end, numbered, without repeats.
- **File name**: `Theo - <conversation title> - 2026-12-10.md`, with the title cut to 60
  characters and characters not allowed in file names removed.

### PDF

A server-rendered page, `/export/<conversation>?answer=<n>&format=print`, styled for print:
serif text, the light theme always, no app chrome, page numbers in the footer through CSS
`@page`, and references kept on the same line. The page calls `window.print()` when it loads.
There's no PDF library on the server: the browser's own "Save as PDF" is good enough everywhere
we support, and it adds nothing to the Docker image.

## Back end

- `src/theo/chat/export.py`:
  - `export_markdown(app, claude_home, conversation, answer: int | None, index) -> (filename, text)`;
  - `export_html(...)` for the print page.

  Both read the turns from the transcript through `st.conversation.parse`, exactly as
  `theo/public.py` does: the server never takes the text from the browser. Reuse `public.py`'s
  version choice (Terse/Regular/Extended) and folding of Go deeper. Turn the shared parts into
  functions rather than copying them.
- The citations come from `st cite` / `st sources` on the node IDs the answer cites
  (`conversation.passages_read` and the answer's Sources).
- **Routes** (`routes/chat.py` or a new `routes/export.py`):
  - `GET /api/conversations/{name}/export?answer=&format=md` returns the file with
    `Content-Disposition: attachment`;
  - `GET /export/{name}?answer=&format=print` returns the print page.

  Both have the same ownership check as `GET /api/conversations/{name}` (`_mine`). Use the
  conversation's saved name. A live chat that hasn't been saved yet exports from its session,
  through the same path public links use.
- Markdown rendering for print: markdown-it, as `/pub/` pages do, with the model's HTML shown as
  text.

## Front end

- `web/src/components/ExportMenu.tsx` beside `PublicLink`, in the answer's footer and in saved
  conversations.
- Markdown export is a plain link with `download`.
- The PDF option opens the print page in a new tab, so the conversation stays where it was.

## Tests

- Unit (pytest): a fixture transcript with a map block, a family block, Scripture links and `node:`
  links exports to the expected Markdown, as a golden file under `tests/golden/`.
- Unit: the file name is cleaned of unsafe characters.
- Ownership: another reader's conversation returns 404, as for viewing.
- Web: the menu is shown under answers and in saved conversations.

## What's New

"Export an answer or a whole conversation: under any answer, Export saves it as a document, with
its sources listed, or as a PDF ready to print."

## Open questions

- Pictures of maps and family trees in the PDF: the print page could render `MapView` and
  `FamilyView` statically (both are client-side). That means making the print page a client
  route rather than a server page. Worth it only if readers ask.
  
  Answer: Yes. Include them. 


- Word (`.docx`) export: Markdown opens in Word poorly. If teachers ask for Word, generate it from
  the same Markdown with Pandoc (a new dependency in the image), or skip it.

  Answer: skip Word doc. 
