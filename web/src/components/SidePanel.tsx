import { useEffect, useRef, useState, type ReactNode } from "react";
import { getPassage, type Passage } from "../api";
import { readable } from "../passage";
import { Markdown } from "./Markdown";

/** What the side panel shows: one passage and one Bible chapter at most, each in its own
 *  section. An empty section isn't shown. Opening something fills its section and opens it;
 *  the other section collapses to its header. */
export type PanelState = {
  passage: string | null; // a node ID
  bible: string | null; // a reference, e.g. "Rom. 8:28"
  open: { passage: boolean; bible: boolean };
};

export const EMPTY_PANEL: PanelState = { passage: null, bible: null, open: { passage: false, bible: false } };

/** The panel after a link to `target` was clicked ("bible:<ref>" or a node ID). */
export function openInPanel(p: PanelState, target: string): PanelState {
  return target.startsWith("bible:")
    ? { ...p, bible: target.slice("bible:".length), open: { passage: false, bible: true } }
    : { ...p, passage: target, open: { passage: true, bible: false } };
}

type Slot = "passage" | "bible";

export function SidePanel({
  state,
  onChange,
  onOpen,
}: {
  state: PanelState;
  onChange: (s: PanelState) => void;
  onOpen: (target: string) => void;
}) {
  const [titles, setTitles] = useState<Record<Slot, string>>({ passage: "", bible: "" });
  const setTitle = (slot: Slot) => (t: string) => setTitles((x) => (x[slot] === t ? x : { ...x, [slot]: t }));
  const toggle = (slot: Slot) => onChange({ ...state, open: { ...state.open, [slot]: !state.open[slot] } });
  // Emptying a section opens the other one, so the panel never shows only a closed header.
  const clear = (slot: Slot) => {
    const other: Slot = slot === "passage" ? "bible" : "passage";
    onChange({ ...state, [slot]: null, open: { [slot]: false, [other]: Boolean(state[other]) } as PanelState["open"] });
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
      {section("passage", "Passage", <PassageView id={state.passage ?? ""} onOpen={onOpen} onTitle={setTitle("passage")} />)}
      {section(
        "bible",
        "Bible",
        <BibleView reference={state.bible ?? ""} active={state.open.bible} onTitle={setTitle("bible")} />,
      )}
    </aside>
  );
}

function PassageView({ id, onOpen, onTitle }: { id: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const [passage, setPassage] = useState<Passage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = useRef<HTMLDivElement>(null);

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
          <Markdown text={readable(passage.markdown)} onPassage={onOpen} />
        </>
      )}
    </div>
  );
}

type Chapter = {
  ref: string;
  book: string;
  chapter: number;
  version: string;
  verses: { n: number; text: string }[];
  highlight: number[];
  prev: string | null;
  next: string | null;
};

/** A Bible chapter: the verses a reference names are highlighted, and the reader can page
 *  through chapters (across books) from there. Arrow keys page while the section is open. */
function BibleView({ reference, active, onTitle }: { reference: string; active: boolean; onTitle: (t: string) => void }) {
  const [ref, setRef] = useState(reference);
  const [data, setData] = useState<Chapter | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => setRef(reference), [reference]);

  useEffect(() => {
    if (!ref) return;
    let live = true;
    setError(null);
    setLoading(true);
    fetch(`/api/bible?ref=${encodeURIComponent(ref)}&version=kjv`)
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? r.statusText);
        return r.json();
      })
      .then((d: Chapter) => {
        if (!live) return;
        setData(d);
        onTitle(`${d.book} ${d.chapter} · ${d.version.toUpperCase()}`);
      })
      .catch((e) => live && setError(String(e.message ?? e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ref]);

  // Show the highlighted verses (or the top of a chapter reached by paging).
  useEffect(() => {
    if (!data || !body.current || !active) return;
    const first = body.current.querySelector(".verse.hl");
    if (first) first.scrollIntoView({ block: "center" });
    else body.current.scrollTop = 0;
  }, [data, active]);

  useEffect(() => {
    if (!active) return;
    const onKey = (e: KeyboardEvent) => {
      // Page only from a loaded chapter, so quick repeated presses each move one chapter.
      if (!data || loading || (e.target as HTMLElement).closest("input, textarea, select")) return;
      if (e.key === "ArrowLeft" && data.prev) setRef(data.prev);
      if (e.key === "ArrowRight" && data.next) setRef(data.next);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [data, loading, active]);

  const nav = data && (
    <div className="bible-nav">
      <button className="btn" disabled={!data.prev || loading} onClick={() => data.prev && setRef(data.prev)}>
        ‹ {data.prev ?? "Start"}
      </button>
      <button className="btn" disabled={!data.next || loading} onClick={() => data.next && setRef(data.next)}>
        {data.next ?? "End"} ›
      </button>
    </div>
  );

  return (
    <div className="panel-body bible" ref={body}>
      {error && <p className="error">{error}</p>}
      {!data && !error && <p className="muted">Loading…</p>}
      {data && (
        <>
          {nav}
          <h3 className="bible-title">
            {data.book} {data.chapter}
          </h3>
          <div className="verses">
            {data.verses.map((v) => (
              <p key={v.n} className={`verse ${data.highlight.includes(v.n) ? "hl" : ""}`}>
                <sup className="vnum">{v.n}</sup> {v.text}
              </p>
            ))}
          </div>
          {nav}
        </>
      )}
    </div>
  );
}
