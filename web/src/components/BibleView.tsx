// The Bible reader in the side panel: a chapter with the referenced verses highlighted, paging
// across books, and what the library has on the passage (commentaries and sermons, and for verses
// their cross-references).
import { useContext, useEffect, useRef, useState } from "react";
import { getChapterNames, getStandards, type ChapterNames as ChapterNamesData, type StandardCiting } from "../api";
import { BIBLES, BibleContext, type Bible } from "../settings";
import { hasVerses } from "../crossrefs";
import { CrossRefs } from "./CrossRefs";

export type Chapter = {
  ref: string;
  book: string;
  chapter: number;
  version: string;
  verses: { n: number; text: string }[];
  omitted?: { n: number; kjv: string }[]; // verses this Bible leaves out, with the KJV text
  highlight: number[];
  prev: string | null;
  next: string | null;
};

type OnPassage = { id: string; kind: "commentary" | "sermon"; author: string; work: string; span: string; cite: string; words: number };

const STANDARDS_SHOWN = 8; // more than this: the Westminster Standards, and "N more"

/** A proof text's clause, cut to a line. */
export const shortClause = (clause: string, max = 90) => {
  const c = clause.replace(/^…\s*/, "");
  return c.length <= max ? c : c.slice(0, max).replace(/\s+\S*$/, "") + "…";
};

/** The standards giving a verse of the passage as a proof text, each with the words the footnote
 *  is attached to; ▸ opens the section with that paragraph marked. */
export function InTheStandards({ items, onOpen }: { items: StandardCiting[]; onOpen: (t: string) => void }) {
  const [all, setAll] = useState(false);
  if (!items.length) return null;
  const westminster = items.filter((i) => i.group === "Westminster Standards");
  const shown = all || items.length <= STANDARDS_SHOWN ? items : westminster.length ? westminster : items.slice(0, STANDARDS_SHOWN);
  const at = (i: StandardCiting) => `${i.id}?${new URLSearchParams({ at: i.clause.replace(/^…\s*/, "") })}`;
  return (
    <>
      <div className="on-passage-kind">In the standards</div>
      <ul className="in-standards">
        {shown.map((i) => (
          <li key={i.id}>
            <button className="link-btn" onClick={() => onOpen(at(i))} title={`${i.cite}, on ${i.span}`}>
              <strong>{i.cite}</strong>
            </button>
            {i.clause && <span className="muted">: “{shortClause(i.clause)}”</span>}{" "}
            <button className="link-btn" onClick={() => onOpen(at(i))} aria-label={`Open ${i.cite}`}>
              ▸
            </button>
          </li>
        ))}
      </ul>
      {shown.length < items.length && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          and {items.length - shown.length} more
        </button>
      )}
    </>
  );
}

/** What the library has on the shown passage (the highlighted verses, or else the chapter), and
 *  for verses, their cross-references (quoted in `version`, else the reader's Bible). */
export function OnThisPassage({ passage, version, onOpen }: { passage: string; version?: string; onOpen: (t: string) => void }) {
  const [items, setItems] = useState<OnPassage[] | null>(null);
  const [standards, setStandards] = useState<StandardCiting[]>([]);
  const [all, setAll] = useState(false);
  useEffect(() => {
    let live = true;
    setItems(null);
    setStandards([]);
    setAll(false);
    fetch(`/api/commentary?ref=${encodeURIComponent(passage)}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((d: OnPassage[]) => live && setItems(d))
      .catch(() => live && setItems([]));
    getStandards(passage)
      .then((d) => live && setStandards(d))
      .catch(() => live && setStandards([]));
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
      <InTheStandards key={passage} items={standards} onOpen={onOpen} />
      {items.length === 0 && <p className="muted small">No commentary or sermon in the library is on this passage yet.</p>}
      {comm.length > 0 && (
        <>
          <div className="on-passage-kind">Commentary</div>
          <ul>{comm.map(row)}</ul>
          {/* nothing is written until it's clicked; then it's kept for everyone */}
          <button className="link-btn small ai-summary-link" onClick={() => onOpen(`summary:${chapterOf(passage)}`)}>
            AI summary of the commentaries on {chapterOf(passage)}
          </button>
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
      {hasVerses(passage) && <CrossRefs passage={passage} version={version} onOpen={onOpen} />}
    </div>
  );
}

/** Everyone and everywhere a chapter names, each opening their page in the side panel. */
export function ChapterNames({ passage, onOpen }: { passage: string; onOpen: (t: string) => void }) {
  const [names, setNames] = useState<ChapterNamesData | null>(null);
  useEffect(() => {
    let live = true;
    setNames(null);
    getChapterNames(passage)
      .then((d) => live && setNames(d))
      .catch(() => live && setNames({ people: [], places: [], credits: [] }));
    return () => {
      live = false;
    };
  }, [passage]);
  if (!names) return null;
  const none = !names.people.length && !names.places.length;
  return (
    <div className="on-passage chapter-names">
      <div className="on-passage-head">People and places in {passage}</div>
      {none && <p className="muted small">{passage} names no one and nowhere.</p>}
      {names.people.length > 0 && (
        <>
          <div className="on-passage-kind">People</div>
          <p className="names-row">
            {names.people.map((p, i) => (
              <span key={p.id}>
                {i > 0 && " · "}
                <button className="link-btn" onClick={() => onOpen(`person:${p.id}`)}>
                  {p.title}
                </button>
              </span>
            ))}
          </p>
        </>
      )}
      {names.places.length > 0 && (
        <>
          <div className="on-passage-kind">Places</div>
          <p className="names-row">
            {names.places.map((p, i) => (
              <span key={p.id}>
                {i > 0 && " · "}
                <button className="link-btn" onClick={() => onOpen(`place:${p.id}`)}>
                  {p.name}
                </button>
              </span>
            ))}
          </p>
        </>
      )}
      {!none && <p className="muted small">{names.credits.join(". ")}.</p>}
    </div>
  );
}

/** "Isaiah 53:4–6" -> "Isaiah 53": summaries are of whole chapters. */
export const chapterOf = (passage: string) => passage.replace(/:.*$/, "");

/** A chapter's verses in order, with any this Bible leaves out shown from the KJV (omitted). */
export function versesOf(data: Chapter): { n: number; text: string; omitted: boolean }[] {
  return [
    ...data.verses.map((v) => ({ n: v.n, text: v.text, omitted: false })),
    ...(data.omitted ?? []).map((v) => ({ n: v.n, text: v.kjv, omitted: true })),
  ].sort((a, b) => a.n - b.n);
}

/** A Bible chapter: the verses a reference names are highlighted, and the reader can page
 *  through chapters (across books) from there. Arrow keys page while the section is open. */
export function BibleView({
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
  const preferred = useContext(BibleContext);
  const [version, setVersion] = useState<Bible>(preferred);
  useEffect(() => setVersion(preferred), [preferred]);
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
    fetch(`/api/bible?ref=${encodeURIComponent(ref)}&version=${version}`)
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
  }, [ref, version]);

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

  const label = (b: Bible) => b.toUpperCase();
  const verses = data ? versesOf(data) : [];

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
            <span className="bible-versions" role="group" aria-label="Bible">
              {BIBLES.map((b) => (
                <button
                  key={b.id}
                  className={`link-btn small ${version === b.id ? "active" : ""}`}
                  aria-pressed={version === b.id}
                  title={b.label}
                  onClick={() => setVersion(b.id)}
                >
                  {label(b.id)}
                </button>
              ))}
            </span>
          </h3>
          <button
            className="link-btn small open-reader"
            onClick={() =>
              onOpen(`read:${data.book} ${data.chapter}${data.highlight.length ? `:${data.highlight[0]}` : ""}`)
            }
          >
            Open in the reader ›
          </button>
          <OnThisPassage
            passage={
              data.highlight.length
                ? `${data.book} ${data.chapter}:${data.highlight[0]}${data.highlight.length > 1 ? `–${data.highlight[data.highlight.length - 1]}` : ""}`
                : `${data.book} ${data.chapter}`
            }
            version={version}
            onOpen={onOpen}
          />
          <div className="verses">
            {verses.map((v) => (
              <p key={v.n} className={`verse ${data.highlight.includes(v.n) ? "hl" : ""} ${v.omitted ? "omitted" : ""}`}>
                <sup className="vnum">{v.n}</sup>{" "}
                {v.omitted ? (
                  <>
                    <span className="muted small">
                      Not in the {label(version)}: the earliest manuscripts lack this verse. In the KJV:
                    </span>{" "}
                    {v.text}
                  </>
                ) : (
                  v.text
                )}
              </p>
            ))}
          </div>
          {nav}
        </>
      )}
    </div>
  );
}
