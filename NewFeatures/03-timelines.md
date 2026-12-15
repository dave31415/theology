# 03 · Timelines

Timelines in answers and in the side panel, following the pattern of maps and family trees: the
agent writes a ```` ```timeline ```` block, Theo draws it small in the answer and full in the
side panel, and each event links to its verses, people and places.

This covers ideas #1 (timelines), #9 (event explorer) and #29 (church history timeline). It needs
no model calls. It links to spec 04's person and place pages once those exist.

## What the reader sees

**In an answer**: a horizontal timeline, about 200 px tall, in the answer's width, showing the
events the block names, with periods (the judges, the divided kingdom, the exile) as shaded bands
behind them. "Larger timeline and details" opens it in the side panel.

**In the side panel** (`timeline:<block>`):

- **Zoom and pan** with drag, the wheel, pinch, and + / − buttons. Labels thin out at wide zoom
  (show the higher-ranked events first; see `weight` below).
- **Choosing an event** opens its details below the timeline: its date and how certain it is, a
  one-line description, its verses (as `read:` links), its people (as `person:` links, from spec
  04), its places (with a small map, reusing `MapView`), and for church history, its sources in
  the library (`node:` links).
- **Disputed dates** are drawn as a band from the earliest to the latest proposal, not a point,
  and the details list each proposal with who holds it: "Exodus: c. 1446 BC (early date, from
  1 Kings 6:1) or c. 1260 BC (late date)".
- **Search**: a box that finds any event and recentres the timeline on it.
- **Credit** on every timeline: "Events from Theographic" (and "Church history: Theo" where the
  hand-written events appear).

## Data

### Biblical events: Theographic

Theographic Bible Metadata, which we already pin for people, also publishes events (with a title,
start date, duration, the event before it in sequence, verses, participants as person IDs, and
locations as place IDs) and periods. **Check the exact files and fields** at the pinned commit
(`json/events.json`, `json/periods.json`?) before building, and **find out which chronology its
dates follow**. That chronology must be stated in the panel's ⓘ, as one chronology among several.

Add them to `catalog.yaml` as `support_files` beside `Theographic_People.json` (with checksums),
under `texts/people/` or a new `texts/events/`.

### Corrections, disputes and church history: `data/timeline.yaml`

This works like `data/genealogy.yaml`: everything we add to or change in the data, written by hand:

```yaml
# Corrections to Theographic's events, disputed dates, and the church-history events.
# Dates: integer years, negative for BC (no year 0: -1 is 1 BC). 'about: true' prints "c.".
disputed:
  exodus:                       # Theographic's event ID
    proposals:
    - {year: -1446, label: early date, basis: "1 Kings 6:1 (480 years before Solomon's 4th year)"}
    - {year: -1260, label: late date, basis: "Exodus 1:11 (Rameses) and archaeology"}
church:
- id: council-nicaea
  title: Council of Nicaea
  year: 325
  weight: 3                     # 1 minor … 3 major: which labels survive zooming out
  sources: [councils.nicaea, eusebius_life.b3.ch6]   # node IDs; checked by st index
  places: []                    # outside the Bible lands: no map
- id: westminster-assembly
  title: Westminster Assembly
  year: 1643
  end: 1653
  sources: [...]
- id: pca-founded
  title: Presbyterian Church in America founded
  year: 1973
  sources: []                   # nothing in the library; label it "not in the library"
```

The church history list is short and deliberate: about 60–80 events (the councils; the
schisms; the Reformation's key dates; the Westminster Assembly; the American Presbyterian
divisions and reunions up to the PCA in 1973). Every event cites a source in the library where
there is one. Where there isn't, it says so, as answers do with "Beyond your library".

### Index

`src/st/index/sql/events.sql`, filled by `src/st/index/events.py` during `st index`:

```sql
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, title TEXT, kind TEXT,     -- kind: bible | church | period
  year INT, end_year INT, about INT,              -- end_year NULL for a point
  lo INT, hi INT,                                 -- the range of disputed proposals (= year when none)
  proposals TEXT,                                 -- JSON [{year, label, basis}]
  weight INT, seq INT,                            -- seq: Theographic's order, for undated events
  sources TEXT                                    -- JSON node IDs (church history)
);
CREATE TABLE IF NOT EXISTS event_verses (event_id TEXT, book_ord INT, chapter INT, verse INT);
CREATE TABLE IF NOT EXISTS event_people (event_id TEXT, person_id TEXT);
CREATE TABLE IF NOT EXISTS event_places (event_id TEXT, place_id TEXT);
```

(Indexes on the verse reference, the person and the place, as for `people` and `places`.)

## Tools

- `st events REF|NAME|YEAR..YEAR [--kind bible|church]`: the events a passage, person or range
  covers, with their IDs, for the agent to put in a block.
- `st event ID`: one event in full.
- `GET /api/events?ids=…|ref=…|from=…&to=…` and `GET /api/event/{id}`.

## The block

````
```timeline
title: The kings of Judah and Israel
events: david-anointed, solomon-temple, kingdom-divided, fall-of-samaria, fall-of-jerusalem
periods: united-monarchy, divided-kingdom
range: -1050..-580
```
````

- `events:` IDs from `st events`, never guessed (like place and person IDs).
- `periods:` shaded bands.
- `range:` optional. Without it the timeline fits the events.
- `passage: 1 Kings 12` alone (the bare form, like `map:Acts 16`) draws that passage's events.
- `title:` required.

Parsed by `web/src/timelineSpec.ts`, which has unit tests like `mapSpec.ts`.

## Agent: `study/CLAUDE.md`, a new "Timelines" section

- **When the reader asks** for a timeline or chronology, draw one.
- **Draw one unasked when sequence is the point**: the kings, the exile and return, the life of
  Paul, the councils, the Reformation.
- **Offer one** when dates matter to the answer but aren't its point.
- **Never** for doctrinal questions.
- In the text, say what the timeline can't show: "these dates follow one chronology; the early and
  late dates for the Exodus differ by nearly two centuries".
- Never draw a timeline in a table, a list or ASCII art: the block is the only way.

## Front end

- `web/src/components/TimelineView.tsx`: SVG, with `compact` and full modes like `MapView` and
  `FamilyView`. Rendering:
  - a linear year axis with eras labelled (BC/AD);
  - events in lanes so that labels don't collide (greedy lane packing);
  - `weight` decides which labels show at a given zoom;
  - a disputed event is a semi-transparent band with a marker for each proposal.
- Undated events (Theographic has some, ordered only by `seq`): leave them off the axis and list
  them under it as "Undated: …". Don't place them by guesswork.
- Keyboard: the arrow keys move between events, and Enter opens one.
- Both themes; no information carried by colour alone.

## Tests

- Golden: `st events "1 Kings 12"`, `st events 1500..1650 --kind church`, `st event exodus`.
- `data/timeline.yaml` validation: the IDs exist, the source nodes exist, there is no year 0, and
  `end` comes after `year`.
- Fixture: a handful of events in `tests/fixtures/`.
- Web: `timelineSpec` parsing, and lane packing.

## What's New

"Timelines in answers: ask Theo for a timeline (\"Show the kings of Judah on a timeline\") and the
answer includes one you can zoom and explore. Choose an event to see its verses, the people and
the places. Where scholars date an event differently, such as the Exodus, the timeline shows the
range and says who holds which date. Church history is there too, from the councils to the
Reformation and the Westminster Assembly."

## Open questions

- Is Theographic's events data good enough? Inspect a sample of 50 events for date errors, and
  for verses or participants missing, before committing to it. If it is too thin, the fallback is
  a hand-written biblical list like the church one: more work, but fully controlled.
- Should the church history events draw on Eusebius and Hodge for one-line descriptions? Short
  descriptions written by hand are safer. A source link does the citing.

Answer: Not sure. See how it looks. 
