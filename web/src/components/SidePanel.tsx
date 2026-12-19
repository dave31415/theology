import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { getPassage, type HarmonyOption, type Passage } from "../api";
import { readable } from "../passage";
import { parseTarget, plainWords } from "../librarySearch";
import { WorkSearch } from "./LibrarySearch";
import { BibleView } from "./BibleView";
import { ProofTexts } from "./ProofTexts";
import { ExplainView, SummaryView } from "./SummaryView";
import PersonView from "./PersonView";
import PlaceView from "./PlaceView";
import { TermView } from "./GlossaryView";
import { IntroView } from "./BookIntro";
import type { ChatPrefs } from "../settings";
import { CrossRefsView } from "./CrossRefs";
import { JournalPanel } from "./JournalEditor";

const MapView = lazy(() => import("./MapView")); // Leaflet loads only with a map
const FamilyView = lazy(() => import("./FamilyView"));
const TimelineView = lazy(() => import("./TimelineView"));
const HarmonyView = lazy(() => import("./HarmonyView"));

/** What the side panel shows, each in its own section: a passage (books, confessions), a Bible
 *  chapter, a commentary on the Bible passage, a map, a family tree, a timeline, a person's or a
 *  place's page, a glossary term, and the reader's own journal. An empty section isn't shown. Opening something fills its
 *  own section and opens it; the others collapse to their headers, except that the Bible stays
 *  open beside a commentary on it, a map, a family tree, a timeline or a page. */
type Slot = "passage" | "bible" | "commentary" | "map" | "family" | "timeline" | "person" | "place" | "glossary" | "journal";

export type PanelState = Record<Slot, string | null> & { open: Record<Slot, boolean> };

export const EMPTY_PANEL: PanelState = {
  passage: null,
  bible: null,
  commentary: null,
  map: null,
  family: null,
  timeline: null,
  person: null,
  place: null,
  glossary: null,
  journal: null,
  open: { passage: false, bible: false, commentary: false, map: false, family: false, timeline: false, person: false, place: false, glossary: false, journal: false },
};

/** Whether the panel has anything to show. */
export const panelHasContent = (p: PanelState) => SLOTS.some((s) => p[s]);
const SLOTS: Slot[] = ["journal", "glossary", "person", "place", "timeline", "family", "map", "commentary", "bible", "passage"];

/** The panel after a link to `target` was clicked: "bible:<ref>", "commentary:<node ID>",
 *  "summary:<chapter>" (the AI summary of its commentaries, in the commentary section),
 *  "explain:{…}" (a quick explanation of verses, also there), "intro:<book>" (a book's
 *  introduction, also there), "xrefs:<ref>" (the verses' cross-references, also there), "map:<block>" (a ```map block
 *  from an answer, or a passage: the places it names), "family:<block>" (a ```family block),
 *  "timeline:<block>" (a ```timeline block, or a passage: the events it covers),
 *  "journal:<entry>" (the reader's own entry, to read or change; "journal:at:<key>", those on a verse),
 *  "person:<id>" and "place:<id>" (their pages), "term:<id>" (a glossary term), "harmony:<node>" (a
 *  comparison of the confessions, in the passage section), or a node ID (a passage). */
export function openInPanel(p: PanelState, target: string): PanelState {
  // only `slot` open, and the Bible too if it was open and `keepBible`
  const only = (slot: Slot, keepBible = true) => ({
    ...EMPTY_PANEL.open,
    bible: keepBible && p.open.bible,
    [slot]: true,
  });
  if (target.startsWith("bible:")) return { ...p, bible: target.slice(6), open: only("bible") };
  if (target.startsWith("commentary:")) return { ...p, commentary: target.slice(11), open: only("commentary") };
  if (target.startsWith("summary:") || target.startsWith("explain:") || target.startsWith("intro:")
      || target.startsWith("xrefs:"))
    return { ...p, commentary: target, open: only("commentary") };
  if (target.startsWith("map:")) return { ...p, map: target.slice(4), open: only("map") };
  if (target.startsWith("family:")) return { ...p, family: target.slice(7), open: only("family") };
  if (target.startsWith("timeline:")) return { ...p, timeline: target.slice(9), open: only("timeline") };
  if (target.startsWith("person:")) return { ...p, person: target.slice(7), open: only("person") };
  if (target.startsWith("place:")) return { ...p, place: target.slice(6), open: only("place") };
  if (target.startsWith("journal:")) return { ...p, journal: target.slice(8), open: only("journal") };
  if (target.startsWith("term:")) return { ...p, glossary: target.slice(5), open: only("glossary") };
  return { ...p, passage: target, open: only("passage", false) };
}

export function SidePanel({
  state,
  onChange,
  onOpen,
  prefs,
  busy,
  onAskDeep,
  onAsk,
  resizer,
}: {
  state: PanelState;
  onChange: (s: PanelState) => void;
  onOpen: (target: string) => void;
  prefs: ChatPrefs; // for quick explanations, written for the reader
  busy: boolean;
  onAskDeep: (ref: string, question: string) => void;
  /** Ask Theo a question in the chat (a person's or place's page, a glossary term's "Ask Theo about this"). */
  onAsk: (question: string) => void;
  /** The drag handle on the panel's left edge (desktop only). */
  resizer?: ReactNode;
}) {
  const [titles, setTitles] = useState<Record<Slot, string>>({
    passage: "",
    bible: "",
    commentary: "",
    map: "",
    family: "",
    timeline: "",
    person: "",
    place: "",
    glossary: "",
    journal: "",
  });
  const setTitle = (slot: Slot) => (t: string) => setTitles((x) => (x[slot] === t ? x : { ...x, [slot]: t }));
  const toggle = (slot: Slot) => onChange({ ...state, open: { ...state.open, [slot]: !state.open[slot] } });
  // Emptying a section opens another if none is open, so the panel never shows only closed headers.
  const clear = (slot: Slot) => {
    const next: PanelState = { ...state, [slot]: null, open: { ...state.open, [slot]: false } };
    if (!SLOTS.some((s) => next[s] && next.open[s])) {
      const reopen = SLOTS.find((s) => next[s]);
      if (reopen) next.open = { ...next.open, [reopen]: true };
    }
    onChange(next);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onChange(EMPTY_PANEL);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onChange]);

  const section = (slot: Slot, label: string, body: ReactNode) =>
    state[slot] && (
      <section className={`psection ${state.open[slot] ? "open" : ""}`} aria-label={label}>
        <div className="psection-head">
          <button className="psection-toggle" onClick={() => toggle(slot)} aria-expanded={state.open[slot]}>
            <span className="chev" aria-hidden="true">▸</span>
            <span className="psection-label">{label}</span>
            <span className="psection-title">{titles[slot]}</span>
          </button>
          <button className="icon-btn" onClick={() => clear(slot)} aria-label={`Close ${label.toLowerCase()}`}>
            ✕
          </button>
        </div>
        {/* Kept mounted while collapsed, so it keeps its chapter and scroll position. */}
        <div className="psection-body" hidden={!state.open[slot]}>
          {body}
        </div>
      </section>
    );

  return (
    <aside className="panel" aria-label="Sources">
      {resizer}
      {section(
        "journal",
        "My journal",
        <JournalPanel target={state.journal ?? ""} onOpen={onOpen} onTitle={setTitle("journal")} onClose={() => clear("journal")} />,
      )}
      {section(
        "glossary",
        "Glossary",
        <TermView id={state.glossary ?? ""} onOpen={onOpen} onTitle={setTitle("glossary")} onAsk={onAsk} busy={busy} />,
      )}
      {section(
        "passage",
        "Passage",
        state.passage?.startsWith("harmony:") ? (
          <Suspense fallback={<p className="muted panel-body">Loading…</p>}>
            <HarmonyView target={state.passage} onOpen={onOpen} onTitle={setTitle("passage")} />
          </Suspense>
        ) : (
          <PassageView id={state.passage ?? ""} onOpen={onOpen} onTitle={setTitle("passage")} />
        ),
      )}
      {section(
        "bible",
        "Bible",
        <BibleView reference={state.bible ?? ""} active={state.open.bible} onTitle={setTitle("bible")} onOpen={onOpen} />,
      )}
      {section(
        "commentary",
        "Commentary",
        state.commentary?.startsWith("explain:") ? (
          <ExplainView
            target={state.commentary}
            prefs={prefs}
            busy={busy}
            onOpen={onOpen}
            onTitle={setTitle("commentary")}
            onAskDeep={onAskDeep}
          />
        ) : state.commentary?.startsWith("intro:") ? (
          <IntroView book={state.commentary.slice(6)} onOpen={onOpen} onTitle={setTitle("commentary")} />
        ) : state.commentary?.startsWith("xrefs:") ? (
          <CrossRefsView target={state.commentary} onOpen={onOpen} onTitle={setTitle("commentary")} />
        ) : state.commentary?.startsWith("summary:") ? (
          <SummaryView reference={state.commentary.slice(8)} onOpen={onOpen} onTitle={setTitle("commentary")} />
        ) : (
          <PassageView id={state.commentary ?? ""} onOpen={onOpen} onTitle={setTitle("commentary")} />
        ),
      )}
      {section(
        "map",
        "Map",
        <Suspense fallback={<p className="muted panel-body">Loading the map…</p>}>
          <MapView source={state.map ?? ""} onOpen={onOpen} onTitle={setTitle("map")} />
        </Suspense>,
      )}
      {section(
        "family",
        "Family",
        <Suspense fallback={<p className="muted panel-body">Loading the family tree…</p>}>
          <FamilyView source={state.family ?? ""} onOpen={onOpen} onTitle={setTitle("family")} />
        </Suspense>,
      )}
      {section(
        "timeline",
        "Timeline",
        <Suspense fallback={<p className="muted panel-body">Loading the timeline…</p>}>
          <TimelineView source={state.timeline ?? ""} onOpen={onOpen} onTitle={setTitle("timeline")} />
        </Suspense>,
      )}
      {section(
        "person",
        "Person",
        <PersonView id={state.person ?? ""} onOpen={onOpen} onTitle={setTitle("person")} onAsk={onAsk} busy={busy} />,
      )}
      {section(
        "place",
        "Place",
        <PlaceView id={state.place ?? ""} onOpen={onOpen} onTitle={setTitle("place")} onAsk={onAsk} busy={busy} />,
      )}
    </aside>
  );
}

/** The block of the passage holding these words (a search hit's sentence), smallest first. */
function findBlock(root: HTMLElement, words: string): HTMLElement | null {
  const want = plainWords(words);
  if (!want) return null;
  const blocks = root.querySelectorAll<HTMLElement>(".md p, .md li, .md blockquote, .md td, .md h2, .md h3, .md h4");
  for (const b of Array.from(blocks)) if (plainWords(b.textContent ?? "").includes(want)) return b;
  return null;
}

/** The Compare button on a section of the confessions: with each other text, or all of them. */
function CompareMenu({ id, options, onOpen }: { id: string; options: HarmonyOption[]; onOpen: (t: string) => void }) {
  const [open, setOpen] = useState(false);
  const go = (w: string) => {
    setOpen(false);
    onOpen(`harmony:${id}${w ? `?with=${w}` : ""}`);
  };
  return (
    <span className="compare-menu">
      <button className="chip-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
        Compare ▾
      </button>
      {open && (
        <span className="compare-options" role="menu">
          {options.map((o) => (
            <button key={o.work} role="menuitem" className="link-btn" onClick={() => go(o.work)}>
              {o.label}
            </button>
          ))}
          {options.length > 1 && (
            <button role="menuitem" className="link-btn" onClick={() => go("")}>
              All {options.length === 3 ? "three" : ""}
            </button>
          )}
        </span>
      )}
    </span>
  );
}

function PassageView({ id: target, onOpen, onTitle }: { id: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const [passage, setPassage] = useState<Passage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = useRef<HTMLDivElement>(null);
  // A search hit opens its passage where it was found: "<node>?chunk=…&at=<words>".
  const { id, chunk, at } = parseTarget(target);

  useEffect(() => {
    if (!id) return;
    let live = true;
    setPassage(null);
    setError(null);
    onTitle("");
    getPassage(id, chunk)
      .then((p) => {
        if (!live) return;
        setPassage(p);
        onTitle(p.cite);
        body.current?.scrollTo(0, 0);
      })
      .catch((e) => live && setError(String(e.message ?? e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target]);

  // Once a search hit's passage is shown: its sentence's paragraph, marked and scrolled to.
  useEffect(() => {
    const el = passage && at && body.current ? findBlock(body.current, at) : null;
    if (!el) return;
    el.classList.add("found");
    el.scrollIntoView({ block: "center" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [passage]);

  const isWork = passage && passage.path.length === 1 && passage.path[0].id === passage.id;
  return (
    <div className="panel-body" ref={body}>
      {error && <p className="error">{error}</p>}
      {!passage && !error && <p className="muted">Loading…</p>}
      {passage && (
        <>
          <nav className="crumbs" aria-label="Where this passage sits">
            {passage.path.map((p, i) => (
              <span key={p.id}>
                {i > 0 && <span className="sep"> › </span>}
                {i < passage.path.length - 1 ? (
                  <button className="crumb" onClick={() => onOpen(p.id)}>
                    {p.heading}
                  </button>
                ) : (
                  <span className="crumb current">{p.heading}</span>
                )}
              </span>
            ))}
          </nav>
          <p className="cite">
            Cite as <strong>{passage.cite}</strong>
            {passage.compare && passage.compare.length > 0 && <CompareMenu id={passage.id} options={passage.compare} onOpen={onOpen} />}
          </p>
          {isWork && <WorkSearch key={passage.id} work={passage.id} onOpen={onOpen} />}
          <ProofTexts id={passage.id} markdown={readable(passage.markdown)} onOpen={onOpen} />
          {(passage.prev || passage.next) && (
            <nav className="passage-nav" aria-label="Previous and next">
              {passage.prev ? (
                <button className="link-btn" onClick={() => onOpen(passage.prev!.id)} title={passage.prev.heading}>
                  ‹ {passage.prev.heading}
                </button>
              ) : (
                <span />
              )}
              {passage.path.length > 1 && (
                <button className="link-btn" onClick={() => onOpen(passage.path[passage.path.length - 2].id)}>
                  Contents
                </button>
              )}
              {passage.next ? (
                <button className="link-btn" onClick={() => onOpen(passage.next!.id)} title={passage.next.heading}>
                  {passage.next.heading} ›
                </button>
              ) : (
                <span />
              )}
            </nav>
          )}
        </>
      )}
    </div>
  );
}
