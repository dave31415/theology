import { useContext, useState, type FormEvent } from "react";
import {
  FIRST,
  groupByWork,
  hitTarget,
  search,
  segments,
  withMore,
  type Hit,
  type SearchParams,
  type SearchResult,
  type Shelf,
  type Snippet,
} from "../librarySearch";
import { BibleContext } from "../settings";

type Kept = { params: SearchParams; result: SearchResult | null; error: string | null; open: string[] };

// The last search, kept while the reader moves between Sources, a result and the chat, so coming
// back shows it again. (For this page load only: a search isn't saved anywhere.)
let kept: Kept | null = null;

/** The search box at the top of the Sources page: the whole library by meaning, or by exact words
 *  in quotes, narrowed by shelf (or the Bible) and author. Searching on Enter, not as you type:
 *  each search works out the meaning of the words on the server. */
export function LibrarySearch({
  shelves,
  authors,
  onOpen,
  onAsk,
}: {
  shelves: Shelf[];
  authors: string[];
  onOpen: (target: string) => void;
  onAsk?: (question: string) => void;
}) {
  const bible = useContext(BibleContext);
  const [q, setQ] = useState(kept?.params.q ?? "");
  const [shelf, setShelf] = useState(kept?.params.shelf ?? "");
  const [author, setAuthor] = useState(kept?.params.author ?? "");
  const [result, setResult] = useState<SearchResult | null>(kept?.result ?? null);
  const [error, setError] = useState<string | null>(kept?.error ?? null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string[]>(kept?.open ?? []); // works showing all their hits
  const [moreBusy, setMoreBusy] = useState<string | null>(null);

  const keep = (k: Partial<Kept>) => {
    kept = { params: { q, shelf, author }, result, error, open, ...kept, ...k };
  };

  const run = async (params: SearchParams) => {
    if (!params.q.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await search({ ...params, version: params.shelf === "bible" ? bible : undefined });
      if (r.kind === "reference" && !params.text) onOpen(`read:${r.ref}`);
      setResult(r);
      setOpen([]);
      kept = { params, result: r, error: null, open: [] };
    } catch (e) {
      const msg = String((e as Error).message ?? e);
      setError(msg);
      kept = { params, result: null, error: msg, open: [] };
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    run({ q, shelf, author: shelf === "bible" ? "" : author });
  };

  const chooseShelf = (s: string) => {
    setShelf(s);
    keep({ params: { q, shelf: s, author } });
    if (result && q.trim()) run({ q, shelf: s, author: s === "bible" ? "" : author });
  };

  const more = async (work: string) => {
    if (!result || result.kind !== "library") return;
    setMoreBusy(work);
    try {
      const r = await search({ q: result.query, work, k: 12, text: true });
      if (r.kind === "library") {
        const next = { ...result, hits: withMore(result.hits, work, r.hits) };
        const o = [...open, work];
        setResult(next);
        setOpen(o);
        keep({ result: next, open: o });
      }
    } catch (e) {
      setError(String((e as Error).message ?? e));
    } finally {
      setMoreBusy(null);
    }
  };

  const clear = () => {
    setQ("");
    setResult(null);
    setError(null);
    kept = null;
  };

  return (
    <section className="lib-search" aria-label="Search the library">
      <form className="lib-search-form" onSubmit={submit} role="search">
        <input
          className="text-input"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search the library…"
          aria-label="Search the library"
          enterKeyHint="search"
        />
        <button className="btn" type="submit" disabled={busy || !q.trim()}>
          {busy ? "Searching…" : "Search"}
        </button>
      </form>
      <div className="lib-search-filters">
        <span className="chip-row" role="group" aria-label="Shelf">
          {[{ id: "", name: "All" }, ...shelves, { id: "bible", name: "Bible" }].map((s) => (
            <button
              key={s.id || "all"}
              type="button"
              className={`chip-btn ${shelf === s.id ? "on" : ""}`}
              aria-pressed={shelf === s.id}
              onClick={() => chooseShelf(s.id)}
            >
              {s.name}
            </button>
          ))}
        </span>
        {shelf !== "bible" && authors.length > 0 && (
          <select
            className="text-input lib-search-author"
            value={author}
            onChange={(e) => setAuthor(e.target.value)}
            aria-label="Author"
          >
            <option value="">Any author</option>
            {authors.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        )}
      </div>
      {!result && !error && (
        <p className="muted small lib-search-help">
          Finds passages by what they mean, or by exact words: put a phrase in "quotes" to find a sentence you remember.
          A Bible reference on its own opens the Bible there. Searching doesn't use any of your questions.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {result && (
        <Results
          result={result}
          open={open}
          moreBusy={moreBusy}
          onOpen={onOpen}
          onMore={more}
          onAsk={onAsk}
          onSearchText={() => run({ q: result.query, shelf, author, text: true })}
          onClear={clear}
        />
      )}
    </section>
  );
}

function Marked({ s }: { s: Snippet }) {
  return (
    <>
      {segments(s).map((p, i) => (p.mark ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}
    </>
  );
}

function Results({
  result,
  open,
  moreBusy,
  onOpen,
  onMore,
  onAsk,
  onSearchText,
  onClear,
}: {
  result: SearchResult;
  open: string[];
  moreBusy: string | null;
  onOpen: (target: string) => void;
  onMore: (work: string) => void;
  onAsk?: (question: string) => void;
  onSearchText: () => void;
  onClear: () => void;
}) {
  const ask = onAsk && (
    <p className="lib-search-ask muted small">
      Wanted an answer rather than passages?{" "}
      <button className="link-btn" onClick={() => onAsk(result.query)}>
        Ask Theo “{result.query}”
      </button>
    </p>
  );
  if (result.kind === "reference")
    return (
      <div className="lib-search-results">
        <p>
          Opened <button className="link-btn" onClick={() => onOpen(`read:${result.ref}`)}>{result.ref}</button> in the
          Bible.{" "}
          <button className="link-btn" onClick={onSearchText}>
            Search the library for it instead
          </button>
        </p>
      </div>
    );
  const head = (n: number, what: string) => (
    <p className="muted small lib-search-count">
      {n ? `${n} ${what}` : "Nothing found"}
      {result.exact ? " with those exact words" : ""}.{" "}
      <button className="link-btn small" onClick={onClear}>
        Clear
      </button>
    </p>
  );
  if (result.kind === "bible")
    return (
      <div className="lib-search-results">
        {head(result.verses.length, result.verses.length === 1 ? "verse" : "verses")}
        <ul className="lib-hits">
          {result.verses.map((v) => (
            <li key={v.ref} className="lib-hit">
              <button className="lib-hit-btn" onClick={() => onOpen(`read:${v.ref}`)}>
                <span className="lib-hit-path">{v.ref}</span>
                <span className="lib-hit-snippet">
                  <Marked s={v.snippet} />
                </span>
              </button>
            </li>
          ))}
        </ul>
        {ask}
      </div>
    );
  const groups = groupByWork(result.hits);
  return (
    <div className="lib-search-results">
      {head(groups.length, groups.length === 1 ? "book" : "books")}
      {groups.map((g) => {
        const all = open.includes(g.work_id);
        const shown = all ? g.hits : g.hits.slice(0, FIRST);
        return (
          <section key={g.work_id} className="lib-work">
            <h3>
              {g.author && <>{g.author}, </>}
              <em>{g.title}</em>
              {g.year ? ` (${g.year})` : ""}
            </h3>
            <ul className="lib-hits">
              {shown.map((h) => (
                <HitItem key={h.node_id} h={h} onOpen={onOpen} />
              ))}
            </ul>
            {!all && (
              <button className="link-btn small" onClick={() => onMore(g.work_id)} disabled={moreBusy === g.work_id}>
                {moreBusy === g.work_id ? "Finding more…" : "More from this work"}
              </button>
            )}
          </section>
        );
      })}
      {ask}
    </div>
  );
}

function HitItem({ h, onOpen }: { h: Hit; onOpen: (target: string) => void }) {
  const path = h.path.length > 2 ? ["…", ...h.path.slice(-2)] : h.path;
  return (
    <li className="lib-hit">
      <button className="lib-hit-btn" onClick={() => onOpen(hitTarget(h))} title={h.cite}>
        <span className="lib-hit-path">
          {path.join(" › ")}
          {h.page && <span className="muted"> · p. {h.page}</span>}
        </span>
        <span className="lib-hit-snippet">
          <Marked s={h.snippet} />
        </span>
      </button>
    </li>
  );
}

/** "Search within this book", on a work's outline in the side panel: hits in that work only;
 *  quoted words are found paragraph by paragraph. */
export function WorkSearch({ work, onOpen }: { work: string; onOpen: (target: string) => void }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!q.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await search({ q, within: work, k: 20, text: true });
      setHits(r.kind === "library" ? r.hits : []);
    } catch (err) {
      setError(String((err as Error).message ?? err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="work-search">
      <form className="lib-search-form" onSubmit={submit} role="search">
        <input
          className="text-input"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search within this book…"
          aria-label="Search within this book"
          enterKeyHint="search"
        />
        <button className="btn" type="submit" disabled={busy || !q.trim()}>
          {busy ? "…" : "Search"}
        </button>
      </form>
      {error && <p className="error">{error}</p>}
      {hits && (
        <>
          {!hits.length && <p className="muted small">Nothing found in this book.</p>}
          <ul className="lib-hits">
            {hits.map((h, i) => (
              <HitItem key={`${h.node_id}-${i}`} h={h} onOpen={onOpen} />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
