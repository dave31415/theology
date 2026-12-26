# Ideas for the front end 

## What we want:

We want a web front end to be used by desktop/laptop users. In the future, perhaps a mobile app so keep
the design characteristics in mind.

Keep the command line version loosely coupled from the UI so the UI plays the simpler job 
of nicer visual presentation and mapping GUI events to back-end commands. It will also plays 
the role of being the medium for web deployment when we get there.

This app will first be used locally in localhost. The next step would be putting it on the web but only 
for acquaintances (e.g. members of my church) . The longer term use (if there is good reason) would 
be general use on the internet with scalability added.

## Features

### Users

User login so we can hold some personal configuration options. This requires some matching back end work.
There should be regular users, dev users and an admin account. Dev users (at least in dev mode) can discuss
technical details and have the agent do more and give more information. Regular users should not be 
exposed to technical including Claude's logging info (e.g. running tools etc).

### Personalization. 

We want to be able to personalize. For example, ability to influence the prompts concerning what is done, 
what texts should receive more focus and summary level (e.g. terce, regular, extended), whether to print 
the sources, visual characteristics like font size, color scheme etc.

### Storage of conversation for users seen only by that ussr. Privacy options.
This should include a "Personal Mode" where the conversation is not persisted beyond a session.
We also add an option to encrypt in personal model so that the conversation is stored encrypted and 
only readable by the user when encryption key is given (does their password work for this or does it 
need to be separate?) This needs to spelled out clearly with clear input on what we are promising 
and what we can't promise, such as how frontier models will react to certain information (e.g. admitting
to a crime etc., discussion on self-harm etc.), legal subpoena etc.

### Ability to add or suggest new sources
If the user suggests new texts we could add them with some restrictions. Licensing should be evaluated.
It might be the case that the user could add copyrighted material if they have permission for personal use.
This text would not be available to others. They could also choose to keep it personal to them even if 
license can support general use. Might start this off so that the admin must approved the source for general
use and the agent will automatically reject certain sources based on rules such as things having 
nothing to do with theology or license etc. So ingestion must be well defined pipeline that can be launched
dynamically.

### Feedback collection
We can start with the basic feedback box for making suggestions that the developers and AI dev agent can see.

## Longer term goals

### CI/CD: 
Not needed immediately but eventually

### Deployment strategy
Also not needed immediately but eventually. What the simplest place to start to handle a max of 10 or 12 
concurrent users? What's a better scaling strategy? Buy a domain eventually, host on the church website etc?

### Real native mobile app
In the mean time just give it a mobile browser layout when mobile is detected or asked for.

### experiment with the concept of dynamic, user driven custom feature development
This is where the user can ask for a personalized feature that is generated and made available in real time.
Obviously this needs a lot of thought to be safe and effective but keep it in mind. 

### A business strategy. Do we even want to do that?

## Visual characteristics

Main feature is just the chat box. Format the output nicely. This will be configurable as noted above.

Start simple. A light and dark theme. Should be flexible and configurable.

Will add more detailed looks later. 
Call the app Theo for now. 

Should have a format for mobile browsers. 

Widgets to support above features as needed. We can discuss or experiment with a few ideas.

### Technology

Start with SQLIte which we have now. Vector search already exists: `bge-small` embeddings via
fastembed, built by `st index` (`src/st/index/vectors.py`). sqlite-vec remains an option if it
outgrows that. Possibly move to Postgres (or other) in the future if that
makes sense. Try to keep fairly agnostic/flexible to relational DB when it is easy to do. 

Frontend tech. Don't really care. React or VUE is fine but open to suggestions.

CI/CD: TBD

Vector search / RAG tech: TBD

Deployment and sclaing: Future, TBD

Backend logic: Python preferred to best mesh with current backend. 

Other?:


---

## Decisions and plan (2026-11-29)

### Architecture
- **Backend:** `src/theo/`, a FastAPI service in Python.
  - Each chat is a Claude Agent SDK session started in `study/`, so the study instructions,
    skills, permissions and `st` stay the single implementation.
  - The UI only renders and maps clicks to API calls (`src/theo/api.py` lists them). The CLI
    (`st`, and `claude` in `study/`) keeps working independently.
- **Front end:** `web/`, React + Vite + TypeScript, laid out responsively so it works in a phone
  browser before any native app.
- **App data:** users, conversations, preferences and feedback (from Phase B on) go in their own
  database (`data/app.db`, accessed through SQLAlchemy so Postgres stays an option). They never
  go in `theology.db`, which `st index` rebuilds.

### Phases
- **A. Localhost, single user (done):**
  - `uv run theo serve`;
  - streaming chat with a plain-language status line, a Stop button and a details view;
  - Sources and Passages read open the passage in a side panel (a bottom sheet on phones);
  - read-only history of saved conversations;
  - light/dark/system theme and text size.
- **API response cache (done):**
  - Each chat's Claude Code process sends its API calls to Theo (`/llm/<chat>`), which forwards them to
    Anthropic. A response to an identical request is replayed from `data/llm_cache.db`.
  - Any change to what the model is sent (the study prompt, skills, a passage, the model) means a
    fresh call. The key leaves out only `metadata` and the date line, and git status is switched off
    in study sessions.
  - The local `st` tools still run on a replay. Follow-up questions are cached too, because each
    request carries the conversation so far.
  - The UI tags an answer **Cached** (or **Partly cached**). **Refresh** starts a new chat, replays
    the earlier questions from the cache, and asks that one fresh; the new responses replace the
    cached ones.
  - Command line only: `theo serve --no-cache` (or `THEO_CACHE=0`), `theo cache info`,
    `theo cache clear`.
  - Phase C: the key must also include which works the user may see, so a shared cache never serves
    owner-only text to others.
- **Settings (done; display settings per browser, answer settings with the account since
  2026-12-02, `/api/prefs`, `withAccount` in `settings.ts`):** one dialog
  (`web/src/components/SettingsDialog.tsx`), sections down the side; on a phone, a list of sections
  that each open with a Back button. Changes apply as they're made.
  - **About you** (`settings/AboutYou.tsx`): which describes you best, and church background.
  - **Answers** (`settings/Answers.tsx`):
    - **Answers centre on** (Reformed, my own tradition, balanced Christianity).
    - **Bible preference** (KJV, the default, or BSB): the version answers quote when they bring in a verse
      (fixed wording in `study/reader.yaml` `bibles`; authors' and confessions' quotations stay in
      their own Bible) and the one the Bible reader opens in (`BibleContext`; the reader has its
      own KJV/BSB switch). Verses the BSB leaves out (Acts 8:37…) are shown from the KJV with a
      note (`st.index.scripture.omitted`, also in `st verse`).
  - **Settings used:** each answer lists the settings it was asked with, closed by default; saved
    conversations keep them per question (`conversations/.settings.json`, written by the Stop hook
    from THEO_SETTINGS).
  - **The reader section:** audience, church background and lens are sent when a chat starts and
    pick fixed wording from `study/reader.yaml`, put together by `src/theo/reader/profile.py` and added after
    the study prompt. The defaults add nothing. They are leanings and tone shifts, not different
    answers: study/CLAUDE.md (Perspective) says how the agent uses them, and keeps Reformed as the
    default lens. The audience also gives the Terse summarizer a line (a child's summary stays
    simple).
    - **Favoured shelves** go to the agent: `src/theo/reader/prefs.py` appends them to the study prompt
      when a chat starts. They add to the study rules and never relax them.
  - **No free text in Settings:** every setting is a fixed choice, so each piece of prompt wording
    is known and can be reviewed and tested. Readers ask for anything else in their question. (The
    "Other instructions" box was removed for this; "Other" in About you adds nothing.)
    - Which answer length shows first.
  - **Display** (`settings/Display.tsx`): theme, text size, the Sources list (collapsed, expanded or
    hidden), underlining glossary terms and, for the owner, technical details. None of it reaches the agent.
- **Answer lengths (done):** the research is what costs, so the agent always writes the regular
  answer.
  - **Terse** is a one-paragraph summary of it by a small model (`src/theo/chat/summarize.py`, Haiku):
    about 7 seconds, and every citation is checked against the original.
  - **Go deeper** asks for a thorough answer as a follow-up in the same chat. Measured: 155
    seconds and $0.81, for 2,751 words, against about $0.39 for the regular answer.
  - Each answer has Terse / Regular / Go deeper tabs, and every version is kept. The preference
    only picks which one is shown first.
- **Context-usage log (collecting data):**
  - Every answer logs the commands it ran and the chunks the `st` tools delivered to
    `data/usage.db`, with behavioural signals of use: cited, quoted word for word, and (for
    listings) opened. `uv run theo usage` reports waste by kind, search-hit open rates by rank
    and shelf, and faults (repeat commands and reads).
  - This follows `docs/Adaptive_Context_Management_Proposal_v2.pdf`: behaviour over
    self-report, and full history plus prompt caching as the baseline to beat.
  - **The agent's self-report** (a hidden `<theo-usage>` block) is an optional experiment, off
    by default (`usage.REPORT = True` turns it on).
    - Comparison on 2 questions × 2 runs each way, 2026-11-29: no clear effect on length, cost
      or sources cited; differences were within run-to-run noise.
    - The Sabbath runs with the report cited fewer sources (4–5 against 7–8). Watch this if it
      is turned on.
  - First data: about half of the search-listing text goes unused, while read passages are
    almost all used.
- **Also done (2026-11-29/30):**
  - **Continue saved conversations;** after a server restart, the chat is picked up again with
    its context.
  - **Bible:**
    - Scripture references are links everywhere;
    - a KJV reader pages by chapter across books;
    - **Read the Bible** (`BibleReader.tsx`, sidebar): a full page that scrolls freely across
      chapters and books (chapters load near either end, at most 12 kept), with a book › chapter picker
      (and verse, with "Choose a verse too") and a reference box (`/api/bible/outline`), commentary and sermons per chapter,
      and selected verses asked about in the chat the reader was opened from. The reference
      box goes through `/api/bible/find`: a reference read forgivingly (`st.bible.resolve`:
      "john 3 16", misspelt books by edit distance), else a description ("the prodigal son")
      asked of a small model (`theo/scripture/lookup.py`, `config.LOOKUP_MODEL`, at most
      the admin page's lookups a day per reader, cost logged as `lookup`), whose reference is checked
      before the reader goes there. It stays mounted
      once opened and remembers its place per browser and account (`reading.ts`); "Open in the reader" in the
      side panel opens it at a passage (`read:<ref>` links);
    - "On this passage" lists the commentaries and sermons on the verses.
    - **Person and place pages (2026-12-10):** `person:<id>` and `place:<id>` in the side panel
      (`PersonView.tsx`, `PlaceView.tsx`, shared parts in `NamePage.tsx`), from
      `/api/person/{id}/page` and `/api/place/{id}/page` (`st.index.people.page`,
      `st.index.places.page`; `st person|place ID --page` prints the same). No model calls: the
      dictionaries' entries (Hitchcock's meaning of the name apart, labelled 1869), a small
      `FamilyView` and `MapView`, the places or people named in the same verses (labelled as such,
      not a claim they were there), the verses by book with runs joined (the first 30 quoted in the
      reader's Bible; God, Jesus and the Holy Spirit only counted), and "Ask Theo about…". They open
      from `#person:`/`#place:` links in answers (study/CLAUDE.md), the family tree's "Open page",
      a map's place details ("Open the place page"), the reader's per-chapter "People and places"
      (`/api/chapter-names`) and the pages' own search for people and places together (`/api/names`).
    - **Timelines (2026-12-10):** a ```` ```timeline ```` block in an answer (`timelineSpec.ts`:
      `events:`, `periods:`, `range:`, `passage:`, `title:`) is drawn small in the answer and full
      in the side panel (`timeline:<block>`) by `TimelineView.tsx`, an SVG: a year scale with BC and
      AD and no year 0, periods as labelled bands, events in lanes packed so labels don't collide
      (`packLanes`; the higher `weight` keep their labels as it zooms out), a span as a bar, a
      disputed date as a hatched band with a tick per proposal, biblical events as circles and
      church history as diamonds. In the panel: drag, wheel, pinch, + and −, arrow keys and Enter,
      a search for any event, and the chosen event's details (`/api/event/{id}`: date and
      proposals, verses as `read:` links, people, places with a small `MapView`, and for church
      history its sources in the library, or "Not in the library"). Data: `/api/events`
      (`st.index.events`: Theographic's events and data/timeline.yaml). Person and place pages list
      their events, with "Show on a timeline". No model calls.
    - **Cross-references (2026-12-15):** for verses (not a whole chapter), "On this passage" ends
      with their cross-references (`CrossRefs.tsx`, `crossrefs.ts`, `/api/crossrefs`, which
      quotes each in the reader's Bible in the same request): the first up to ten links with at
      least 5 votes (never fewer than three), Show more for the rest, each with ▸ to open it
      (`bible:<ref>`), its words cut to about 140 characters (tap or hover for the whole), and
      "also proof texts together in WCF 8.2" where a Westminster footnote gives both. Several
      verses are merged on the server (votes added up, links within them left out). In Read the
      Bible, Cross-references beside the chosen verses opens them in the Commentary section
      (`xrefs:<ref>`). Credit: "Cross-references from OpenBible.info".
    - **AI summary of the commentaries (2026-12-02):** a link under the commentary list. Nothing
      is written until it's clicked; then `theo/scripture/summaries.py` gathers the chapter's commentary
      sections (`query.passage_listing`; each commentator a share of 45,000 words), and one call to
      `config.NOTES_MODEL` (Sonnet), no tools, writes study-Bible-style notes from them only,
      naming whose point each note is. It streams into the side panel's Commentary section
      (`summary:<chapter>`, `SummaryView.tsx`) and is kept in `app.db` (`summaries`) for
      everyone. Writing runs as its own job: leaving doesn't lose it, and two readers share one.
      About 11–12 cents a chapter (cost kind `notes`), one call: Claude Code's session title and
      prompt caching are turned off for it (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`,
      `DISABLE_PROMPT_CACHING`), as for lookups and conversation titles. The admin page's
      Settings limit new ones per reader a day. A bad one is hidden or forgotten from the
      command line (`summaries.set_hidden`, `summaries.forget`), as a bug fix.
    - **Book introductions (2026-12-10):** a card at the start of each book in the reader
      (`BookIntro.tsx`), open on the first visit to the book and closed after that unless reopened
      (`reading.ts`, per browser and account): author and date, first readers and setting, an
      outline whose ranges are `read:` links, themes, key passages, "Christ in the book", and
      where the sources differ on authorship or date. The book picker's "or the introduction" and
      `intro:<book>` links open it in the side panel's Commentary section (`IntroView`). Written
      ahead of time by the owner, never on a reader's click: `theo intros write BOOK…|--all
      [--again]` (`theo/scripture/intros.py`) sends the library's introductions to the book
      (`st intros`: what comes before each commentary's chapter 1, plus `data/book_intros.yaml`;
      Smith's and Easton's entries; 25,000 words at most; no work whose licence keeps it from the
      model or that isn't shown to everyone) to `config.NOTES_MODEL` in one call, with JFB's
      sections of the book for the Structure, so the 66 are divided alike. Every range in
      Structure and Key passages is checked against the book; a failure is written again once,
      then kept flagged. Kept in `app.db` (`book_intros`, under `intros.VERSION`); about 6 cents
      a book (cost kind `intro`). `GET /api/intro?book=`; `theo intros list` shows them with any
      flagged problems, and a bad one is written again with `theo intros write BOOK --again`.
    - **Ask Theo on chosen verses (2026-12-02)** gives a quick explanation in the side panel's
      Commentary section (`explain:{ref,question,n}`, `ExplainView` in `SummaryView.tsx`), not a
      full answer: `theo/scripture/explain.py` sends the verses and the commentary on exactly them
      (`summaries.gather_refs`, 12,000 words at most) to `config.NOTES_MODEL` in one call, with
      the reader's settings (`reader.section`), through the same job runner
      (`summaries.run`). About 3–5 seconds and 4 cents; about 150 words (`explain.VERSION` in the kept key, raised when the wording changes). "What does it mean?" (no question) is kept
      in `app.db` (`explanations`, per reference and settings) and shared; a typed question is
      answered fresh. New ones count against the admin page's "Quick explanations a day"
      (`explain_uses`), not the questions a day; cost kind `explain`. **Ask Theo in depth**
      under it sends the same question to the chat as a full answer.
  - **Public links (2026-12-02):** "Create public link" under an answer (`PublicLink.tsx`)
    publishes a snapshot at `/pub/<key>` (`theo/public.py`, `routes/public.py`, table
    `public_pages`), readable without signing in: the conversation up to and including that
    answer, or that answer alone (a choice in the confirmation, which lists the questions to check
    for anything personal). The server reads the turns from the chat's Claude Code transcript
    (`st.conversation.parse`, as the saved conversations are), never text from the browser, so any
    answer can be published, even from before a restart; Go deeper's turn is folded into the
    question it went deeper on (its version is published when it's the one shown). Only the
    chat's own reader may publish from it. Each answer looks up the link made under it
    (`/api/public/mine?conversation=`, one request per conversation, `existingPublicLink`), so it
    shows whenever the answer does: after the reader, a reload, a restart, and under each answer of
    a conversation reopened from Past conversations. Settings › Public links lists a reader's own,
    to copy or unpublish. The admin page's Public links section gives the count, how often they were
    opened and the newest three; See all public links opens the full list (`PublicLinksView`,
    view `links`), with a filter, each page's first and last question, and Unpublish. Keys: 8 random letters and digits. The page is rendered on the server
    (markdown-it, the model's HTML shown as text; links into the side panel become plain text),
    with no name, link-preview tags, and `noindex` (DESIGN.md backlog). Its maker or the owner can
    unpublish it; the admin page lists them with how often each was opened.
  - **Export (2026-12-10):** "Export" beside "Create public link" under each answer
    (`ExportMenu.tsx`, also in reopened conversations) offers the answer or the whole
    conversation as Markdown (a download: `GET /api/export/<session>?question=&extended=&whole=`,
    `routes/export.py`) or as a PDF. Like public links it is built on the server from the
    transcript (`theo/chat/export.py`, sharing `public.thread`, `find`, `version` and the picture
    lines), for the chat's own reader only, with the version shown (Go deeper's for Extended; the
    Regular answer for Terse). The document: the question (or the conversation's title), a line
    with the date and the fixed answer settings (what answers centre on, the Bible; nothing
    personal), the answer with links into the app made plain (a passage keeps its short citation),
    its Sources and the other passages read (numbered once at the end for a whole conversation),
    and a footer with the Bible and the map and family-tree credits. In Markdown a map or family
    tree is a line of text. The PDF is the print page `/export/<session>?…`, a page of the web app
    (`PrintView.tsx`, chosen in `main.tsx`) so the maps and family trees are drawn by `MapView` and
    `FamilyView`: it fetches the document with its blocks kept (`format=print`), shows it in the
    light theme without the app around it, waits for the pictures to load, then opens the
    browser's print dialog ("Save as PDF"); page numbers through CSS `@page`. No PDF library.
  - **Saved conversations look like live ones (2026-12-08):** opening one from Past
    conversations shows each question as the chat did (`theo/chat/saved.py`, `web/src/saved.ts`, the
    same `TurnView`): the answer with its Sources linked, the Terse / Regular / Extended tabs (Go
    deeper's turn folded in as Extended), Passages read, lookups, Settings used, and the time and
    cost. They come from where each is already kept: the transcript (`st.conversation.parse`), the
    answer log (`costs.answers_of`, by the answer's session: answers since 2026-12-08), and
    `.settings.json`. A Terse version is kept once made (`summarize.keep`, table `terse_answers`;
    deleted with the conversation). A conversation whose transcript is gone shows its Markdown.
    Passages read follow one rule, live and saved (`conversation.passages_read`): each `st read`,
    and the `st find` hits the answer cited.
  - **Search past conversations (2026-12-10):** a box at the top of Past conversations
    (`ConversationSearch`, `web/src/conversationSearch.ts`) searches, as the reader types, their own
    conversations' questions, answers (Regular, Extended and any Terse kept) and sources: one result
    per question, best first (BM25, the question weighted most), with the title, date and a snippet.
    Filters: Questions only, and a date range. A result opens the conversation at that question
    (`Chat`'s `focus`), its words highlighted for a moment. `GET /api/conversations/search`
    (`theo/chat/search.py`, tables `conversation_fts` and `conversation_indexed` in app.db): the
    index follows the conversations folder by each file's time, owner and Terse versions, brought up
    to date before a search at most every 30 s; deleting a conversation drops it. No model calls.
  - **Side panel:** Passage, Bible and Commentary sections, each shown only when it has content.
  - **Commentaries:**
    - Calvin's 45 volumes and Henry on the whole Bible, split by passage (`st commentary`, the
      `passages` table);
    - more batches are in DESIGN.md's backlog.
  - **Sources page:** "Sources in the library", at the bottom of the sidebar, lists every work by
    shelf with coverage. Opening one shows its outline.
  - **Library search (2026-12-10):** a box at the top of Sources (`LibrarySearch.tsx`,
    `librarySearch.ts`; `GET /api/search`, `src/theo/search.py`) searches the whole library with
    the agent's hybrid search (never Jev reranking; no model call, no question used), filtered by
    shelf, author, or the reader's Bible (the Bible shelf). "Quoted phrases" go to FTS alone; a
    Bible reference alone opens the reader. Hits are grouped by work (three, then "More from this
    work"), with an excerpt cut by `st.excerpt` and its matches marked by offsets; a hit opens in
    the Passage section at the match (`<node>?chunk=…&at=…`: `/api/node?chunk=` shows a long
    passage from there, and the panel marks and scrolls to the paragraph). A work's outline has
    "Search within this book" (`st find` for quoted words). Searches are counted per reader in
    `app.db` `searches` (no words; the admin page's Searches column) and limited to 60 a minute.
    Not on the signed-out front page.
  - **Pictures on public pages (2026-12-11):** a public page draws its maps, family trees and
    timelines, each in a frame (`/pub/<key>/picture/<n>`, `src/theo/routes/public.py`) running
    `web/src/pictures.tsx`, a second Vite entry (found through `dist/.vite/manifest.json`) that
    renders MapView, FamilyView or TimelineView in shared mode (`components/Shared.tsx`: no search
    boxes, and what would open in the side panel shown as text). The frame's requests go to
    `/api/public/<key>/…` (`scoped.ts`), which answer only what the page's pictures show
    (`src/theo/pictures.py`: the places a map names or its passage names, the family of the person
    a tree is about and of each relative, the events a timeline names or its passage covers, and
    their places); anything else is refused (403). The frame tells the page its height. Without a
    built client, or without JavaScript, each picture is its line of text.
  - **Glossary (2026-12-10):** the first use of each glossary term in an answer's own text is
    underlined (`web/src/glossary.ts` marks it in the Markdown after `scripture.ts`, as a
    `#term:<id>` link; not in code, links, headings or block quotations; `underline: false` terms,
    everyday words like *grace*, are never marked). Pointing at it, focusing it or tapping it shows
    a card with the short definition and its citation (`TermCard.tsx`); More opens the term in the
    side panel's Glossary section (`GlossaryView.tsx`: every definition with a link to read it in
    context, related terms, Ask Theo about this). The Glossary page, under Sources in the sidebar,
    lists every term A–Z by group with a filter. The agent may link a term itself with
    `#term:<id>` (`st term`). Public pages show none of it: they render `#term:` links as text.
  - **Dialogs:** Settings and **Feedback**. Feedback is saved
    to `improvements/feedback.md`, triaged in dev mode.
  - **Look:** logo and icons, a charcoal dark theme, and text size that scales all text.
- **B + C, for a friends trial (done 2026-11-30):**
  - **Accounts** (`src/theo/accounts/`, `data/app.db`): the owner invites friends with one-time
    links (14 days); friends choose a username and password (Argon2). Logins last 30 days and
    renew with use. Roles: owner and friend. Chats, saved conversations and feedback belong to
    their user; conversations from before accounts belong to the owner.
  - **Quotas:** the admin page's Questions a day (default 10) answers, Go deepers and refreshes a day for
    approved friends, or a limit set per person on the admin page; none for the owner.
  - **Sign-up (2026-12-02):** anyone who answers the sign-up question (the street the church is
    on; checked in any case, with or without "Street"/"St.") creates an account with their email
    address as its username. It starts on the trial (the admin page's Free questions, default 10, counted
    over all time), then waits for the owner's approval; invited people are approved from the
    start. Sign-up is closed until the answer is set, on the admin page or with `theo signup`; the
    answer lives in `data/app.db` (`settings`), never in the repository.
  - **Limits on signing in and up (2026-12-13):** ten failed passwords, sign-up answers or invitation
    codes from one address in 15 minutes, counted before each is checked (`theo.routes.auth`); new
    accounts a day from one address and in all (Admin › Settings); no easily guessed password for a new
    account or a changed one (`theo.accounts.passwords`).
  - **Settings without environment variables (2026-12-02):** anything that is state lives in
    `app.db` and is set on the admin page (Settings: the limits in `accounts.LIMITS`, the site's
    address for `theo invite`; the sign-up question). Fixed choices (models, the idle timeout) are
    constants in `src/theo/config.py`. The environment holds only secrets (API keys), `ST_DATA`,
    what `theo serve` passes to its own reloading process (`THEO_PORT`, `THEO_AUTH`,
    `THEO_CACHE`), what each chat's Claude Code process is given (`ST_HIDE`, `THEO_SETTINGS`,
    `ANTHROPIC_BASE_URL`), and two developer switches (`THEO_UPSTREAM`, `THEO_LLM_LOG`). Since
    2026-12-10 they are read in one place each (`st.settings`, `theo.settings`) and passed in.
  - **Admin page** (`web/src/components/admin/`, `src/theo/routes/admin.py`, the owner's only;
    in tabs since 2026-12-11). **Needs attention** sits at the top of every tab
    (`src/theo/attention.py`, `GET /api/admin/attention`): people waiting for approval, feedback
    not marked handled, and answers that went wrong, sign-in problems and sign-ups since the owner
    last looked (the last week at most; opening the tab that shows them marks them seen,
    `POST /api/admin/seen`, and they stay marked New for that visit). Each links to its section.
    The tabs (the last one open is remembered in the browser):
    - **People:** those waiting (with their latest conversation titles); every account with its
      questions, cost, searches and last visit, approve, disable, a daily limit per person, a new
      password (shown once); Invite someone; the sign-up question (its answer hidden until Show);
      sign-ups and sign-in problems (refused sign-ups with the reason and a wrong answer as typed,
      failed sign-ins, refused invitation codes, blocked addresses; `auth_events`, kept 90 days,
      never a password).
    - **Activity:** readers' feedback (messages and notes on answers, each marked handled or not:
      `feedback.done`), answers that went wrong, public links, and Usage and costs (`UsageReport`,
      also the sidebar's Usage dialog).
    - **Settings:** the limits for each reader, then Theo as a whole (answers at once, the site's
      address).
    `/api/me` carries the same counts for the owner (`attention`): the sidebar's Admin button shows
    their total, and away from the admin page a reminder (`admin/Reminder.tsx`) says what is
    waiting, with Open Admin and Later (Later keeps it away until something changes, in that
    browser tab). Theo asks again every 5 minutes and when the tab comes back into view.
  - **About page** (`AboutView.tsx`, wording in `web/src/text/about.md`): what Theo is and isn't,
    what it costs, and what it keeps; from the sidebar and the sign-in page.
  - **Licence filtering:** `serve_to_others: false` keeps a work to the owner, and a public-domain
    text of the same document can stand in for it (`alternative_to`). No work needs it now: everyone
    reads the American Westminster text, and the 1647 one is left out of lists and searches but opens
    from links in earlier answers and in the comparison (`unopenable_for`). `st` hides works wherever it
    opens the index (`ST_HIDE`, `IndexDb.connect`), so the agent and the library pages follow the same rule.
  - **Every chat, the owner's too:** plain-language answers with no internals (everything comes
    through `st`), and no technical-details view.
  - **Hardening:** the agent's API pass-through answers only secret per-chat keys; study mode
    can't run `st index`, `ingest` or `fetch`.
  - **Deployment:** Docker image plus Caddy on one 8 GB server; `deploy/README.md`.
  - Local use: `uv run theo serve --no-auth` skips sign-in on this machine.
  - **Cost tracking** (`src/theo/llm/costs.py`): the pass-through records every API call's tokens
    and cost against its user and purpose (answer, Go deeper, refresh, summary) in `data/app.db`.
    `theo costs` and the owner's **Usage** dialog report by person, purpose, model and day;
    checked against Claude Code's own figure for a real answer (identical). Prices live in
    `costs.PRICES` and must follow Anthropic's.
  - **Still to do from the original B and C:** a dev role, typed in-process tools instead of
    Bash, and a privacy page.
- **D. Later:**
  - Personal Mode (nothing stored);
  - encrypted history: each user gets a data key, wrapped by an Argon2 key derived from their
    password, plus a recovery code. A forgotten password without the code loses the history;
  - user-added sources through a dynamic ingest pipeline with admin approval.

### Privacy: what we can and can't promise
- Every conversation is sent to Anthropic's API and falls under its retention policy, even in
  Personal Mode.
- Encryption protects stored history. It does not protect a live session, where the server and
  the API provider see plaintext.
- We can't hand over what we can't decrypt, but that only covers stored, encrypted history.
- Sensitive topics (self-harm, confessions of crimes) follow the model's own safety behaviour.
  Theo should point people to their pastor or elders; it is a study tool, not pastoral counsel.

### Deployment (Phase C)
- For 10–12 users, one small VM (about 4 GB) is enough. Each SDK session is a subprocess.
- Docker, with Caddy for TLS, and SQLite backed up by Litestream.
- A subdomain pointed from the church website.
- Scaling further would mean Postgres and several app servers behind a load balancer.
