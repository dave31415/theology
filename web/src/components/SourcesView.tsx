import { useEffect, useState } from "react";
import { shelvesOf } from "../librarySearch";
import { LibrarySearch } from "./LibrarySearch";

type Work = {
  id: string;
  author: string;
  title: string;
  year: number;
  tradition: string;
  words: number;
  covers: string | null;
  sermons: number | null;
};
type Group = { author: string; works: Work[]; words: number; covers: string | null };
type Shelf = { id: string; name: string; works: Work[]; groups: Group[] };
type Library = { shelves: Shelf[]; bibles: { id: string; label: string; note: string }[] };

// "Charles Hodge" -> "Hodge", for listing authors by surname
const surname = (a: string) => a.replace(/\s*\(.*\)$/, "").split(" ").pop() ?? a;

const words = (n: number) =>
  n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)}M words` : `${Math.round(n / 1000).toLocaleString()}k words`;

/** Every source in the library, by shelf, under a search of the whole library (LibrarySearch).
 *  Opening a work shows its outline in the Passage section. Without onOpen (the front page, signed
 *  out) it's a list to read: no search, the titles aren't links, and it lists what any reader may
 *  see (/api/library/public). onAsk turns a search into a question for Theo. */
export function SourcesView({ onOpen, onAsk }: { onOpen?: (id: string) => void; onAsk?: (question: string) => void }) {
  const [lib, setLib] = useState<Library | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    fetch(onOpen ? "/api/library" : "/api/library/public")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.statusText))))
      .then(setLib)
      .catch((e) => setError(String(e.message ?? e)));
  }, [onOpen]);

  const work = (w: Work, showAuthor = true) => (
    <li key={w.id} className="src-work">
      {onOpen ? (
        <button className="link-btn src-title" onClick={() => onOpen(w.id)}>
          {w.title}
        </button>
      ) : (
        <span className="src-title">{w.title}</span>
      )}
      <span className="muted">
        {showAuthor && <> — {w.author}</>} ({w.year})
      </span>
      <div className="src-meta muted small">
        {[w.tradition, w.covers && `on ${w.covers}`, w.sermons && `${w.sermons.toLocaleString()} sermons`, words(w.words)]
          .filter(Boolean)
          .join(" · ")}
      </div>
      {onOpen && (w.id === "wcf" || w.id === "wcf1647") && (
        <button className="link-btn small" onClick={() => onOpen("harmony:overview")}>
          Where the confessions differ: the WCF beside Savoy, the 1689 and its 1647 text
        </button>
      )}
    </li>
  );

  if (error) return <p className="error">{error}</p>;
  if (!lib) return <p className="muted">Loading…</p>;
  const count = lib.shelves.reduce((n, s) => n + s.works.length + s.groups.reduce((m, g) => m + g.works.length, 0), 0);
  const authors = [
    ...new Set(lib.shelves.flatMap((s) => [...s.works.map((w) => w.author), ...s.groups.map((g) => g.author)]).filter(Boolean)),
  ].sort((a, b) => surname(a).localeCompare(surname(b)));
  return (
    <div className="sources">
      <h1>Sources</h1>
      {onOpen && (
        <LibrarySearch shelves={shelvesOf(lib.shelves.map((s) => s.id))} authors={authors} onOpen={onOpen} onAsk={onAsk} />
      )}
      <p className="muted">
        {count} works on {lib.shelves.length} shelves, and {lib.bibles.length} Bibles.
        {onOpen ? " Open a work to see its contents." : ""}
      </p>
      {lib.shelves.map((s) => (
        <section key={s.id} className="src-shelf">
          <h2>{s.name}</h2>
          <ul>
            {s.groups.map((g) => (
              <li key={g.author} className="src-work">
                <details>
                  <summary>
                    <span className="src-title">{g.author}</span>{" "}
                    <span className="muted">({g.works.length} volumes)</span>
                    <div className="src-meta muted small">
                      {[g.works[0].tradition, g.covers && `on ${g.covers}`, words(g.words)].filter(Boolean).join(" · ")}
                    </div>
                  </summary>
                  <ul>{g.works.map((w) => work(w, false))}</ul>
                </details>
              </li>
            ))}
            {s.works.map((w) => work(w))}
          </ul>
        </section>
      ))}
      <section className="src-shelf">
        <h2>Bibles</h2>
        <ul>
          {lib.bibles.map((b) => (
            <li key={b.id} className="src-work">
              <span className="src-title">{b.label}</span>
              <div className="src-meta muted small">{b.note}</div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
