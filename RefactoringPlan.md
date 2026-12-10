# Refactoring plan

A plan for refactoring the Python code (`src/st`, `src/theo`) to follow
`RefactoringPreferences.md`. Work happens on the `refactor` branch. Status: **phases 0
to 6 done (2026-12-10); the merge into `main` is what remains.** See "Progress" at the
end.

## Scope and agreed decisions

- Python only. `web/` is left for later.
- FastAPI route decorators and Typer command decorators stay as they are for now.
- No change to what users or the study agent see:
  - the output of every `st` command;
  - the HTTP API that `web/` calls;
  - node IDs, the layout of `data/books/` and the database schemas;
  - the command-line flags of `st` and `theo`.
- No new runtime dependencies. Two dev tools are proposed in phase 0.
- No line in `web/src/whatsNew.ts`: none of this is visible to readers.
- Nothing is deployed as part of this work.

## Where the code stands (measured 2026-12-10)

- 76 Python files, 12,753 lines. 201 tests pass in about 10 seconds.
- `theo` imports `st`; `st` never imports `theo`. That direction is right.
- One import cycle: `st.bible` ↔ `st.index.query` ↔ `st.index.passages`. A second,
  `st.cli` ↔ `st.server`, is hidden by imports inside functions.
- 30 imports inside functions, in 12 files.
- 32 reads of 18 environment variables, in 15 files.
- Modules that read files or the environment when imported:
  - `st.paths` (the data and text folders, from `ST_DATA` and `ST_TEXTS`);
  - `st.cite`, `st.index.query`, `st.bible`, `theo.prefs` (they load the catalog);
  - `theo.llmproxy` (the upstream address);
  - `theo.api` (sets up logging, builds the app, mounts the web build).
- Mutable module-level state: `llmproxy._client`, `rerank._cache` and `LAST_ERRORS`,
  `lookup._used`, `routes.auth._failures`, `routes.chat.sessions`, `llmcache.stats`.
- 4 files over 400 lines: `st/cli.py` (639), `theo/accounts.py` (579), `theo/agent.py`
  (531), `st/ingest/thml.py` (437).
- 19 functions with cyclomatic complexity over 10. The worst: `theo.agent._ask` (32),
  `st.index.people.build` (23), `theo.links.activity` (22).
- `src/theo/` holds 23 modules in one folder and `src/st/` 20.
- No type checker. Ruff checks real errors only.
- Tests reach the code mostly through the HTTP API and the index. The ingest importers
  (except `web_essay`) and most `st` commands have no tests of their own.

## Phases, in the suggested order

Each phase is a few commits on `refactor`. `./check` passes after every commit. I stop
at the end of each phase and report before starting the next.

### Phase 0: safety net (small)

Nothing else is safe without this.

1. Golden-output tests for the `st` commands, run against the fixture library: `works`,
   `search`, `toc`, `read`, `near`, `cite`, `sources`, `verse`, `bible-search`, `places`,
   `place`, `people`, `person`, `commentary`. They record today's output exactly.
2. Characterization tests for the importers that the fixtures can exercise (`thml`,
   `pdf` assembly, `spurgeon` headers, `westminster`), using small sample inputs.
3. A complexity report: ruff's `C901` at 10, with the 19 known functions listed as
   exceptions. New code must pass; the list shrinks in phase 5.
4. A rule against new imports inside functions (ruff `PLC0415`), with today's 30 listed
   the same way.
5. A type checker in report-only mode, to see how much it finds. I suggest mypy, not
   strict. Whether it becomes a gate is decided in phase 6.

### Phase 1: imports (small)

1. Break the `bible` / `index.query` / `index.passages` cycle by moving the shared piece
   to the module that owns it.
2. Stop loading the catalog at import in `st.cite`, `st.index.query`, `st.bible` and
   `theo.prefs`: turn those tables into functions that load on first use.
3. Move function-level imports to the top of the file. Kept, with a comment saying why:
   the fast path in `st/client.py` and the preload in `st/server.py`, which exist so a
   command starts quickly when the lookup service is running.

### Phase 2: settings (medium to large; the main change)

1. `st.settings.Settings` and `theo.settings.Settings`: frozen dataclasses holding
   everything now read from the environment. One `load()` function each, called once at
   the entry point (`st` and `theo` command lines, the lookup service, the API app).
2. Pass the settings object down. Remove the other 30 reads of `os.environ`.
3. `theo serve` builds the app from settings (`create_app(settings)`) and no longer
   writes `THEO_PORT`, `THEO_CACHE` and `THEO_AUTH` into its own environment.
4. `st.paths` stops deciding folders at import. Its 26 importers get the folders from
   settings.
5. The lookup service (`st/server.py`) builds settings per request from what the client
   sent, and no longer replaces `os.environ` for each request.

All 18 variables keep their names and meanings. Two kinds have to stay environment
variables whatever is decided later about a settings file:

- secrets: `TYPESAFE_API_KEY` (and its `_FILE` form);
- messages from a parent process to a child: `ST_SOCKET`, `ST_HIDE`, `THEO_SETTINGS`,
  `ANTHROPIC_BASE_URL`, `CLAUDE_CONFIG_DIR`. Theo sets these for the agent's process,
  and `st` reads them when the agent runs it.

Item 4 is the costly part: it touches most of `st`. I would do items 1–3 and 5 first,
then propose the shape of item 4 with a short sample before doing all of it.

### Phase 3: state (medium)

1. One `AppState` object for Theo, created when the app starts and passed to routes with
   FastAPI's dependency injection. It owns the chat sessions, the HTTP client, the
   sign-in failure counts, the lookup rate counts and the cache statistics.
2. Remove the four `global` statements.
3. In `st`, the reranker's cache and `LAST_ERRORS` become fields of an object the caller
   holds.
4. The `lru_cache` loaders (catalog, topics, vectors) stay: they cache read-only data.
   After phase 2 they take the settings they depend on as arguments.

### Phase 4: structure (medium; mostly moving code)

1. `st/cli.py` becomes a package, one module per group of commands (library, Bible,
   places and people, building). `st/cli/__init__.py` exposes `app`.
2. Group `src/theo/` into subpackages with `__init__.py` as the public interface. A first
   sketch, to be confirmed against the import graph when the phase starts:
   - `accounts/`: accounts, prefs, the sign-in rules;
   - `chat/`: agent, saved, usage, costs, summarize, forget, links;
   - `reader/`: reader, lookup, lookups, summaries, explain;
   - `llm/`: llmproxy, llmcache;
   - `public`, `bookqueue`, `log`, `config`, `cli`, `api` stay at the top.
3. Split `theo/accounts.py` and `theo/agent.py` along the responsibilities found in
   them. `st/ingest/thml.py` is split only if it has a natural seam.
4. Update `CLAUDE.md`, `DESIGN.md`, `FRONTEND.md`, `README.md` and the `add-book` skill
   for every path that moved.

### Phase 5: complexity (medium)

Reduce the 19 functions over 10, worst first, each behind a test from phase 0:

- first: `theo.agent._ask`, `theo.links.activity`, `theo.llmproxy.forward`,
  `st.index.query.search`, `st.conversation.parse`, `st.index.people.build` and
  `family`;
- then the importers (`thml`, `grudem`, `spurgeon`, `pdf`, `westminster`,
  `web_essay`). These are parsers for one source each. Where the branching follows the
  source's quirks, I'll leave the function whole and keep it on the exceptions list.

### Phase 6: types (small to medium)

Fix what the type checker reports, add missing signatures on public functions, then make
the checker part of `./check`.

## Why this order

- Phase 0 first, because "preserve behaviour" can't be checked without it.
- Phase 1 is cheap and removes the import-time work that makes phase 2 harder.
- Phase 2 before phase 3: state objects need the settings they are built from.
- Phase 4 after 2 and 3, so files are moved once, in their final shape.
- Phase 5 late, because several complex functions get simpler once settings and state
  are passed in.
- Phase 6 last, so types are written against the final structure.

A natural stopping point is after phase 3: by then the settings, state and import rules
are met, and what remains is layout and tidying.

## Risks

- **Start-up time of `st`.** The agent runs `st` many times per answer. Moving imports to
  the top could slow the fast path. I'll time `st` before and after phase 1.
- **The reload mode of `./run`.** With `--reload`, uvicorn starts the app in a second
  process, so `create_app(settings)` cannot be handed an object. That process has to
  load settings itself, from a file or from the environment.
- **Phase 2 item 4** changes many function signatures in `st`. It may turn out better to
  pass one `Library` object (folders, catalog, database) than loose settings.
- **Thin tests for the importers.** A change there can only be fully checked by running
  `st ingest` on the real library and comparing `data/books/` before and after. I'll do
  that comparison at the end of any phase that touches `st/ingest/`.

## Decisions made (2026-12-10)

1. **Settings source.** Keep today's environment variables for now; a settings file can
   come later. Each variable is read in exactly one place, the `load()` function of its
   package's settings module. Phase 2 ends with a test that fails if `os.environ` or
   `os.getenv` appears anywhere else in `src/`.
2. **Type checker.** mypy, report-only from phase 0, a gate in phase 6.
3. **Merging.** `refactor` is merged into `main` once, at the end. No feature work
   happens on `main` in the meantime.

## Progress

### Phase 0: done (2026-12-10)

- `tests/test_cli_golden.py`: the exact output of 76 `st` command lines, in
  `tests/golden/`.
- `tests/test_importers.py`: 10 tests on made-up sources for the ThML importer, the PDF
  text functions and Spurgeon's sermon headers, in `tests/golden/importers/`.
- `tests/compare_library.py`: rebuilds the real library in a temporary folder and
  compares it with `data/`. Today's code reproduces `data/books/` (5,739 files) and every
  table of `data/theology.db` exactly. It takes about 3 minutes, so the importers can be
  checked against the real books after every change to them.
- Ruff now enforces complexity (10) and no imports inside functions, in `src/`. The
  existing cases carry `# noqa`: 19 for complexity, 27 for imports.
- `./check types` runs mypy: 96 errors in 31 files today. Not part of `./check` yet.
- 287 tests pass (201 before).

Found on the way, and left as they are (fixing them changes behaviour):

- `st read <work id>` (for example `st read creeds`) crashes with a `TypeError`. `st toc`
  accepts a work ID; `st read` does not. Recorded in `tests/golden/read-work.txt`.

Baseline for phase 1, on this machine: an `st` command run without the lookup service
takes about 340 ms, of which importing `st.cli` is 285 ms. About 190 ms of that is
`st.bible` and `st.cite` loading the catalog at import. Handing a command to the
lookup service costs 16 ms.

### Phase 1: done (2026-12-10)

- No import cycles are left, counting imports inside functions too.
  - `st.bible` is now references and versions only, and imports nothing from the index.
    Its three queries on the index (`omitted`, `outline`, `chapter`) moved to the new
    `st.index.scripture`.
  - `passages.listing` became `query.passage_listing`, so `st.index.passages` no longer
    needs `st.index.query`.
  - `st.server.serve(app)` is given the commands to run, so it no longer imports
    `st.cli`. The service is started with `python -m st.client server` (what `st server`
    runs); `python -m st.server` is gone.
- Nothing reads `catalog.yaml` at import any more. `bible.VERSIONS`,
  `query.CATEGORY_ORDER`, `prefs.SHELVES` and the tables in `st.cite` are now functions
  that load on first use
  (`bible.versions()`, `catalog.category_order()`, `prefs.shelf_prompts()`). The catalog
  file was also being parsed twice; it is parsed once.
- Imports inside functions: 27 down to 5, each with its reason in a comment:
  - `st.client` importing `st.cli` (the fast path to the lookup service);
  - `fastembed` twice in `st.index.vectors` and `typesafe_sdk` in `st.rerank` and
    `st.jev` (slow third-party imports that most commands never need).
- Start-up: an `st` command without the lookup service now takes about 237 ms (340
  before); importing `st.cli` takes 91 ms (285 before). Through the service: unchanged.
- The golden outputs are unchanged, and `tests/compare_library.py` reports the real
  library unchanged.

Still done at import, and left for phases 2 and 3 where they belong:

- `st.paths` and `theo.llmproxy` read the environment (phase 2).
- `theo.api` sets up logging and builds the app (phase 2, `create_app`).
- `theo.bookqueue.PUBLIC_DOMAIN_BEFORE` reads today's date at import, so a server left
  running over New Year keeps last year's cut-off (phase 3).

### Phase 2: done (2026-12-10; item 4 done with phase 3)

- `st.settings` and `theo.settings` are the only modules that read the environment. Each
  has a frozen `Settings` and one `load()`, and lists its variables at the top.
  `tests/test_settings.py` fails if `os.environ` or `os.getenv` appears anywhere else in
  `src/`. All 18 variables keep their names and meanings.
- `st`:
  - The `st` command loads the settings once (`st.client`) and gives them to the
    commands as the Typer context's object: `app(obj=settings)`.
  - The library functions take what they need as arguments. `Q.search`,
    `V.hybrid_search`, `rerank_hits` and `topics.find` take the open index, so hiding a
    reader's works (`ST_HIDE`) is no longer a hidden default of `Q.connect()`. The Jev
    functions take the key (`jev.Credentials`). `conversation.save` takes the hidden
    works and the reader's settings.
  - The lookup service reads each command's settings from the environment its client
    sent, and no longer replaces its own environment for each command.
- Theo:
  - `theo.api.create_app(settings)` builds the app; the app keeps its settings and the
    routes pass on what is needed (`Depends(app_settings)`): the address of the API
    pass-through, Claude Code's folder, whether readers sign in, whether the cache is on.
  - `theo serve` passes the app to uvicorn directly. With `--reload`, uvicorn starts the
    app in another process, so the options go through the environment:
    `theo.settings.export` writes them and `create_app()` loads them. That is the one
    place Theo writes to its own environment.
  - What Theo sets for a chat's agent (`ST_HIDE`, `THEO_SETTINGS`) is written by
    `st.settings.for_agent`, beside the `load()` that reads it back.
- Tests no longer set environment variables to configure Theo: they share one app
  (`tests/theo_app.py`) and change a setting for one test with
  `configure(monkeypatch, …)`.
- 293 tests pass. `theo serve` was started by hand signed-in, with `--no-auth`, and with
  `--no-auth --reload`; each answered as it should. Not tried: a real question through
  the agent (it spends API credit).

### Phase 3: done (2026-12-10), with phase 2's item 4

State:

- Theo: `theo.state.AppState` holds what a running app keeps in memory. `create_app` makes
  it; routes get it with `Depends(app_state)`. Its parts:
  - `proxy` (`llmproxy.Proxy`): the secret paths in use, each chat's cache counts, and the
    HTTP client to the real API;
  - `sessions` (`agent.Sessions`): the open chats;
  - `jobs` (`summaries.Jobs`): summaries and explanations being written;
  - failed sign-in counts, lookup counts, and the Sources page cache.
- `st`: `rerank.Judge` holds the Jev key, its answer cache and the failures of the last
  rerank. A command makes one and passes it to `rerank_hits` and `topics.find`.
- No `global` statement is left in `src/`.
- `bookqueue.public_domain_before()` reads the date when called, not at import.

Folders (phase 2, item 4):

- `st.paths` has only `ROOT`. `DATA`, `TEXTS`, `BOOKS_DIR`, `INDEX_DB` and the constants
  built from them (`DB_PATH`, `OUT`, `VECS`, `CACHE`, `DIR`, `BIBLES_DIR`, `GEO`,
  `PEOPLE`, `FEEDBACK_FILE`) are gone.
- `st`: functions take the folder or file they use. `Q.connect(index_db, hidden)`;
  `build(index_db, books_dir, texts)`; `ingest(texts, books_dir, works)`;
  `catalog.path(texts, work)`. A connection knows its file (`db.path`), and the vectors
  are found beside it (`vectors.files(index_db)`).
- Theo: the settings carry `data` (Theo's own files) and `index_db`. Every function that
  opens `app.db`, `usage.db` or the response cache takes `data_dir` as its first argument
  (173 functions), and routes get it with `Depends(app_data_dir)`. A script added the
  argument and passed it at each call; mypy with `--check-untyped-defs` confirmed that no
  call was missed.
- The `theo` command loads its settings once (`theo.cli.run`) and gives them to its
  commands, as `st` does.
- Tests no longer replace module constants to move files: they pass a folder, or use
  `configure(monkeypatch, data=tmp_path)`.

Checks: 293 tests pass; `./check` passes; the full library rebuild matches `data/`;
`theo serve` was started by hand in three modes and a spread of endpoints answered on the
real library. Not tried: a real question through the agent, and `st search --rerank` or
`st topic` against Jev (both spend credit; their logic is covered with Jev faked).

Still fixed at import, by choice: paths under `ROOT` that are part of the repository
(`catalog.yaml`, `data/loci.yaml`, `conversations/`, `study/`). They are not settings.

Noticed, not changed: `st fetch` always downloads into `ROOT/texts`, ignoring `ST_TEXTS`.

### Phase 4: done (2026-12-10)

Only moves: no function's behaviour changed.

- `st/cli.py` (760 lines) is the package `st/cli/`, one module per group of commands:
  `build` (fetch, ingest, index, catalog), `library` (topic, works, search, toc, read,
  find, near, sources, cite), `scripture`, `gazetteer` (places and people), `service`.
  `app.py` holds the Typer app and what the commands share.
- Theo's modules are grouped: `llm/` (llmproxy, llmcache, costs), `chat/`, `reader/`
  (profile, prefs), `scripture/` (lookup, summaries, explain).
- `theo/accounts.py` (1,000 lines) is the package `accounts/`: db, users, invitations,
  signup, site, events, quotas. Its `__init__` is the interface, so callers still write
  `accounts.something`.
- `theo/agent.py` (537 lines) is five modules in `chat/`: `options` (how the agent is
  set up), `session` (one chat), `sessions` (the open chats), `conversations` (those
  saved on disk), `sources` (an answer's Sources).
- Logger names (`theo.agent` and so on) are unchanged, so the logs read as before.
- No import cycles. One file is still over 400 lines: `st/ingest/thml.py` (437), a
  single parser with no natural seam.

One visible change: in `st --help`, `cite` is now listed after `sources` (it was last).

### Phase 5: done (2026-12-10)

Ten of the 19 functions are now within the limit, each split into named steps:

- `theo.chat.session._ask` (was 32): a new `Reply` object (`chat/reply.py`) reads the
  agent's messages and makes the browser's events; `_ask` keeps the order of the turn;
- `theo.chat.links.activity` (22), `theo.llm.llmproxy.forward` (17);
- `st.index.query.search` (18), `st.conversation.parse` (18);
- `st.index.people.build` (23) and `family` (17);
- `st catalog --check` (16), `st.fetch.fetch` (11), `st.bible.parse` (11).

Nine stay on the exceptions list (`# noqa: C901`), all parsers of one source's layout,
where the branches are the source's quirks and read best in one place: `thml._fill` and
`_split_table`, `grudem.build`, `spurgeon._header`, `sermon` and `build`,
`pdf.assemble`, `westminster.parse`, `web_essay.build`.

A bug found and fixed: since phase 2, a search for a Bible reference that matched
nothing (`st search "Obadiah 1:3"`) crashed, because its fallback to a word search was
called without the index. No test covered it; one does now.

Checks: 295 tests pass; `./check` passes; the full library rebuild matches `data/`.

### Phase 6: done (2026-12-10)

- mypy is one of the checks: `./check` runs it after ruff (`./check types` runs it
  alone), so CI and the pre-push hook do too. It reports no errors in `src/`.
- It also checks functions that have no annotations (`check_untyped_defs`).
- The 94 errors it reported are fixed, most by saying what a variable holds or by
  stating a fact the code relied on (`assert m`, where a pattern always matches). Six
  lines carry a `# type: ignore[...]` with the reason beside it: four where a missing
  value is already an error (three in `pdf.py`, one in `web_essay.py`), two where the
  catalog's optional fields are passed on (`ingest/run.py`), and Jev's `Noul` call.
- lxml has no type stubs here, so mypy is told not to look for them.
- Signatures added: every `db` parameter (33) is `sqlite3.Connection`, or
  `Connection | None` in the four chat functions that work without an index; the
  query and citation functions (`st.index.query`, `st.cite`) say what they take and
  return.

Left: 227 functions still lack a full signature. 122 are route handlers and commands,
which FastAPI and Typer call, not our code; the rest are mostly parsers' helpers that
take lxml elements. New functions should have signatures; requiring them everywhere
(`disallow_untyped_defs`) is not turned on.

Checks: 295 tests pass; `./check` passes, mypy included; the full library rebuild
matches `data/`.

### After the plan: Theo's use of `st` (2026-12-10)

Theo imports `st` and never the reverse. Four places where Theo reached past `st`'s
public functions are fixed:

- The Sources page's SQL on the index is now `st.index.query`: `work`, `build_id` and
  `work_stats`.
- `st.bible.book_names()` replaces Theo's import of the private `_ALIASES`.
- `st.conversation` reads back what its Stop hook writes: `saved_sessions`,
  `settings_used`, `hook_error`.
- `theo.paths` names the repository folders Theo uses (`study/`, `web/dist`,
  `improvements/`) once, in place of `ROOT / ...` in seven files.

A test (`tests/test_settings.py`) fails if Theo imports a private name from `st` or
writes SQL on the index's tables.

Not done, on purpose: one shared FastAPI dependency that opens the index for a route.
A SQLite connection belongs to the thread that opened it, and FastAPI may open it on
another; the routes also answer a missing index differently (503, 404 or an empty
list).

### After the plan: SQL and the databases (2026-12-10)

- Tables are defined in `.sql` files, one per database: `theo/store/app.sql`,
  `usage.sql`, `llm_cache.sql`, and four in `st/index/sql/`.
- SQL is written only in the modules that own a table (12 modules and folders). The
  stray queries moved: feedback's left its route module for `theo/feedback.py`; three
  in `st` became `st.index.query` functions.
- Every query is named before it is run: `sql = "..."`, then `db.execute(sql, args)`.
  A function with several queries names each for what it does.
- Theo's three databases are classes (`theo.store`): `AppDb(data_dir)`, `UsageDb`,
  `CacheDb`. A function takes the one it uses in place of the data folder
  (`app: AppDb`), so mypy refuses the wrong one. One class, `Database`, does the
  work; each of the three only names its file, its tables and the columns added
  since. The server makes each once and keeps it (`AppState`); a chat and deleting
  a conversation take all three. Tables, and columns added since, are made on first
  use, not at every connection.
- The library's index is an object in the same style: `IndexDb(settings.index_db)`
  in `st/index/database.py`, with `connect(hidden)` in place of `Q.connect(path,
  hidden)`. What reads the index takes it (`index_db: IndexDb`). It shares no base
  class with Theo's: it is read-only and makes no tables (`st index` writes a new
  file). Where only the files beside the index are wanted (the vectors, a cache),
  the argument is its path, named `index_path`.
- Tests in `tests/test_settings.py` hold the three SQL rules; `tests/test_store.py`
  covers the database objects.

One behaviour change: opening `app.db` makes all of its tables, where each feature used
to make only its own.

Checks: 306 tests pass; `./check` passes; the full library rebuild matches `data/`; on
copies of the real `app.db`, `usage.db` and `llm_cache.db` no table or column changes.

