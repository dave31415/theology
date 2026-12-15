# 10 · Search past conversations

A search box over a reader's own Past conversations, covering their questions, the answers and
the sources cited, with snippets. Choosing a result opens the conversation at the matching
question. It needs no model calls.

## Why

Past conversations is a list of titles by date. With a few dozen conversations, "what did Theo
say about the Sabbath?" means opening them one by one. The project's owner already has 98.

## What the reader sees

At the top of **Past conversations**: *Search your conversations…*

> **Sabbath and the Lord's Day** · 3 December
> …WCF 21.7 says the day was "changed into the first day of the week, which in Scripture is
> called the Lord's day"…
>
> **What do our standards say about recreation?** · 27 November
> …the WLC's answer on the fourth commandment (Q. 117) forbids "unnecessary thoughts, words or
> works, about our worldly employments or recreations"…

- **Results**:
  - one line per *question* that matches, not per conversation;
  - ranked by relevance (BM25), with the newest first among equal scores;
  - each with the conversation's title, date and a snippet with the matched words emphasised.
- **Choosing one** opens the conversation (as today) scrolled to that question, with the matched
  words highlighted briefly.
- **Filters**: "Questions only" (search only what the reader asked), and a date range.
- The search runs as you type, after a short pause: it is a local FTS query, so it is fast and
  free.
- **Privacy**: only the reader's own conversations, the same rule as the list (`_mine`). The owner
  searches their own too; the admin page is the place for anyone else's.

## Data

The conversations are Markdown files in `conversations/`, written by the Stop hook. They belong to
readers through `saved_sessions()` and `chats`. The search index goes in `app.db`:

```sql
-- src/theo/store/app.sql
-- Search over saved conversations (theo.chat.search): one row per question and answer.
CREATE VIRTUAL TABLE IF NOT EXISTS conversation_fts USING fts5(
  question, answer, sources,
  name UNINDEXED, turn UNINDEXED, user_id UNINDEXED, date UNINDEXED,
  tokenize='porter unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS conversation_indexed (name TEXT PRIMARY KEY, mtime REAL NOT NULL);
```

- **Filling it** (`src/theo/chat/search.py`, which owns these tables):
  - `refresh(app)` compares each file's modification time with `conversation_indexed`, and
    re-indexes changed or new files and removes rows for deleted ones.
  - It runs when the search is first used after the server starts, and then before each search if
    more than 30 seconds have passed. A conversation saved a moment ago is found without a hook
    having to know about the index.
  - With about a hundred files, a full rebuild takes well under a second.
- **Splitting a file into turns**: use the same parsing the saved-conversation view uses
  (`st.conversation.parse` where the transcript exists, and otherwise the Markdown's own question
  headings). The turn number is what lets a result open at the right question.
- **The answer text indexed** is the Regular answer, plus Terse and Extended where they are kept,
  so that words from any version are found.
- **Deleting a conversation** (`theo.chat.forget`) also deletes its rows, in the same
  transaction as the rest of the forgetting. Add this to forget's list of places a conversation
  is kept, and to its test.

## Back end

`GET /api/conversations/search?q=&questions_only=&from=&to=` (`routes/chat.py`) returns `[{name,
title, date, turn, question, snippet, marks}]`:

- results are limited to the reader's own conversations (`user_id` in the index, set from
  `accounts.chat_users` when indexing, and checked again with `_mine` when returning);
- the query is passed to FTS5 safely: quote each word (the way `query._fts_query` does) so a
  reader's `"` or `-` can't break the query;
- snippets come from FTS5's `snippet()`, with markers the client turns into emphasis (not HTML).

## Front end

- The search box and results in the Past conversations view (the sidebar's list, or the
  conversations page).
- Opening a result reuses the existing conversation view, with a new `turn` parameter to scroll to
  the question.
- With the box empty, the list is today's list.

## Tests

- Pytest:
  - indexing picks up a new file, a changed file and a deleted file;
  - one reader can't find another's conversation;
  - deleting a conversation removes it from search;
  - punctuation in queries doesn't raise an error.
- `tests/test_settings.py`'s SQL checks cover the new statements (named, in the owning module).
- Web: results open at the right turn.

## What's New

"Search your past conversations: the box at the top of Past conversations finds any question or
answer by its words, and opens the conversation at that place."

## Open questions

- Should the search also cover public links the reader has made? They are copies of the same
  conversations, so no.
- Search by source ("every conversation that cited Owen")? The `sources` column makes this
  possible; an "author:" filter could come later if it is wanted.
