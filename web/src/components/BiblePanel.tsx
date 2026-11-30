import { useEffect, useRef, useState } from "react";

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

/** A Bible chapter in the side panel: the verses a reference names are highlighted, and the
 *  reader can page through chapters (across books) from there. */
export function BiblePanel({ reference, onClose }: { reference: string; onClose: () => void }) {
  const [ref, setRef] = useState(reference);
  const [data, setData] = useState<Chapter | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => setRef(reference), [reference]);

  useEffect(() => {
    let live = true;
    setError(null);
    setLoading(true);
    fetch(`/api/bible?ref=${encodeURIComponent(ref)}&version=kjv`)
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? r.statusText);
        return r.json();
      })
      .then((d: Chapter) => live && setData(d))
      .catch((e) => live && setError(String(e.message ?? e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [ref]);

  // Show the highlighted verses (or the top of a chapter reached by paging).
  useEffect(() => {
    if (!data || !body.current) return;
    const first = body.current.querySelector(".verse.hl");
    if (first) first.scrollIntoView({ block: "center" });
    else body.current.scrollTop = 0;
  }, [data]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      // Page only from a loaded chapter, so quick repeated presses each move one chapter.
      if (!data || loading || (e.target as HTMLElement).closest("input, textarea, select")) return;
      if (e.key === "ArrowLeft" && data.prev) setRef(data.prev);
      if (e.key === "ArrowRight" && data.next) setRef(data.next);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, data, loading]);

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
    <aside className="panel" aria-label="Bible">
      <div className="panel-head">
        <div className="crumbs">
          <span className="crumb current">
            {data ? `${data.book} ${data.chapter}` : ref}
          </span>
          {data && <span className="muted"> · {data.version.toUpperCase()}</span>}
        </div>
        <button className="icon-btn" onClick={onClose} aria-label="Close Bible">
          ✕
        </button>
      </div>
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
                <p key={v.n} className={`verse ${data.highlight.includes(v.n) ? "hl" : ""}`} id={`v${v.n}`}>
                  <sup className="vnum">{v.n}</sup> {v.text}
                </p>
              ))}
            </div>
            {nav}
          </>
        )}
      </div>
    </aside>
  );
}
