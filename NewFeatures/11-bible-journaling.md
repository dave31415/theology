# 11 · Bible journaling

*Built 2026-12-19.*

A private journal kept beside the Bible. A reader writes notes on verses or chapters, sees a mark in
the margin wherever they have written, and finds everything again on one searchable page. No other
reader ever sees it, Theo never reads it, and it needs no model calls.

## What the reader sees

**In the Bible reader**

- Choosing verses shows **Write** beside Cross-references, Copy and Clear. It opens an editor in the
  side panel, headed with the passage (*Romans 8:28-30*). Each chapter heading has **Write** too, for
  a note on the whole chapter.
- A small mark stands in the margin beside every verse with a note, and beside the chapter's title
  for a note on the chapter. It is a button with a label ("Your note on Romans 8:28"), so it works
  by keyboard and screen reader. It doesn't choose the verse.
- Choosing a mark opens the notes there, newest first, each with its date, to read, edit or add to.
- A note on several verses has its mark at the first, and a thin line beside the rest.
- The marks are the same whichever Bible is shown.

**My journal**, a page in the menu beside Bible

- Every entry, by date (newest first) or in the order of the Bible, with its passage, its date and
  its first lines. Choosing the passage opens the Bible there.
- A search box over every entry's words, as you type, with the matches emphasised. Typing a passage
  (*Romans 8*) finds the entries on it. Filters by book and by date.
- **New entry**, for one with no passage.
- **Download my journal** (one Markdown file) and **Delete my whole journal** (asks first).

**Writing**

- Plain text, saved as you type ("Saved" / "Not saved yet: trying again"). Empty entries aren't kept.
- An optional template (*Add my template*): questions to write under. It starts as *What does it say?
  What does it teach? What should I thank God for, confess, ask?*, and each reader can change it in My
  journal or put the standard one back. Kept in `journal.db` (`templates`), so it follows them to
  other devices.

**Not included:** sharing, reminders or streaks, drawing, and anything written by Theo (DESIGN.md
rules out devotional writing as its output). Highlighting verses in colours could follow, using the
same marks.

## Privacy

- **Other readers:** every query is limited to the signed-in user. Someone else's entry answers 404,
  the same as one that doesn't exist. This holds for the owner's account too: no route or admin page
  shows another person's journal.
- **Theo:** entries are never put in a prompt, and no `st` command reads them.
- **Logs:** no entry text in logs, errors, feedback or usage records.
- **The server's owner:** entries are stored unencrypted (decided 2026-12-19), so whoever runs the
  server could open the database file. The journal page says so in a sentence.

The browser fetches all the reader's entries and does the searching and the margin marks itself, so
the server never needs to understand the text.

## Data

A fourth database, `journal.db` (`JournalDb` in `theo.store.databases`), not `app.db`:
`deploy/copy-data.sh` copies `app.db` to development machines, and journals must not go with it.

The table is `entries` in `src/theo/store/journal.sql`: the reader, a random ID made by the browser
(so a save sent twice isn't two entries), the passages, the text, dates, and a revision that counts
saves.

- **Passages** are a list because the reader can choose verses that aren't together.
- **Numbering:** KJV (English) numbering, as `st.versification` and the cross-references use. The
  reader offers only the KJV and BSB, both in English numbering, so nothing is converted now; adding
  the Hebrew or the Statenvertaling to it would need that.

## Back end

`src/theo/journal.py` owns the table, `src/theo/routes/journal.py` the routes. All need a signed-in
user.

| Route | Does |
|---|---|
| `GET /api/journal` | all of the reader's entries |
| `PUT /api/journal/{id}` | creates or saves one, given the revision it was edited from |
| `DELETE /api/journal/{id}` | deletes one |
| `DELETE /api/journal` | deletes them all |
| `PUT /api/journal/template` | keeps the reader's own template (null: the standard one) |

- **Two devices:** saving from an old revision is refused (409) with the newer entry. The editor
  keeps the reader's version as a second entry and says so; nothing is overwritten silently.
- **Limits:** 50,000 characters an entry and 5,000 entries a reader, so the disk can't be filled.
- Responses are `Cache-Control: no-store`.
- `theo serve --no-auth` uses user 0, as elsewhere.

## Front end

- `web/src/journal.ts`: loading, saving, search, and which verses have marks (plain functions, so
  they can be tested). Entries are held in memory, not in the browser's storage, and are dropped on
  signing out.
- `JournalEditor.tsx` (side panel, target `journal:<id>`, or `journal:at:<verse>` for those on a verse) and
  `JournalView.tsx` (the page: a new `View` kind in `App.tsx`).
- `BibleReader.tsx`: Write, and the margin marks. Adding a mark must not move the text.
- Leaving with unsaved words warns first.

## Deployment

- Add `journal.db` to `deploy/backup.sh`. Backups are encrypted to the owner's key and kept 30 days,
  so a deleted entry stays in them until then; the journal page says so.
- `deploy/copy-data.sh` names the files it copies; `journal.db` must not be added.

## Tests

- One reader can't list, read, change or delete another's entries, nor can the owner.
- A save from an old revision is refused; a repeated save doesn't make two entries.
- Deleting one entry, and all, leaves other readers' alone. Limits are enforced.
- Entry text doesn't appear in the logs, including when a save fails.
- `backup.sh` names `journal.db`, and git ignores it.
- Web: marks for one verse, a range, separate verses and a chapter; search by words and by passage;
  the second copy after a conflict; a failed save is tried again.

## What's New

"Keep a journal in the Bible reader: tap verses and choose Write. A mark in the margin shows where
you have written, and My journal, in the menu, holds all your entries, with a search box. Other
readers can't see them."

## Later

- Highlighting verses in colours, with the same marks.
- Asking Theo about an entry: only if the reader sends it, each time.
