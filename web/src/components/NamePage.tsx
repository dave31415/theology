// What person and place pages share (PersonView.tsx, PlaceView.tsx): the verse list, the
// dictionary entries, the events (timelines), the search for people and places together, and
// Ask Theo.
import { lazy, useEffect, useState, type ReactNode } from "react";
import { searchNames, type DictionaryEntry, type FoundName, type NameMeaning, type TimelineEvent, type VerseList } from "../api";
import { timelineBlock } from "../timelineSpec";

export const MapView = lazy(() => import("./MapView")); // Leaflet loads only with a map
export const FamilyView = lazy(() => import("./FamilyView"));

/** "12:25–13:2" in Acts -> "read:Acts 12:25-13:2": opens the Bible reader there. */
export const readTarget = (book: string, ref: string) => `read:${book} ${ref.replace("–", "-")}`;

const plural = (n: number, word: string) => `${n.toLocaleString()} ${word}${n === 1 ? "" : "s"}`;

/** A page's section: a small heading and its body. */
export function PageSection({ title, note, children }: { title: string; note?: ReactNode; children: ReactNode }) {
  return (
    <section className="name-section">
      <h4>{title}</h4>
      {note && <p className="muted small name-note">{note}</p>}
      {children}
    </section>
  );
}

const EVENTS_SHOWN = 12;

/** The events a person takes part in or a place sees (st.index.events), in order; any of them,
 *  or "Show on a timeline", opens them all on a timeline in the side panel. */
export function EventsSection({ events, title, onOpen }: { events: TimelineEvent[]; title: string; onOpen: (t: string) => void }) {
  const [all, setAll] = useState(false);
  const open = () => onOpen(`timeline:${timelineBlock(title, events.map((e) => e.id))}`);
  const shown = all ? events : events.slice(0, EVENTS_SHOWN);
  return (
    <PageSection title="Events">
      <ul className="name-list">
        {shown.map((e) => (
          <li key={e.id}>
            <button className="link-btn" onClick={open}>
              {e.title}
            </button>{" "}
            <span className="muted small">{e.date}</span>
          </li>
        ))}
      </ul>
      <p className="small">
        <button className="link-btn" onClick={open}>
          Show on a timeline
        </button>
        {events.length > EVENTS_SHOWN && !all && (
          <>
            {" · "}
            <button className="link-btn" onClick={() => setAll(true)}>
              Show all {events.length}
            </button>
          </>
        )}
      </p>
    </PageSection>
  );
}

/** "Named in 29 verses, Acts 4 – Colossians 4". */
export function namedIn(v: VerseList): string {
  return `Named in ${plural(v.count, "verse")}${v.span ? `, ${v.span}` : ""}`;
}

/** Every verse naming them: the first few in full, by book; the rest as references, with "Show all". */
export function VerseListView({ list, onOpen }: { list: VerseList; onOpen: (t: string) => void }) {
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [list]);
  if (!list.listed || !list.count) return null;
  const more = list.count - list.shown.length;
  const books: { book: string; verses: VerseList["shown"] }[] = [];
  for (const v of list.shown) {
    if (books[books.length - 1]?.book !== v.book) books.push({ book: v.book, verses: [] });
    books[books.length - 1].verses.push(v);
  }
  return (
    <PageSection title="Verses">
      <div className="name-verses">
        {books.map((b) => (
          <div key={b.book}>
            <div className="name-book">{b.book}</div>
            {b.verses.map((v) => (
              <p key={v.ref} className="name-verse">
                <button className="link-btn" onClick={() => onOpen(`read:${v.ref}`)}>
                  {v.ref.slice(v.ref.lastIndexOf(" ") + 1)}
                </button>{" "}
                {v.text || <span className="muted">(not in this Bible)</span>}
              </p>
            ))}
          </div>
        ))}
      </div>
      {more > 0 && !all && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          Show all {plural(list.count, "verse")}
        </button>
      )}
      {more > 0 && all && <VerseRefs list={list} onOpen={onOpen} />}
    </PageSection>
  );
}

/** Every verse as references, by book: "Acts 4:36 · 9:27 · 13:1–2". */
function VerseRefs({ list, onOpen }: { list: VerseList; onOpen: (t: string) => void }) {
  return (
    <ul className="name-refs">
      {list.groups.map((g) => (
        <li key={g.book}>
          <strong>{g.book}</strong>{" "}
          {g.refs.map((r, i) => (
            <span key={r}>
              {i > 0 && " · "}
              <button className="link-btn" onClick={() => onOpen(readTarget(g.book, r))}>
                {r}
              </button>
            </span>
          ))}
        </li>
      ))}
    </ul>
  );
}

/** Hitchcock's meaning of the name, labelled as the 19th-century guess it often is. */
export function Meanings({ meanings }: { meanings: NameMeaning[] }) {
  if (!meanings.length) return null;
  return (
    <p className="small name-meaning">
      <span className="muted">Hitchcock's meaning of the name (1869):</span>{" "}
      {meanings.map((m, i) => (
        <span key={m.id}>
          {i > 0 && "; "}
          {meanings.length > 1 && `${m.title}, `}“{m.text}”
        </span>
      ))}
    </p>
  );
}

/** "Dictionaries · Easton · Smith", each opening its entry in the side panel. */
export function Dictionaries({ entries, onOpen, note }: { entries: DictionaryEntry[]; onOpen: (t: string) => void; note?: string }) {
  if (!entries.length) return null;
  const several = new Set(entries.map((e) => e.title)).size > 1;
  return (
    <PageSection title="Dictionaries" note={note}>
      <p className="small name-dicts">
        {entries.map((d, i) => (
          <span key={d.id}>
            {i > 0 && " · "}
            <button className="link-btn" onClick={() => onOpen(d.id)} title={`${d.name}: ${d.title}`}>
              {d.name}
              {several && `: ${d.title}`}
            </button>
          </span>
        ))}
      </p>
    </PageSection>
  );
}

/** Ask Theo about them: a full answer in the chat. */
export function AskTheo({ label, question, busy, onAsk }: { label: string; question: string; busy: boolean; onAsk: (q: string) => void }) {
  return (
    <p className="name-ask">
      <button className="btn" disabled={busy} onClick={() => onAsk(question)} title={busy ? "Theo is answering" : question}>
        Ask Theo about {label}
      </button>
    </p>
  );
}

/** Find anyone or anywhere in the Bible, to open their page. */
export function NameSearch({ onOpen }: { onOpen: (t: string) => void }) {
  const [q, setQ] = useState("");
  const [found, setFound] = useState<FoundName[]>([]);
  useEffect(() => {
    if (q.trim().length < 2) {
      setFound([]);
      return;
    }
    let live = true;
    const t = setTimeout(() => {
      searchNames(q.trim())
        .then((n) => live && setFound(n))
        .catch(() => {});
    }, 200);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [q]);
  return (
    <div className="fam-search name-search">
      <input
        type="search"
        placeholder="Find someone or somewhere…"
        aria-label="Find a person or place in the Bible"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && setQ("")}
      />
      {found.length > 0 && (
        <ul className="fam-found">
          {found.map((n) => (
            <li key={`${n.kind}:${n.id}`}>
              <span className={`name-kind ${n.kind}`}>{n.kind}</span>{" "}
              <button
                className="link-btn"
                onClick={() => {
                  onOpen(`${n.kind}:${n.id}`);
                  setQ("");
                }}
              >
                {n.name}
              </button>
              <span className="muted small">
                {n.what && ` ${n.what}`} · {plural(n.verses, "verse")}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
