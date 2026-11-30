import { useEffect, useRef, useState, type ReactNode } from "react";
import { getPassage, type Passage } from "../api";
import { readable } from "../passage";
import { Markdown } from "./Markdown";

/** What the side panel shows, each in its own section: a passage (books, confessions), a Bible
 *  chapter, and a commentary on the Bible passage. An empty section isn't shown. Opening
 *  something fills its own section and opens it; the others collapse to their headers, except
 *  that the Bible stays open beside a commentary on it. */
type Slot = "passage" | "bible" | "commentary";

export type PanelState = Record<Slot, string | null> & { open: Record<Slot, boolean> };

export const EMPTY_PANEL: PanelState = {
  passage: null,
  bible: null,
  commentary: null,
  open: { passage: false, bible: false, commentary: false },
};

/** The panel after a link to `target` was clicked: "bible:<ref>", "commentary:<node ID>", or a
 *  node ID (a passage). */
export function openInPanel(p: PanelState, target: string): PanelState {
  if (target.startsWith("bible:"))
    return { ...p, bible: target.slice(6), open: { passage: false, bible: true, commentary: false } };
  if (target.startsWith("commentary:"))
    return { ...p, commentary: target.slice(11), open: { passage: false, bible: p.open.bible, commentary: true } };
  return { ...p, passage: target, open: { passage: true, bible: false, commentary: false } };
}

export function SidePanel({
  state,
  onChange,
  onOpen,
}: {
  state: PanelState;
  onChange: (s: PanelState) => void;
  onOpen: (target: string) => void;
}) {
  const [titles, setTitles] = useState<Record<Slot, string>>({ passage: "", bible: "", commentary: "" });
  const setTitle = (slot: Slot) => (t: string) => setTitles((x) => (x[slot] === t ? x : { ...x, [slot]: t }));
  const toggle = (slot: Slot) => onChange({ ...state, open: { ...state.open, [slot]: !state.open[slot] } });
  // Emptying a section opens another if none is open, so the panel never shows only closed headers.
  const clear = (slot: Slot) => {
    const next: PanelState = { ...state, [slot]: null, open: { ...state.open, [slot]: false } };
    const slots: Slot[] = ["commentary", "bible", "passage"];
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
      {section("passage", "Passage", <PassageView id={state.passage ?? ""} onOpen={onOpen} onTitle={setTitle("passage")} />)}
      {section(
        "bible",
        "Bible",
        <BibleView reference={state.bible ?? ""} active={state.open.bible} onTitle={setTitle("bible")} onOpen={onOpen} />,
      )}
      {section(
        "commentary",
        "Commentary",
        <PassageView id={state.commentary ?? ""} onOpen={onOpen} onTitle={setTitle("commentary")} />,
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
type OnPassage = { id: string; kind: "commentary" | "sermon"; author: string; work: string; span: string; cite: string; words: number };

/** What the library has on the shown passage (the highlighted verses, or else the chapter). */
function OnThisPassage({ passage, onOpen }: { passage: string; onOpen: (t: string) => void }) {
  const [items, setItems] = useState<OnPassage[] | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => {
    let live = true;
    setItems(null);
    setAll(false);
    fetch(`/api/commentary?ref=${encodeURIComponent(passage)}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((d: OnPassage[]) => live && setItems(d))
      .catch(() => live && setItems([]));
    return () => {
      live = false;
    };
  }, [passage]);
  if (!items) return null;
  const comm = items.filter((i) => i.kind === "commentary");
  const serm = items.filter((i) => i.kind === "sermon");
  const SHOW = 4;
  const row = (i: OnPassage) => (
    <li key={i.id}>
      <button className="link-btn" onClick={() => onOpen(`commentary:${i.id}`)} title={i.cite}>
        {i.author.replace(/^(C\. H\. |John |Matthew )/, "")}
      </button>{" "}
      <span className="muted">on {i.span}</span>
    </li>
  );
  return (
    <div className="on-passage">
      <div className="on-passage-head">On {passage}</div>
      {items.length === 0 && <p className="muted small">No commentary or sermon in the library is on this passage yet.</p>}
      {comm.length > 0 && (
        <>
          <div className="on-passage-kind">Commentary</div>
          <ul>{comm.map(row)}</ul>
        </>
      )}
      {serm.length > 0 && (
        <>
          <div className="on-passage-kind">Sermons on the text</div>
          <ul>{(all ? serm : serm.slice(0, SHOW)).map(row)}</ul>
          {!all && serm.length > SHOW && (
            <button className="link-btn small" onClick={() => setAll(true)}>
              {serm.length - SHOW} more
            </button>
          )}
        </>
      )}
    </div>
  );
}

function BibleView({
  reference,
  active,
  onTitle,
  onOpen,
}: {
  reference: string;
  active: boolean;
  onTitle: (t: string) => void;
  onOpen: (t: string) => void;
}) {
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

  // Show the highlighted verses (or the top of a chapter reached by paging). When the section
  // is resized (another section opens beside it), re-centre them, unless the reader has scrolled.
  const scrolled = useRef(false);
  useEffect(() => {
    if (!data || !body.current || !active) return;
    scrolled.current = false;
    const el = body.current;
    const show = () => {
      if (scrolled.current) return;
      const first = el.querySelector(".verse.hl");
      if (first) first.scrollIntoView({ block: "center" });
      else el.scrollTop = 0;
    };
    show();
    const mark = () => (scrolled.current = true);
    el.addEventListener("wheel", mark, { passive: true });
    el.addEventListener("touchmove", mark, { passive: true });
    el.addEventListener("keydown", mark);
    const ro = new ResizeObserver(show);
    ro.observe(el);
    return () => {
      ro.disconnect();
      el.removeEventListener("wheel", mark);
      el.removeEventListener("touchmove", mark);
      el.removeEventListener("keydown", mark);
    };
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
          <OnThisPassage
            passage={
              data.highlight.length
                ? `${data.book} ${data.chapter}:${data.highlight[0]}${data.highlight.length > 1 ? `–${data.highlight[data.highlight.length - 1]}` : ""}`
                : `${data.book} ${data.chapter}`
            }
            onOpen={onOpen}
          />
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
