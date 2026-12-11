// A person's page in the side panel ("person:<id>"): who they were, Hitchcock's meaning of the
// name, the Bible dictionaries' entries, their family (a small FamilyView), the places named in
// the same verses (a small MapView), every verse naming them and Ask Theo. All from the index
// (st.index.people.page): no model calls. The people are Theographic's; the places OpenBible.info's.
import { Suspense, useContext, useEffect, useRef, useState } from "react";
import { errorText, getPersonPage, type PersonPage } from "../api";
import { BibleContext } from "../settings";
import { AskTheo, Dictionaries, FamilyView, MapView, Meanings, NameSearch, PageSection, VerseListView, namedIn, EventsSection } from "./NamePage";

const pronouns = (gender: string) =>
  gender === "Female" ? { him: "her", he: "she was" } : gender === "Male" ? { him: "him", he: "he was" } : { him: "them", he: "they were" };

export function askAbout(p: PersonPage): string {
  return p.divine ? `What does the Bible teach about ${p.title}?` : `Who was ${p.title} in the Bible?`;
}

export default function PersonView({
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
  const [page, setPage] = useState<PersonPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!id) return;
    let live = true;
    setPage(null);
    setError(null);
    onTitle("");
    getPersonPage(id, version)
      .then((p) => {
        if (!live) return;
        setPage(p);
        onTitle(p.title);
        body.current?.scrollTo(0, 0);
      })
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, version]);

  const p = page;
  const { him, he } = pronouns(p?.gender ?? "");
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
            <h3>{p.title}</h3>
            {p.aka.length > 0 && (
              <p className="small">
                <span className="muted">Also called</span> {p.aka.slice(0, 10).join(", ")}
              </p>
            )}
            <p className="small muted">{namedIn(p.verse_list)}</p>
            <Meanings meanings={p.meanings} />
          </header>

          <Dictionaries
            entries={p.dictionary}
            onOpen={onOpen}
            note={
              p.namesakes > 0
                ? `${p.namesakes} other${p.namesakes === 1 ? " person is" : "s are"} called ${p.name}: an entry may be about ${p.namesakes === 1 ? "the other" : "one of them"}.`
                : undefined
            }
          />

          {p.family && (
            <PageSection title="Family">
              <Suspense fallback={<p className="muted small">Loading the family tree…</p>}>
                <FamilyView source={`title: ${p.title}'s family\nroot: ${p.id}`} compact onOpen={onOpen} />
              </Suspense>
            </PageSection>
          )}

          {p.places.length > 0 && (
            <PageSection title={`Places named alongside ${him}`} note={`Named in the same verses as ${p.title}: not a claim that ${he} there.`}>
              <Suspense fallback={<p className="muted small">Loading the map…</p>}>
                <MapView
                  source={`title: Places named alongside ${p.title}\nplaces: ${p.places.map((x) => x.id).join(", ")}`}
                  compact
                  onOpen={onOpen}
                />
              </Suspense>
              <ul className="name-list">
                {p.places.map((x) => (
                  <li key={x.id}>
                    <button className="link-btn" onClick={() => onOpen(`place:${x.id}`)}>
                      {x.name}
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
            <EventsSection events={p.events} title={`Events in ${p.title}'s life`} onOpen={onOpen} />
          )}

          {p.verse_list.listed ? (
            <VerseListView list={p.verse_list} onOpen={onOpen} />
          ) : (
            <PageSection title="Verses">
              <p className="small muted">
                Named in {p.verse_list.count.toLocaleString()} verses: too many to list here. The dictionary entries above, or a
                question to Theo, are a better way in.
              </p>
            </PageSection>
          )}

          <AskTheo label={p.title} question={askAbout(p)} busy={busy} onAsk={onAsk} />
          <p className="muted small map-note">
            {p.credit}
            {p.places.length > 0 && `. ${p.places_credit}`}
            {p.events.length > 0 && `. ${p.events_credit}`}.
          </p>
        </>
      )}
    </div>
  );
}
