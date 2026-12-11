// A place's page in the side panel ("place:<id>"): where it is thought to be and how certain
// that is, the other proposed sites, a small map, Hitchcock's meaning of the name, the Bible
// dictionaries' entries, the people named in the same verses, every verse naming it and Ask Theo.
// All from the index (st.index.places.page): no model calls. The places are OpenBible.info's;
// the people Theographic's.
import { Suspense, useContext, useEffect, useRef, useState } from "react";
import { errorText, getPlacePage, type PlacePage } from "../api";
import { BibleContext } from "../settings";
import { AskTheo, Dictionaries, MapView, Meanings, NameSearch, PageSection, VerseListView, namedIn, EventsSection } from "./NamePage";

/** "Location certain, at Tell Balata." */
export function whereText(p: Pick<PlacePage, "lon" | "site" | "name" | "kind" | "certainty">): string {
  if (p.lon === null) return "No agreed location.";
  const site = p.site && p.site !== p.name ? `, at ${p.site}` : "";
  if (p.kind === "region") return `Shown at one point in the region${site}; maps don't draw its borders.`;
  return `Location ${p.certainty}${site}.`;
}

export default function PlaceView({
  id,
  onOpen,
  onTitle,
  onAsk,
  busy,
}: {
  id: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
  onAsk: (question: string) => void;
  busy: boolean;
}) {
  const version = useContext(BibleContext);
  const [page, setPage] = useState<PlacePage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!id) return;
    let live = true;
    setPage(null);
    setError(null);
    onTitle("");
    getPlacePage(id, version)
      .then((p) => {
        if (!live) return;
        setPage(p);
        onTitle(p.name);
        body.current?.scrollTo(0, 0);
      })
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, version]);

  const p = page;
  return (
    <div className="panel-body name-page" ref={body}>
      <nav className="name-nav">
        <NameSearch onOpen={onOpen} />
      </nav>
      {error && <p className="error">{error}</p>}
      {!p && !error && <p className="muted">Loading…</p>}
      {p && (
        <>
          <header className="name-head">
            <h3>
              {p.name} <span className="muted small">({p.kind})</span>
            </h3>
            <p className="small">{whereText(p)}</p>
            {p.alternatives.length > 0 && (
              <p className="small muted">
                Also proposed: {p.alternatives.map((a) => `${a.site} (${a.certainty})`).join("; ")}.
              </p>
            )}
            <p className="small muted">{namedIn(p.verse_list)}</p>
            <Meanings meanings={p.meanings} />
          </header>

          {p.lon !== null && (
            <Suspense fallback={<p className="muted small">Loading the map…</p>}>
              <MapView source={`title: ${p.name}\nplaces: ${p.id}`} compact onOpen={onOpen} />
            </Suspense>
          )}

          <Dictionaries entries={p.dictionary} onOpen={onOpen} />

          {p.people.length > 0 && (
            <PageSection title="People named here" note={`Named in the same verses as ${p.name}: not a claim that they were there.`}>
              <ul className="name-list">
                {p.people.map((x) => (
                  <li key={x.id}>
                    <button className="link-btn" onClick={() => onOpen(`person:${x.id}`)}>
                      {x.title}
                    </button>{" "}
                    <span className="muted small">
                      {x.together} verse{x.together === 1 ? "" : "s"}
                    </span>
                  </li>
                ))}
              </ul>
            </PageSection>
          )}

          {p.events.length > 0 && (
            <EventsSection events={p.events} title={`Events at ${p.name}`} onOpen={onOpen} />
          )}

          <VerseListView list={p.verse_list} onOpen={onOpen} />

          <AskTheo label={p.name} question={`What happened at ${p.name} in the Bible, and why does it matter?`} busy={busy} onAsk={onAsk} />
          <p className="muted small map-note">
            {p.credit}
            {p.people.length > 0 && `. ${p.people_credit}`}
            {p.events.length > 0 && `. ${p.events_credit}`}.
          </p>
        </>
      )}
    </div>
  );
}
