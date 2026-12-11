import { useEffect, useState } from "react";
import { getTermEntry, loadGlossary, useGlossary, type GlossaryEntry } from "../glossary";

/** The Glossary page: every term A–Z in its group (Theology, Bible, Church and worship, Latin and
 *  Greek terms), with a filter box. Opening a term shows it in the side panel. */
export function GlossaryPage({ onOpen }: { onOpen: (target: string) => void }) {
  const { terms, groups, ready } = useGlossary();
  const [filter, setFilter] = useState("");
  useEffect(() => {
    loadGlossary();
  }, []);
  if (!ready) return <p className="muted">Loading…</p>;
  const want = filter.trim().toLowerCase();
  const shown = terms.filter(
    (t) => !want || [t.term, ...t.aka].some((n) => n.toLowerCase().includes(want)) || t.short.quote.toLowerCase().includes(want),
  );
  return (
    <div className="glossary">
      <h1>Glossary</h1>
      <p className="muted">
        {terms.length} theological and biblical terms, each defined in the words of the library's own authors. Words
        underlined in answers are here; open one for every definition the library has.
      </p>
      <input
        type="search"
        className="glossary-filter"
        placeholder="Find a term"
        aria-label="Find a term"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      />
      {shown.length === 0 && <p className="muted">No term matches “{filter}”.</p>}
      {Object.entries(groups).map(([g, label]) => {
        const here = shown.filter((t) => t.group === g);
        if (!here.length) return null;
        return (
          <section key={g} className="glossary-group">
            <h2>{label}</h2>
            <ul>
              {here.map((t) => (
                <li key={t.id} className="glossary-item">
                  <button className="link-btn glossary-term" onClick={() => onOpen(`term:${t.id}`)}>
                    {t.term}
                  </button>
                  <span className="glossary-short muted small">
                    “{t.short.quote}” — {t.short.author}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

/** A term in the side panel: every definition the reader can see, each with its citation and a
 *  link to read it in context; related terms; and Ask Theo about it. */
export function TermView({
  id,
  onOpen,
  onTitle,
  onAsk,
  busy,
}: {
  id: string;
  onOpen: (target: string) => void;
  onTitle: (t: string) => void;
  onAsk: (question: string) => void;
  busy: boolean;
}) {
  const [entry, setEntry] = useState<GlossaryEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!id) return;
    let live = true;
    setEntry(null);
    setError(null);
    onTitle("");
    getTermEntry(id)
      .then((e) => {
        if (!live) return;
        setEntry(e);
        onTitle(e.term);
      })
      .catch((e) => live && setError(String(e.message ?? e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  return (
    <div className="panel-body term-view">
      {error && <p className="error">{error}</p>}
      {!entry && !error && <p className="muted">Loading…</p>}
      {entry && (
        <>
          <h2 className="term-title">{entry.term}</h2>
          <p className="muted small">
            {entry.group_name}
            {entry.aka.length > 0 && <> · also {entry.aka.join(", ")}</>}
          </p>
          {entry.defs.map((d) => (
            <figure key={d.ord} className="term-def">
              <blockquote>“{d.quote}”</blockquote>
              <figcaption>
                <button className="link-btn" onClick={() => onOpen(d.node)} title="Read it in context">
                  {d.cite}
                </button>
              </figcaption>
            </figure>
          ))}
          {entry.related.length > 0 && (
            <p className="term-related">
              <span className="muted">Related: </span>
              {entry.related.map((r, i) => (
                <span key={r.id}>
                  {i > 0 && ", "}
                  <button className="link-btn" onClick={() => onOpen(`term:${r.id}`)}>
                    {r.term}
                  </button>
                </span>
              ))}
            </p>
          )}
          <button
            className="btn"
            disabled={busy}
            title={busy ? "Theo is answering" : undefined}
            onClick={() => onAsk(`What does “${entry.term}” mean, and why does it matter?`)}
          >
            Ask Theo about this
          </button>
          <p className="muted small term-note">
            The definitions are quotations from the books in the library, not Theo's own words.
          </p>
        </>
      )}
    </div>
  );
}
