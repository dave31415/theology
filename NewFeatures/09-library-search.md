# 09 · Library search for readers

A search box on the Sources page that searches the whole library by meaning and by words, with
the same hybrid search the agent uses, and opens each hit in the side panel. It needs no model
calls and doesn't count against the daily allowance.

## Why

Readers sometimes want *the passage*, not an answer: "where does Owen talk about mortification
as a daily duty?", or "that bit in Spurgeon about the thief on the cross". Today the only way is
to ask Theo, which spends a question and a few minutes. The search the agent uses (FTS5 BM25 plus
`bge-small` embeddings, reciprocal rank fusion, `st.index.vectors.hybrid_search`) already runs
inside the resident lookup server.

## What the reader sees

**At the top of the Sources page**: *Search the library…*, with filters:

- **Shelf**: All, Standards, Theology, Commentaries, Sermons, Fathers, Practical, … (the
  catalog's categories);
- **Author**: optional, a list built from the works.

**Results**, grouped by work, three hits per work at first with "more from this work":

> **Owen, *Of the Mortification of Sin in Believers*** (1656)
> - ch. 2 › "The duty of mortification" · p. 7
>   "…Do you mortify; do you make it your daily work; be always at it whilst you live…" ▸
> - ch. 4 › … ▸
>
> **Watson, *A Body of Divinity*** …

- **Each hit** shows the path of headings, the page where the work has pages, and a snippet with
  the matched words emphasised. Choosing it opens the node in the Passage section (`node:`),
  scrolled to the matching paragraph.
- **The order of works** follows the best hit in each. The search ranks the hits; the reader
  doesn't see scores.
- **Quoted phrases** (`"daily work"`) search for that exact phrase in the text, through FTS5,
  without the embeddings. This is the way to find a remembered sentence.
- **A Bible reference** typed on its own ("Rom 8:28") goes to the reader at that passage, with
  a line offering "Search the library for it instead". This reuses `/api/bible/find`'s forgiving
  reference parsing, but never its model fallback.
- **Search within this book**: on a work's outline (a work opened from Sources), a box that
  searches only that work (`within`), and finds exact phrases with `st find`.
- **Ask Theo** at the foot of the results turns the search into a question, for readers who
  wanted an answer after all.

## Back end

- `GET /api/search?q=&shelf=&author=&work=&within=&limit=` in `routes/library.py`:
  - calls `st.index.vectors.hybrid_search` (or `query.search` for quoted phrases) through
    the lookup server client, as the agent's commands do;
  - leaves out hidden works for this reader (`hidden_for(user)`);
  - **never reranks with Jev**: `--rerank` makes an external call and costs money. Plain hybrid
    search is fast and free;
  - returns `{work_id, author, title, year, node_id, path, page, snippet, chunk_id}` per hit, with
    a per-work limit as `k_per_work` already does.
- **Snippets**: use the matched chunk, cut to about 40 words round the best-matching sentence,
  with the matched words marked by offsets (not HTML), so the client does the emphasis.
- **Opening a hit at the match**: `GET /api/node/{id}` gains an optional `chunk=` that returns the
  chunk's paragraph position, so the Passage view can scroll there and highlight it.
- **Rate**: at most 60 searches a minute per reader. A search is cheap, but the embedding of the
  query runs on the server's CPU.
- **Logging**: count searches per reader (no query text) in `app.db`'s `questions` table with
  kind `search`, so the owner can see whether it is used, without the count reducing the allowance.

## Front end

- `web/src/components/LibrarySearch.tsx` at the top of `SourcesView.tsx`, with filters as chips
  and results grouped by work.
- The search is triggered on Enter, not as you type. Each search embeds the query, and results
  that change while typing are distracting.
- The last query and its results are kept while moving between Sources and a result, so Back
  returns to them.
- **Signed-out front page**: no search. Sources there is a list to read.

## Tests

- Pytest: the route leaves out hidden works for a friend and includes them for the owner; quoted
  queries go to FTS; a bare reference is recognised.
- Golden: the existing `st search` tests cover the ranking. Add one for the snippet extraction.
- Web: grouping by work and "more from this work".

## What's New

"Search the library yourself: the box at the top of Sources finds passages in every book by
meaning or by exact words (put a phrase in quotes), and opens them at the place. Searching
doesn't use up any of your questions."

## Open questions

- Should the Bible be in the same search ("where does Scripture talk about…")? `st bible-search`
  exists. Suggestion: a **Bible** shelf in the filter that searches the reader's Bible version,
  with results opening in the reader.

  Answer: Yes

- Should searches be saved to Past conversations? No: a search isn't a conversation.

  Answer: No
