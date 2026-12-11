// A book's introduction (theo.scripture.intros), written ahead of time and the same for everyone:
// - BookIntro: the card at the start of the book in the Bible reader, open on the first visit to
//   the book and closed after that unless the reader opens it (remembered per browser, reading.ts);
// - IntroView: the same introduction in the side panel's Commentary section (`intro:<book>`).
// Its verse ranges are `read:` links (the reader goes there); its sources open in the side panel.
import { useEffect, useState } from "react";
import { getIntro, type BookIntroduction, type IntroSource } from "../api";
import { introOpen, saveIntroOpen } from "../reading";
import { useMe } from "./Auth";
import { Markdown } from "./Markdown";

const bookName = (b: string) => (b === "Psalm" ? "Psalms" : b);

/** "Calvin, Henry and JFB" */
function names(list: string[]): string {
  return list.length <= 1 ? (list[0] ?? "") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

/** Whose introductions it was written from, and the list of them (each opens in the side panel). */
function IntroSources({ sources, onOpen }: { sources: IntroSource[]; onOpen: (t: string) => void }) {
  const [open, setOpen] = useState(false);
  const commentators = [...new Set(sources.filter((s) => s.kind === "intro").map((s) => s.name))];
  const dictionaries = [...new Set(sources.filter((s) => s.kind === "dictionary").map((s) => s.name))];
  const outline = sources.some((s) => s.kind === "outline");
  return (
    <div className="summary-sources small">
      <span className="muted">
        AI-written from the introductions of {names(commentators) || "the commentators"}
        {dictionaries.length > 0 && `, and ${names(dictionaries.map((d) => `${d}'s`))} ${dictionaries.length > 1 ? "dictionaries" : "dictionary"}`}
        {outline && "; the outline follows JFB's sections"}. Check anything important in the sources themselves.
      </span>{" "}
      ·{" "}
      <button className="link-btn small" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        Sources {open ? "▾" : "▸"}
      </button>
      {open && (
        <ul className="intro-sources">
          {sources.map((s) => (
            <li key={s.id + s.kind}>
              <button className="link-btn small" onClick={() => onOpen(s.id)} title={`${s.author}, ${s.work}`}>
                {s.name}
              </button>
              <span className="muted"> · {s.kind === "outline" ? "sections of the book" : s.heading}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function useIntro(book: string) {
  const [intro, setIntro] = useState<BookIntroduction | null | undefined>(undefined); // undefined: loading
  useEffect(() => {
    let live = true;
    setIntro(undefined);
    getIntro(book)
      .then((d) => live && setIntro(d))
      .catch(() => live && setIntro(null));
    return () => {
      live = false;
    };
  }, [book]);
  return intro;
}

/** The card at the start of a book in the reader; nothing if the book has no introduction yet. */
export function BookIntro({ book, onOpen }: { book: string; onOpen: (t: string) => void }) {
  const me = useMe();
  const intro = useIntro(book);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (intro) setOpen(introOpen(me.username, book));
  }, [intro, book, me.username]);
  if (!intro) return null;
  const toggle = () => {
    saveIntroOpen(me.username, book, !open);
    setOpen(!open);
  };
  return (
    <section className={`book-intro ${open ? "open" : ""}`} aria-label={`Introduction to ${intro.title}`}>
      <button className="book-intro-head" aria-expanded={open} onClick={toggle}>
        <span>Introduction to {intro.title}</span> <span aria-hidden="true">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="book-intro-body">
          <Markdown text={intro.text} onPassage={onOpen} />
          <IntroSources sources={intro.sources} onOpen={onOpen} />
        </div>
      )}
    </section>
  );
}

/** The introduction in the side panel. */
export function IntroView({ book, onOpen, onTitle }: { book: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const intro = useIntro(book);
  useEffect(() => onTitle(`Introduction to ${intro?.title ?? bookName(book)}`), [intro, book, onTitle]);
  return (
    <div className="panel-body summary-view">
      {intro === undefined && <p className="muted">Loading…</p>}
      {intro === null && <p className="muted">There's no introduction to {bookName(book)} yet.</p>}
      {intro && (
        <>
          <Markdown text={intro.text} onPassage={onOpen} />
          <IntroSources sources={intro.sources} onOpen={onOpen} />
        </>
      )}
    </div>
  );
}
