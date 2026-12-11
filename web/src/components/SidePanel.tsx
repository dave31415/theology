import { lazy, Suspense, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { getPassage, type Passage } from "../api";
import { readable } from "../passage";
import { BibleView } from "./BibleView";
import { Markdown } from "./Markdown";
import { ExplainView, HistoryNoteView, SummaryView } from "./SummaryView";
import { BibleContext, type ChatPrefs } from "../settings";
import { labelKey, markUnmarked, parseTarget } from "../proofs";
import { useProofs, type FootnoteView } from "./ProofTexts";
import { HarmonyView } from "./HarmonyView";
import { comparable, compareLabel, harmonyTarget } from "../harmony";

const MapView = lazy(() => import("./MapView")); // Leaflet loads only with a map
const FamilyView = lazy(() => import("./FamilyView"));

/** What the side panel shows, each in its own section: a passage (books, confessions), a Bible
 *  chapter, and a commentary on the Bible passage. An empty section isn't shown. Opening
 *  something fills its own section and opens it; the others collapse to their headers, except
 *  that the Bible stays open beside a commentary on it, a map or a family tree. */
type Slot = "passage" | "bible" | "commentary" | "map" | "family";

export type PanelState = Record<Slot, string | null> & { open: Record<Slot, boolean> };

export const EMPTY_PANEL: PanelState = {
  passage: null,
  bible: null,
  commentary: null,
  map: null,
  family: null,
  open: { passage: false, bible: false, commentary: false, map: false, family: false },
};

/** The panel after a link to `target` was clicked: "bible:<ref>", "commentary:<node ID>",
 *  "summary:<chapter>" (the AI summary of its commentaries, in the commentary section),
 *  "history:<passage>" (the AI note on how it was read through the centuries, also there),
 *  "explain:{…}" (a quick explanation of verses, also there), "map:<block>" (a ```map block
 *  from an answer, or a passage: the places it names), "family:<block>" (a ```family block),
 *  "harmony:<node ID>[?with=…]" (a confession's section beside the others, in the passage
 *  section), or a node ID (a passage). */
export function openInPanel(p: PanelState, target: string): PanelState {
  // only `slot` open, and the Bible too if it was open and `keepBible`
  const only = (slot: Slot, keepBible = true) => ({
    ...EMPTY_PANEL.open,
    bible: keepBible && p.open.bible,
    [slot]: true,
  });
  if (target.startsWith("bible:")) return { ...p, bible: target.slice(6), open: only("bible") };
  if (target.startsWith("commentary:")) return { ...p, commentary: target.slice(11), open: only("commentary") };
  if (target.startsWith("summary:") || target.startsWith("explain:") || target.startsWith("history:"))
    return { ...p, commentary: target, open: only("commentary") };
  if (target.startsWith("map:")) return { ...p, map: target.slice(4), open: only("map") };
  if (target.startsWith("family:")) return { ...p, family: target.slice(7), open: only("family") };
  return { ...p, passage: target, open: only("passage", false) };
}

export function SidePanel({
  state,
  onChange,
  onOpen,
  prefs,
  busy,
  onAskDeep,
  resizer,
}: {
  state: PanelState;
  onChange: (s: PanelState) => void;
  onOpen: (target: string) => void;
  prefs: ChatPrefs; // for quick explanations, written for the reader
  busy: boolean;
  onAskDeep: (ref: string, question: string) => void;
  /** The drag handle on the panel's left edge (desktop only). */
  resizer?: ReactNode;
}) {
  const [titles, setTitles] = useState<Record<Slot, string>>({
    passage: "",
    bible: "",
    commentary: "",
    map: "",
    family: "",
  });
  const setTitle = (slot: Slot) => (t: string) => setTitles((x) => (x[slot] === t ? x : { ...x, [slot]: t }));
  const toggle = (slot: Slot) => onChange({ ...state, open: { ...state.open, [slot]: !state.open[slot] } });
  // Emptying a section opens another if none is open, so the panel never shows only closed headers.
  const clear = (slot: Slot) => {
    const next: PanelState = { ...state, [slot]: null, open: { ...state.open, [slot]: false } };
    const slots: Slot[] = ["family", "map", "commentary", "bible", "passage"];
    if (!slots.some((s) => next[s] && next.open[s])) {
      const reopen = slots.find((s) => next[s]);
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
        "passage",
        "Passage",
        state.passage?.startsWith("harmony:") ? (
          <HarmonyView target={state.passage} onOpen={onOpen} onTitle={setTitle("passage")} />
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
        ) : state.commentary?.startsWith("history:") ? (
          <HistoryNoteView reference={state.commentary.slice(8)} onOpen={onOpen} onTitle={setTitle("commentary")} />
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
    </aside>
  );
}

function PassageView({ id: target, onOpen, onTitle }: { id: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const { id, marker } = parseTarget(target); // "wcf.1.1#fn=1.1a": one footnote's clause marked
  const [passage, setPassage] = useState<Passage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = useRef<HTMLDivElement>(null);
  const bible = useContext(BibleContext);
  const proofs = useProofs(id, bible, Boolean(passage && /\[\^[^\]]+\]:/.test(passage.markdown)));
  const [open, setOpen] = useState<Set<string>>(new Set());
  useEffect(() => setOpen(new Set(marker ? [labelKey(marker)] : [])), [target, marker]);
  const footnotes: FootnoteView | undefined = useMemo(() => {
    if (!proofs) return undefined;
    const byKey = new Map(proofs.footnotes.map((f) => [labelKey(f.marker), f]));
    return {
      open,
      byKey,
      highlight: marker ? labelKey(marker) : null,
      onOpen,
      toggle: (k: string) =>
        setOpen((s) => {
          const n = new Set(s);
          if (n.has(k)) n.delete(k);
          else n.add(k);
          return n;
        }),
    };
  }, [proofs, open, marker, onOpen]);
  const allOpen = Boolean(proofs && proofs.footnotes.every((f) => open.has(labelKey(f.marker))));
  // the marked clause is scrolled to once the proof texts have loaded
  useEffect(() => {
    if (proofs && marker) body.current?.querySelector(".proof-clause")?.scrollIntoView({ block: "center" });
  }, [proofs, marker]);

  useEffect(() => {
    if (!id) return;
    let live = true;
    setPassage(null);
    setError(null);
    onTitle("");
    getPassage(id)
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
  }, [id]);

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
          </p>
          {comparable(passage.id) && (
            <button className="link-btn small proofs-toggle" onClick={() => onOpen(harmonyTarget(passage.id))}>
              {compareLabel(passage.id)} ›
            </button>
          )}
          {proofs && (
            <button
              className="link-btn small proofs-toggle"
              aria-pressed={allOpen}
              onClick={() => setOpen(allOpen ? new Set() : new Set(proofs.footnotes.map((f) => labelKey(f.marker))))}
            >
              {allOpen ? "Hide the proof texts" : "Show all proof texts"}
            </button>
          )}
          <Markdown
            text={proofs ? markUnmarked(readable(passage.markdown)) : readable(passage.markdown)}
            onPassage={onOpen}
            footnotes={footnotes}
          />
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
