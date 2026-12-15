# 04 · Person and place pages

A page in the side panel for any person or place the Bible names, made from data already in the
index: who they are, their dictionary entries, their family, every verse that names them, the
places they appear in (or the people at a place), and their events once spec 03 is built.

No model calls. **Ask Theo about …** at the foot of the page turns it into a question.

## Why

The family tree and the map already gather most of this, but separately:

- the family tree's ⓘ shows a link's verses;
- the map's place details show alternatives, verses and dictionary entries (`/api/place/{id}`).

A reader who wonders "who was Barnabas?" has nowhere to look that doesn't cost a question. A
page that puts these together is free and immediate.

## What the reader sees

### A person: `person:<id>` in the side panel

> **Barnabas** · *also called Joseph* (Acts 4:36)
> *Named in 29 verses, Acts 4 – Colossians 4*
>
> **Dictionaries** · Easton ▸ · Smith ▸ · Hitchcock: "son of the prophet, or of consolation" ▸
>
> **Family**: a compact family tree (`FamilyView`), only if the person has family links
>
> **Where he appears**: a compact map of the places named in the same verses as him
>
> **Verses** (by book, each a `read:` link with the verse's text in the reader's Bible)
> - Acts 4:36–37 · 9:27 · 11:22–30 · 12:25 · 13–15 …
> - 1 Corinthians 9:6 · Galatians 2:1, 9, 13 · Colossians 4:10
>
> **Events** (once 03 exists): the timeline events he takes part in
>
> [Ask Theo about Barnabas]

- **Verses**:
  - Group them by book and join ranges ("13:1–15:39").
  - Show the first 30 verses in full text, and the rest as references with "Show all".
  - David (about 1,000 verses) and Jesus need this. For Jesus, God and the Holy Spirit (if
    Theographic has them) show only the counts and the dictionary entries, since a verse list
    would be most of the Bible.
- **Where he appears**:
  - These are places named *in the same verses* as the person, labelled "Places named alongside
    him". It is co-occurrence, not a claim that he was there. Show the label.
  - Use only places with a location, and at most 25 of them, the most often co-named first.
- **Several people with one name**: the search lists them by title ("Joseph, son of Jacob",
  "Joseph, husband of Mary") as `st person` does.

### A place: `place:<id>`

This is today's map place details, made into a page of its own:

- the name, kind, location and certainty, with the other proposed sites and a compact map;
- the dictionary entries;
- the verses;
- **People named here**: people named in the same verses, with the same label caveat as above;
- **Events here**, once 03 exists.

The map's own place details then become a short summary with "Open the place page".

### Getting there

- **Names in answers**: the agent can link `[Barnabas](#person:barnabas_517)` and
  `[Antioch](#place:antioch-1)`, using the IDs `st person` and `st place` print.
  `study/CLAUDE.md`: link a person or place the first time it is named, *only when the reader
  would plausibly want to know more*, and look the ID up rather than guessing it.
- **Elsewhere**: names in the family tree and places on maps get an "Open page" action.
- **In the Bible reader**: a **People and places** item in the chapter's side panel lists everyone
  and everywhere the chapter names (from `person_verses` and `place_verses`), each opening its
  page.
- **Search**: the side panel's search finds people and places together. The family tree's search
  box already finds people; extend it with a kind marker.

## Back end

- `st.index.people.page(db, person_id) -> dict` and `st.index.places.page(db, place_id) -> dict`,
  each in the module that owns its tables. They put together what `st person` and `st place`
  already return, plus:
  - the verse list, grouped and range-joined;
  - the co-named places or people, by joining `person_verses` and `place_verses` on the verse,
    counted and ranked;
  - the dictionary entries, as `places.py` does now, by matching the node title to the name.
    Person names are often ambiguous ("Joseph"). Show every entry the dictionaries have under
    the name, with a note that it may be about another person of that name. Don't guess which.
- `GET /api/person/{id}/page` and `GET /api/place/{id}/page` (`routes/library.py`), plus `GET
  /api/chapter-names?ref=…` for the reader's People and places.
- The verse texts come from `query.verses`, in the requested version.
- `st person ID --page` and `st place ID --page` print the same, golden-tested.

## Front end

- `web/src/components/PersonView.tsx` and `PlaceView.tsx` in the side panel, with link kinds
  `person:` and `place:` added to the side panel's sections (`SidePanel.tsx`) and to
  `Markdown.tsx`'s link handling.
- Reuse `FamilyView` (compact) and `MapView` (compact) rather than new drawings.
- The credits shown are those of the data on screen: Theographic for people and family, and
  OpenBible.info for places.

## Tests

- Golden: `st person barnabas --page`, `st place philippi --page` on the fixture library (extend
  the people and places fixture if needed).
- Unit: the verse grouping and range joining (`Acts 13:1, 13:2, 13:3, 14:1` → `13:1–3; 14:1`).
- Web: the link kinds open the right view.

## What's New

"Anyone or anywhere in the Bible has a page: choose a name in an answer, a family tree, a map or
the reader's new People and places list to see who they were, their entries in the Bible
dictionaries, their family, where they appear, and every verse that names them. 'Ask Theo about…'
at the foot asks a full question."

## Open questions

- Do Theographic's records include God, Jesus and the Holy Spirit as people, and how many verses
  do they carry? This decides the special case above.

  Answer: Yes. I think that would be useful. Maybe use Yahweh for God?

- Should person pages show Hitchcock's name meanings? They are 19th-century and often fanciful.
  Show them labelled "Hitchcock's meaning of the name (1869)", or leave them out. Suggestion:
  show them, labelled.

  Answer: Try it out.
