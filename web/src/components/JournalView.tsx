// The My journal page: everything the reader has written, by date or in the Bible's order, with a
// search box and filters. An entry opens in the side panel, its passage in the Bible reader.
import { useMemo, useState } from "react";
import { errorText } from "../api";
import {
  asMarkdown,
  excerpt,
  journal,
  longDate,
  passageLabel,
  search,
  sorted,
  STANDARD_TEMPLATE,
  useJournal,
  type Entry,
  type Filters,
} from "../journal";

const NO_FILTERS: Filters = { book: "", from: "", to: "" };

export function JournalItem({ entry, query, onOpen }: { entry: Entry; query: string; onOpen: (t: string) => void }) {
  return (
    <li className="journal-item">
      <div className="journal-item-head">
        {entry.passages.length > 0 && (
          <button
            className="link-btn"
            onClick={() => onOpen(`read:${passageLabel(entry.passages.slice(0, 1))}`)}
            title="Open in the Bible reader"
          >
            <strong>{passageLabel(entry.passages)}</strong>
          </button>
        )}
        <span className="muted small">{longDate(entry.created)}</span>
      </div>
      <button className="journal-excerpt" onClick={() => onOpen(`journal:${entry.id}`)} title="Open this entry">
        {excerpt(entry.text, query).map((p, i) => (p.mark ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}
      </button>
    </li>
  );
}

function download(entries: Entry[]) {
  const url = URL.createObjectURL(new Blob([asMarkdown(entries)], { type: "text/markdown" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "my-bible-journal.md";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** The template the reader can add to an entry: theirs to change, or back to the standard questions. */
function TemplateEditor() {
  const { template } = useJournal();
  const now = template ?? STANDARD_TEMPLATE;
  const [draft, setDraft] = useState<string | null>(null); // null: not being changed
  const [problem, setProblem] = useState<string | null>(null);
  const save = async (text: string | null) => {
    try {
      await journal.setTemplate(text);
      setDraft(null);
      setProblem(null);
    } catch (e) {
      setProblem(`Your template wasn't saved: ${errorText(e)}`);
    }
  };
  if (draft === null)
    return (
      <button className="link-btn small" onClick={() => setDraft(now)}>
        Change my template
      </button>
    );
  return (
    <div className="journal-template">
      <label htmlFor="journal-template">
        <strong>My template</strong>{" "}
        <span className="muted small">Questions or headings to write under. Add my template, below an entry, puts them in; entries already written don't change.</span>
      </label>
      <textarea id="journal-template" value={draft} maxLength={5000} onChange={(e) => setDraft(e.target.value)} autoFocus />
      <div className="journal-template-foot">
        <button className="btn primary" onClick={() => save(draft === STANDARD_TEMPLATE ? null : draft)} disabled={!draft.trim()}>
          Save
        </button>
        <button className="btn" onClick={() => (setDraft(null), setProblem(null))}>
          Cancel
        </button>
        {draft !== STANDARD_TEMPLATE && (
          <button className="link-btn small" onClick={() => setDraft(STANDARD_TEMPLATE)}>
            Put back the standard questions
          </button>
        )}
      </div>
      {problem && <p className="error small">{problem}</p>}
    </div>
  );
}

export function JournalView({ onOpen }: { onOpen: (t: string) => void }) {
  const { written, books, ready, error } = useJournal();
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [order, setOrder] = useState<"date" | "bible">("date");
  const [problem, setProblem] = useState<string | null>(null);
  const shown = useMemo(
    () => sorted(search(written, query, filters, books), order, books),
    [written, query, filters, books, order],
  );
  const used = useMemo(() => {
    const some = new Set(written.flatMap((e) => e.passages.map((p) => p.book)));
    return books.filter((b) => some.has(b));
  }, [written, books]);
  const narrowed = Boolean(query.trim() || filters.book || filters.from || filters.to);

  const removeAll = async () => {
    const n = written.length === 1 ? "your one entry" : `all ${written.length} entries`;
    if (!window.confirm(`Delete your whole journal, ${n}? This can't be undone. You may want to download it first.`)) return;
    try {
      await journal.removeAll();
      setProblem(null);
    } catch (e) {
      setProblem(`Your journal wasn't deleted: ${errorText(e)}`);
    }
  };

  if (!ready) return <p className={error ? "error" : "muted"}>{error ? `Your journal couldn't be opened: ${error}` : "Loading…"}</p>;
  return (
    <div className="journal">
      <h1>My journal</h1>
      <p className="muted small">
        Other readers can't see your journal, and Theo doesn't read it. The person who runs Theo could, in principle,
        open the file it is kept in.
      </p>
      <div className="journal-tools">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search your words, or a passage (Romans 8)"
          aria-label="Search your journal"
        />
        <button className="btn primary" onClick={() => onOpen(`journal:${journal.begin([])}`)}>
          New entry
        </button>
      </div>
      <div className="journal-template-row">
        <TemplateEditor />
      </div>
      {written.length > 0 && (
        <div className="journal-filters small">
          <label>
            Order{" "}
            <select value={order} onChange={(e) => setOrder(e.target.value as "date" | "bible")}>
              <option value="date">Newest first</option>
              <option value="bible">Order of the Bible</option>
            </select>
          </label>
          <label>
            Book{" "}
            <select value={filters.book} onChange={(e) => setFilters({ ...filters, book: e.target.value })}>
              <option value="">Any</option>
              {used.map((b) => (
                <option key={b}>{b}</option>
              ))}
            </select>
          </label>
          <label>
            From{" "}
            <input type="date" value={filters.from} max={filters.to || undefined} onChange={(e) => setFilters({ ...filters, from: e.target.value })} />
          </label>
          <label>
            To{" "}
            <input type="date" value={filters.to} min={filters.from || undefined} onChange={(e) => setFilters({ ...filters, to: e.target.value })} />
          </label>
          {narrowed && (
            <button
              className="link-btn small"
              onClick={() => {
                setQuery("");
                setFilters(NO_FILTERS);
              }}
            >
              Show all
            </button>
          )}
        </div>
      )}
      <p className="muted small" role="status">
        {written.length === 0
          ? "Nothing here yet. In the Bible, tap verses and choose Write; or start a new entry here."
          : narrowed
            ? `${shown.length} of ${written.length} ${written.length === 1 ? "entry" : "entries"}`
            : `${written.length} ${written.length === 1 ? "entry" : "entries"}`}
      </p>
      <ul className="journal-list">
        {shown.map((e) => (
          <JournalItem key={e.id} entry={e} query={query} onOpen={onOpen} />
        ))}
      </ul>
      {written.length > 0 && (
        <div className="journal-all small">
          <button className="link-btn small" onClick={() => download(written)}>
            Download my journal
          </button>
          <button className="link-btn small" onClick={removeAll}>
            Delete my whole journal
          </button>
          <span className="muted">What you delete stays in Theo's encrypted backups for up to 30 days.</span>
        </div>
      )}
      {problem && <p className="error">{problem}</p>}
    </div>
  );
}
