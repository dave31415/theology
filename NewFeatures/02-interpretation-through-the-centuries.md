# 02 · Interpretation through the centuries

For any passage in the Bible reader, show how the library's writers read it, **grouped by era**:
the fathers, the medieval church, the Reformers, the Puritans and Reformed orthodox, and the
18th–19th centuries. Each era gets its commentaries, its sermons and the places its theologians
use the passage. An optional cached note says how the reading changed over time.

Depends on **00** (the citation index). No model calls apart from the optional note.

## Why

The library is unusually broad (the fathers, Aquinas, Calvin, Owen, Henry, Edwards, Hodge,
Spurgeon), but the reader's "On this passage" list today shows only commentaries and sermons
*on* the passage, in a flat list. The question readers actually have is often "has the church
always read it this way?". This answers it with sources, at no cost per view.

## What the reader sees

The side panel's Commentary section (`OnThisPassage`) gets a second tab, **Through the
centuries** (the first, **Commentaries**, is today's list):

> **Early church** (to 600)
> - Augustine, *Tractates on John* 26 · *on* John 6:44 ▸
> - Augustine, *On the Predestination of the Saints* 8 · cites John 6:44: "No man can come to me…" ▸
>
> **Medieval** (600–1500)
> - Aquinas, *Summa* I q.23 a.4 · cites ▸
>
> **Reformation** (1500–1600)
> - Calvin, *Commentary on John* 6:44 · *on* ▸
> - Calvin, *Institutes* III.24.1 · cites ▸
>
> **Puritan and Reformed orthodox** (1600–1750)
> - Owen, *Pneumatologia* … · cites ▸
> - Henry, *Commentary* · *on* ▸
>
> **Eighteenth and nineteenth centuries** (1750–1900)
> - Spurgeon, sermon 1,234, "…" (John 6:44) · *sermon* ▸
> - Hodge, *ST* II … · cites ▸
>
> [How has this been read over time?]

- **Kinds of line**:
  - *on*: a commentary section on the passage (the `passages` table);
  - *sermon*: a sermon on the text (`passages`, kind `sermon`);
  - *cites*: a place that uses the passage (`citations`, kind `text`), with the sentence that
    cites it as a snippet.
  - Proof texts in the confessions aren't repeated here; they are spec 01's "In the standards".
- **Order within an era**: *on* first, then *sermon*, then *cites*, ranked by focus (below).
  Show at most 5 *cites* per era, with "N more".
- An era with nothing is left out.
- The tab follows what the panel follows: the chapter, or the verses chosen.

## Eras

Eras are taken from the work's date, `works.year`, which is the date of writing or first
publication. Add `era` to `catalog.yaml` only where the year misleads, such as a translation or
a later collection of an older author's works:

| Era | Years | In the library now (examples) |
|---|---|---|
| Early church | to 600 | Apostolic Fathers, Justin, Irenaeus, Athanasius, Augustine, Hilary, councils |
| Medieval | 600–1500 | John of Damascus, Anselm, Aquinas |
| Reformation | 1500–1600 | Calvin, Luther's and Melanchthon's confessions |
| Puritan and Reformed orthodox | 1600–1750 | Owen, Watson, Bunyan, Henry, Arminius, Edwards (early) |
| 18th and 19th centuries | 1750–1900 | Wesley, Edwards (late), Barnes, JFB, Hodge, Spurgeon, Strong |
| 20th century and later | 1900– | Bavinck (*Philosophy of Revelation*), Berkhof |

The boundaries are conventions. State them in the panel's ⓘ ("grouped by when each was written").

## Ranking: focus

A section that lists Romans 8:28 among forty proof texts says much less about it than one built
round it. For each *cites* row:

`focus = (citations of the passage in the node) / (all citations in the node)`, plus a bonus if
the node *quotes* the verse, meaning its words appear within 200 characters of the reference.
The quote test compares in normalised KJV wording, since most of these authors quote the KJV or
the Vulgate. The fathers' translators vary, so the bonus is only a bonus.

Leave out *cites* rows with focus below a threshold (start at 0.05, and tune it on a few
well-known passages: John 6:44, Romans 9:13, James 2:24, Matthew 16:18, 1 Corinthians 11:24).

## Back end

- `st.index.query.through_the_centuries(db, refs) -> list[Era]`: joins `passages` and
  `citations` to `works` and buckets the rows by era. It respects hidden works.
- `st history REF` prints it. Golden-tested on the fixture library.
- `GET /api/history?ref=…` in `routes/library.py`.

### The optional note: "How has this been read over time?"

This follows the pattern of the commentary summaries (`theo/scripture/summaries.py`), with the
same job runner, the same kept table and the same admin controls:

- **Gathering**: the top items per era, each given a share of the word budget (say 30,000
  words in all, with no era taking more than a third). Works whose licence forbids sending
  their text to an external service are left out.
- **Prompt**: write 150–250 words on how the passage was read in each era *from these sources
  only*, naming whose reading each point is. Say plainly where the readings agree. Make no claim
  about an era the sources don't cover; say "the library has nothing on this passage from the
  medieval church".
- **Kept** in `app.db`, in a new `history_notes` table keyed by the passage (with the same columns
  as `summaries`), and shared by every reader. The admin page lists them with Hide and Write
  again.
- **Cost**: about 10 cents each (cost kind `history`). New ones count against the reader's
  daily allowance of commentary summaries.

## Agent

Add to `study/CLAUDE.md`: for "how has X been interpreted?" or "did the early church read Y this
way?", start with `uv run st history REF`, then read the leading items on each era. Present them
in chronological order.

## Front end

- `OnThisPassage` becomes tabbed: Commentaries | Through the centuries.
- `web/src/components/HistoryView.tsx` renders the eras, with the snippets shown in quotation
  marks and the cited verse emphasised.
- The note streams into the Commentary section like `SummaryView` (`history:<ref>`).

## Tests

- Golden: `st history "John 6:44"` and `st history "Rom 9"` on the fixture library, which needs a
  father, a Reformer and a 19th-century work that cite them (add to `tests/fixtures/make.py`).
- Unit: era bucketing at the boundaries, and the focus calculation.

## What's New

"In the Bible reader, the new Through the centuries tab shows how the fathers, the Reformers, the
Puritans and later writers read the passage you're on: their commentaries, sermons, and the places
their theology uses it. 'How has this been read over time?' adds a short note drawn from them."

## Open questions

- Several Augustine volumes are collections; is their `year` the translation's date (NPNF, 1887)?
  If so, `era` must be set for every fathers work. Check `works.year` for all 160 works before
  building.
- Should *Through the centuries* replace the flat list rather than sit beside it? Start beside;
  see which tab readers leave open (the side panel remembers it).

  Answer: Yes. Start as beside it. 
