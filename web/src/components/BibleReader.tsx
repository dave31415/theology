// The full-page Bible reader: free scrolling through the whole Bible (chapters are fetched as the
// reader nears either end), a book › chapter › verse picker and a box for typing a reference, and
// verses that can be selected to ask Theo about them. It stays mounted while the reader is
// elsewhere, and remembers its place per browser (reading.ts), so closing it loses nothing.
import { useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { BIBLES, BibleContext, type Bible } from "../settings";
import { useMe } from "./Auth";
import { ChapterNames, OnThisPassage, versesOf, type Chapter } from "./BibleView";
import { explainTarget } from "./SummaryView";
import { BookIntro } from "./BookIntro";
import { chapterKey, journal, marksOf, passagesOf, useJournal, type Passage } from "../journal";
import {
  BOOK_GROUPS,
  formatPicked,
  loadPlace,
  savePlace,
  verseKey,
  type OutlineBook,
  type Picked,
} from "../reading";

const KEEP = 12; // chapters kept on the page; the farthest are dropped as more load
const MARGIN = 1500; // the next chapter loads when the reader is this close (px) to either end

async function fetchChapter(ref: string, version: Bible): Promise<Chapter> {
  const r = await fetch(`/api/bible?ref=${encodeURIComponent(ref)}&version=${version}`);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? r.statusText);
  return r.json();
}

/** The chapters with a recorded reading ("John 3"), who reads them and from which Bible. */
type Recordings = { reader: string; version: string; chapters: Set<string> };
/** A verse (verseKey) and how far its top is below the top of the page, to keep it in place. */
type Anchor = { key: string; offset: number };
type Where = { book: string; ch: number; v: number };
/** A typed entry the reader corrected or found from a description, and what it went to. */
type Meant = { ref: string; typed: string; how: "corrected" | "described" };

export function BibleReader({
  active,
  target,
  onOpen,
}: {
  active: boolean;
  target: { ref: string; n: number } | null; // a passage to show, opened from elsewhere (n: each request)
  onOpen: (t: string) => void; // also Ask Theo: a quick explanation in the side panel
}) {
  const preferred = useContext(BibleContext);
  const me = useMe();
  const saved = useRef(loadPlace(me.username));
  // Each visit opens in the Bible chosen in Settings; the KJV/BSB switch lasts until a reload.
  const [version, setVersion] = useState<Bible>(preferred);
  const versionRef = useRef(version);
  const [outline, setOutline] = useState<OutlineBook[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const chaptersRef = useRef(chapters);
  chaptersRef.current = chapters;
  const [error, setError] = useState<string | null>(null);
  const [where, setWhere] = useState<Where | null>(null);
  const [picker, setPicker] = useState(false);
  const asked = useRef(0);
  const [picked, setPicked] = useState<Record<string, Picked>>({});
  const [notes, setNotes] = useState<Set<string>>(new Set()); // chapters showing their commentary list
  const [recorded, setRecorded] = useState<Recordings | null>(null); // the chapters that can be heard
  const [playing, setPlaying] = useState<string | null>(null); // the chapter whose player is open
  const [names, setNames] = useState<Set<string>>(new Set()); // chapters showing their people and places
  const flip = (set: (f: (s: Set<string>) => Set<string>) => void, ck: string) =>
    set((s) => {
      const t = new Set(s);
      if (t.has(ck)) t.delete(ck);
      else t.add(ck);
      return t;
    });
  const [question, setQuestion] = useState("");
  const [copied, setCopied] = useState(false);
  // What a typed entry was taken to mean, when it was corrected or found from a description
  const [note, setNote] = useState<Meant | null>(null);
  const [retype, setRetype] = useState(""); // the picker's box, filled in again by "Not it?"
  const scroller = useRef<HTMLDivElement>(null);
  const gen = useRef(0); // each jump starts a new generation; older fetches are ignored
  const loading = useRef({ prev: false, next: false });
  const anchor = useRef<Anchor | null>(null); // restored once the chapters have changed
  const jumpTo = useRef<{ key: string | null; center: boolean } | null>(null);
  const lastSeen = useRef<Anchor | null>(null); // the top of the page, for reopening

  /** The verse at the top of the page: or, when headings fill the top (a book's title, its
   *  introduction and the first chapter's heading), the first verse below them. Without one, a
   *  chapter loaded above (Luke 24 above John 1) would push the page there. */
  const topVisible = (): Anchor | null => {
    const el = scroller.current;
    if (!el || !el.offsetParent) return null;
    const r = el.getBoundingClientRect();
    for (let y = r.top + 4; y < r.top + 240; y += 10) {
      const hit = document.elementFromPoint(r.left + r.width / 2, y)?.closest<HTMLElement>("[data-v]");
      if (hit && el.contains(hit)) return { key: hit.dataset.v!, offset: hit.getBoundingClientRect().top - r.top };
    }
    for (const v of el.querySelectorAll<HTMLElement>("[data-v]")) {
      const top = v.getBoundingClientRect().top - r.top;
      if (top >= 0) return top < r.height ? { key: v.dataset.v!, offset: top } : null;
    }
    return null;
  };
  const find = (key: string) => scroller.current?.querySelector<HTMLElement>(`[data-v="${CSS.escape(key)}"]`);
  const restore = (a: Anchor) => {
    const el = scroller.current;
    const v = find(a.key);
    if (el && v) el.scrollTop += v.getBoundingClientRect().top - el.getBoundingClientRect().top - a.offset;
  };
  const seen = () => {
    const a = topVisible();
    if (!a) return;
    lastSeen.current = a;
    const [book, ch, v] = a.key.split("|");
    setWhere((w) => (w && w.book === book && w.ch === +ch && w.v === +v ? w : { book, ch: +ch, v: +v }));
  };

  /** Show the chapter `ref` starts in, alone: "show" marks and centres the verses it names;
   *  "resume" goes to its first verse unmarked, or keeps `keep` (a verse) where it was.
   *  Returns an error message, or null. */
  const jump = async (ref: string, mode: "show" | "resume", v: Bible = versionRef.current, keep?: Anchor | null) => {
    const g = ++gen.current;
    setNote(null);
    loading.current = { prev: false, next: false };
    try {
      const d = await fetchChapter(ref, v);
      if (g !== gen.current) return null;
      const first = d.highlight[0] ?? null;
      const c = mode === "resume" ? { ...d, highlight: [] } : d;
      anchor.current = keep ?? null;
      jumpTo.current = keep
        ? null
        : {
            key: first && !(mode === "resume" && first === 1) ? verseKey(d.book, d.chapter, first) : null,
            center: mode === "show" && d.highlight.length <= 3, // a longer passage starts near the top
          };
      setChapters([c]);
      setError(null);
      return null;
    } catch (e) {
      const msg = String((e as Error).message ?? e);
      if (g === gen.current && !chaptersRef.current.length) setError(msg);
      return msg;
    }
  };

  const extend = async (end: "prev" | "next") => {
    const cs = chaptersRef.current;
    const from = end === "next" ? cs[cs.length - 1] : cs[0];
    const ref = from?.[end];
    if (!ref || loading.current[end]) return;
    loading.current[end] = true;
    const g = gen.current;
    try {
      const d = { ...(await fetchChapter(ref, versionRef.current)), highlight: [] };
      if (g !== gen.current) return;
      anchor.current = topVisible();
      setChapters((all) => {
        const edge = end === "next" ? all[all.length - 1] : all[0];
        if (!edge || edge.book !== from.book || edge.chapter !== from.chapter) return all; // moved on
        const out = end === "next" ? [...all, d] : [d, ...all];
        if (out.length <= KEEP) return out;
        return end === "next" ? out.slice(out.length - KEEP) : out.slice(0, KEEP);
      });
    } catch {
      /* the reader can scroll back to retry */
    } finally {
      if (g === gen.current) loading.current[end] = false;
    }
  };

  const check = () => {
    const el = scroller.current;
    if (!el || !el.offsetParent || !chaptersRef.current.length) return;
    if (el.scrollTop < MARGIN) extend("prev");
    if (el.scrollHeight - el.scrollTop - el.clientHeight < MARGIN) extend("next");
  };

  // After the chapters change: go where a jump asked, or keep the top verse where it was.
  useLayoutEffect(() => {
    const el = scroller.current;
    if (!el || !chapters.length) return;
    if (jumpTo.current) {
      const j = jumpTo.current;
      jumpTo.current = null;
      const v = j.key ? find(j.key) : null;
      if (v) v.scrollIntoView({ block: j.center ? "center" : "start" });
      else el.scrollTop = 0;
    } else if (anchor.current) {
      restore(anchor.current);
      anchor.current = null;
    }
    seen();
    check();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chapters]);

  // Reopened: back to the verse that was at the top.
  useLayoutEffect(() => {
    if (active && lastSeen.current) restore(lastSeen.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        seen();
        check();
      });
    };
    el.addEventListener("scroll", onScroll, { passive: true });
    // A narrower or wider page (the side panel opening, a phone turned) reflows the text: keep the
    // verse that was at the top there.
    const ro = new ResizeObserver(() => {
      if (lastSeen.current && el.offsetParent) restore(lastSeen.current);
    });
    ro.observe(el);
    return () => {
      el.removeEventListener("scroll", onScroll);
      cancelAnimationFrame(frame);
      ro.disconnect();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Open where asked, or where the reader left off (Genesis 1 the first time).
  useEffect(() => {
    if (target) jump(target.ref, "show");
    else jump(saved.current?.ref ?? "Genesis 1", "resume");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target?.n]);

  useEffect(() => {
    if (where) savePlace(me.username, { ref: `${where.book} ${where.ch}:${where.v}`, version });
  }, [where, version]);

  useEffect(() => {
    fetch("/api/bible/audio")
      .then((r) => (r.ok ? r.json() : null))
      .then((d: { reader: string; version: string; chapters: string[] } | null) =>
        d && setRecorded({ reader: d.reader, version: d.version, chapters: new Set(d.chapters) }),
      )
      .catch(() => {});
  }, []);

  useEffect(() => {
    let live = true;
    fetch(`/api/bible/outline?version=${version}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((d: OutlineBook[]) => live && setOutline(d))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [version]);

  const switchVersion = (v: Bible) => {
    if (v === versionRef.current) return;
    const keep = topVisible() ?? lastSeen.current;
    versionRef.current = v;
    setVersion(v);
    const w = where;
    jump(w ? `${w.book} ${w.ch}:${w.v}` : (saved.current?.ref ?? "Genesis 1"), "resume", v, keep);
  };
  // A new Bible preference in Settings applies here too.
  const pref = useRef(preferred);
  useEffect(() => {
    if (preferred === pref.current) return;
    pref.current = preferred;
    switchVersion(preferred);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preferred]);

  const current = where ? chapters.find((c) => c.book === where.book && c.chapter === where.ch) : undefined;

  // Left and right arrows: the start of the previous or next chapter.
  useEffect(() => {
    if (!active || picker) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select") || e.altKey || e.metaKey || e.ctrlKey) return;
      const to = e.key === "ArrowLeft" ? current?.prev : e.key === "ArrowRight" ? current?.next : null;
      if (to) jump(to, "resume");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, picker, current]);

  const ords: Record<string, number> = Object.fromEntries(outline.map((b) => [b.name, b.ord]));
  // A click selects a verse; dragging selects text to copy instead. A small wobble during a click
  // still counts as a click (it would otherwise select a digit or two and the click be lost).
  const down = useRef<{ x: number; y: number } | null>(null);
  const toggle = (e: MouseEvent, c: Chapter, n: number, text: string) => {
    const d = down.current;
    if (d && Math.hypot(e.clientX - d.x, e.clientY - d.y) > 8) return; // a drag: selecting text
    if (window.getSelection()?.toString()) window.getSelection()?.removeAllRanges();
    if (e.detail > 1) return; // the second click of a double-click: one click, not on and off
    const key = verseKey(c.book, c.chapter, n);
    setPicked((p) => {
      const q = { ...p };
      if (q[key]) delete q[key];
      else q[key] = { ord: ords[c.book] ?? 0, book: c.book, ch: c.chapter, v: n, text };
      return q;
    });
  };
  const sel = Object.values(picked).sort((a, b) => a.ord - b.ord || a.ch - b.ch || a.v - b.v);
  const selRef = formatPicked(sel);
  const label = (b: Bible) => b.toUpperCase();

  // The reader's own journal: marks beside what they have written on, and Write.
  const { written, ready } = useJournal();
  const marks = useMemo(() => marksOf(written), [written]);
  const write = (passages: Passage[]) => onOpen(`journal:${journal.begin(passages)}`);
  const noteMark = (key: string, where: string) => {
    const ids = marks.at.get(key);
    if (!ids) return null;
    const name = ids.length === 1 ? `Your journal on ${where}` : `Your journal on ${where}: ${ids.length} entries`;
    return (
      <button
        type="button"
        className="journal-mark"
        aria-label={name}
        title={name}
        onClick={(e) => {
          e.stopPropagation(); // reading the note doesn't choose the verse
          onOpen(ids.length === 1 ? `journal:${ids[0]}` : `journal:at:${key}`);
        }}
      >
        <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="M3 17.2V21h3.8L18 9.8 14.2 6 3 17.2zM20.7 7a1 1 0 0 0 0-1.4l-2.3-2.3a1 1 0 0 0-1.4 0L15.2 5.1 19 8.9 20.7 7z" />
        </svg>
      </button>
    );
  };

  const copy = () => {
    navigator.clipboard
      ?.writeText(`${sel.map((p) => p.text).join(" ")} (${selRef} ${label(version)})`)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      })
      .catch(() => {});
  };

  return (
    <section className="reader" hidden={!active} aria-label="Bible">
      <div className="reader-head">
        <button
          className="btn reader-arrow"
          disabled={!current?.prev}
          onClick={() => current?.prev && jump(current.prev, "resume")}
          aria-label={current?.prev ? `Previous chapter, ${current.prev}` : "Previous chapter"}
        >
          ‹
        </button>
        <button
          className="reader-place"
          onClick={() => {
            setRetype("");
            setPicker((p) => !p);
          }}
          aria-expanded={picker}
        >
          {where ? `${where.book} ${where.ch}` : "Choose a passage"} <span aria-hidden="true">▾</span>
        </button>
        <button
          className="btn reader-arrow"
          disabled={!current?.next}
          onClick={() => current?.next && jump(current.next, "resume")}
          aria-label={current?.next ? `Next chapter, ${current.next}` : "Next chapter"}
        >
          ›
        </button>
        <span className="bible-versions" role="group" aria-label="Bible">
          {BIBLES.map((b) => (
            <button
              key={b.id}
              className={`link-btn small ${version === b.id ? "active" : ""}`}
              aria-pressed={version === b.id}
              title={b.label}
              onClick={() => switchVersion(b.id)}
            >
              {label(b.id)}
            </button>
          ))}
        </span>
      </div>
      {picker && (
        <Picker
          outline={outline}
          where={where}
          version={version}
          initial={retype}
          onGo={async (ref, meant) => {
            const e = await jump(ref, "show");
            if (!e && meant) setNote(meant);
            return e;
          }}
          onClose={() => setPicker(false)}
          onIntro={(book) => {
            setPicker(false);
            onOpen(`intro:${book}`);
          }}
        />
      )}
      {note && (
        <div className="reader-note" role="status">
          <span>
            {note.how === "described" ? (
              <>
                Theo took “{note.typed}” to mean <strong>{note.ref}</strong>.
              </>
            ) : (
              <>
                Showing <strong>{note.ref}</strong> for “{note.typed}”.
              </>
            )}{" "}
            <button
              className="link-btn"
              onClick={() => {
                setRetype(note.typed);
                setPicker(true);
              }}
            >
              Not it?
            </button>
          </span>
          <button className="icon-btn" onClick={() => setNote(null)} aria-label="Dismiss">
            ✕
          </button>
        </div>
      )}
      <div className="reader-scroll" ref={scroller}>
        {error && <p className="error">{error}</p>}
        {!chapters.length && !error && <p className="muted">Loading…</p>}
        {chapters.length > 0 && !chapters[0].prev && <p className="reader-edge muted">The beginning of the Bible</p>}
        {chapters.map((c) => {
          const ck = `${c.book} ${c.chapter}`;
          const open = notes.has(ck);
          const named = names.has(ck);
          return (
            <article key={ck} className="reader-chapter">
              {c.chapter === 1 && (
                <>
                  <div className="reader-book">{c.book === "Psalm" ? "Psalms" : c.book}</div>
                  <BookIntro book={c.book} onOpen={onOpen} />
                </>
              )}
              <h2 className="reader-ch-title">
                {noteMark(chapterKey(c.book, c.chapter), ck)}
                {c.book} {c.chapter}
                <button className="link-btn small reader-notes" aria-expanded={open} onClick={() => flip(setNotes, ck)}>
                  {open ? "Hide commentary and sermons" : "Commentary and sermons"}
                </button>
                <button className="link-btn small reader-names" aria-expanded={named} onClick={() => flip(setNames, ck)}>
                  {named ? "Hide people and places" : "People and places"}
                </button>
                {ready && (
                  <button
                    className="link-btn small reader-names"
                    title={`Write in your journal about ${ck}`}
                    onClick={() => write([{ book: c.book, chapter: c.chapter, first: null, last: null }])}
                  >
                    Write
                  </button>
                )}
                {recorded?.chapters.has(ck) && (
                  <button
                    className="link-btn small reader-listen"
                    aria-expanded={playing === ck}
                    onClick={() => setPlaying(playing === ck ? null : ck)}
                  >
                    {playing === ck ? "Stop listening" : "Listen"}
                  </button>
                )}
              </h2>
              {playing === ck && recorded && (
                <div className="reader-audio">
                  <audio controls autoPlay src={`/api/bible/audio/${encodeURIComponent(ck)}`} />
                  <span className="muted small">
                    Read by {recorded.reader}, from the {recorded.version}
                    {label(version) !== recorded.version && `, so some words differ from the ${label(version)} shown here`}.
                  </span>
                </div>
              )}
              {open && <OnThisPassage passage={ck} onOpen={onOpen} />}
              {named && <ChapterNames passage={ck} onOpen={onOpen} />}
              <div className="verses">
                {versesOf(c).map((v) => {
                  const key = verseKey(c.book, c.chapter, v.n);
                  return (
                    <p
                      key={v.n}
                      data-v={key}
                      className={`verse ${c.highlight.includes(v.n) ? "hl" : ""} ${picked[key] ? "picked" : ""} ${v.omitted ? "omitted" : ""} ${marks.covered.has(key) ? "noted" : ""}`}
                      onPointerDown={(e) => (down.current = { x: e.clientX, y: e.clientY })}
                      onClick={(e) => toggle(e, c, v.n, v.text)}
                    >
                      {noteMark(key, `${ck}:${v.n}`)}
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
                  );
                })}
              </div>
            </article>
          );
        })}
        {chapters.length > 0 && !chapters[chapters.length - 1].next && <p className="reader-edge muted">The end of the Bible</p>}
        {chapters.length > 0 && !sel.length && <p className="reader-tip muted small">Tap verses to select them and ask Theo about them.</p>}
      </div>
      {sel.length > 0 && (
        <form
          className="reader-ask"
          onSubmit={(e) => {
            e.preventDefault();
            // a quick explanation in the side panel; the full answer is a click away there
            asked.current += 1;
            onOpen(explainTarget(selRef, question, asked.current));
            // the verses stay chosen, beside their explanation; Clear unchooses them
            setQuestion("");
          }}
        >
          <div className="reader-ask-head">
            <strong>{selRef}</strong>
            <span className="reader-ask-tools">
              {ready && (
                <button type="button" className="link-btn small" title="Write about these verses in your journal" onClick={() => write(passagesOf(sel))}>
                  Write
                </button>
              )}
              <button type="button" className="link-btn small" onClick={() => onOpen(`xrefs:${selRef}`)}>
                Cross-references
              </button>
              <button type="button" className="link-btn small" onClick={copy}>
                {copied ? "Copied" : "Copy"}
              </button>
              <button type="button" className="link-btn small" onClick={() => setPicked({})}>
                Clear
              </button>
            </span>
          </div>
          <div className="reader-ask-row">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about these verses, or leave blank to ask what they mean"
              aria-label={`Your question about ${selRef}`}
            />
            <button type="submit" className="btn primary">
              Ask Theo
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

/** Going to a passage: type a reference (misspelt, or a description of a passage, if need be:
 *  /api/bible/find), or choose a book and then a chapter (and then a verse, with "Choose a verse
 *  too"). */
function Picker({
  outline,
  where,
  version,
  initial,
  onGo,
  onClose,
  onIntro,
}: {
  outline: OutlineBook[];
  where: Where | null;
  version: Bible;
  initial: string; // the box filled in ("Not it?": what was typed before)
  onGo: (ref: string, meant?: Meant) => Promise<string | null>;
  onClose: () => void;
  onIntro: (book: string) => void; // the book's introduction, in the side panel
}) {
  const [looking, setLooking] = useState(false);
  const [book, setBook] = useState<OutlineBook | null>(null);
  const [ch, setCh] = useState<number | null>(null);
  const [typed, setTyped] = useState(initial);
  const [err, setErr] = useState<string | null>(null);
  const [verseToo, setVerseToo] = useState(false); // a chapter opens its verses instead of going there
  const typing = useRef<HTMLInputElement>(null);
  const close = useRef(onClose);
  close.current = onClose;

  useEffect(() => {
    if (initial) typing.current?.select(); // "Not it?": ready to be retyped
    else if (window.matchMedia?.("(pointer: fine)").matches) typing.current?.focus(); // no keyboard pop-up on phones
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close.current();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = async (ref: string, meant?: Meant) => {
    if (!ref.trim()) return;
    const e = await onGo(ref.trim(), meant);
    if (e) setErr(e);
    else onClose();
  };
  /** What was typed: read as a reference, mended, or found from a description. */
  const find = async (typedText: string) => {
    const q = typedText.trim();
    if (!q || looking) return;
    setLooking(true);
    setErr(null);
    try {
      const r = await fetch(`/api/bible/find?q=${encodeURIComponent(q)}&version=${version}`);
      const d = await r.json().catch(() => ({}));
      if (!r.ok) return setErr(d.detail ?? r.statusText);
      await go(d.ref, d.how === "exact" ? undefined : { ref: d.ref, typed: q, how: d.how });
    } catch (e) {
      setErr(String((e as Error).message ?? e));
    } finally {
      setLooking(false);
    }
  };
  const choose = (b: OutlineBook) => {
    if (b.verses.length === 1 && !verseToo) return go(`${b.name} 1`); // a one-chapter book: there
    setBook(b);
    setCh(b.verses.length === 1 ? 1 : null); // a one-chapter book has only verses to choose
  };
  const grid = (n: number, isCurrent: (i: number) => boolean, onPick: (i: number) => void, label: (i: number) => string) => (
    // keyed by step, so a chapter button just clicked isn't reused (still focused) as a verse button
    <div className="picker-grid numbers" key={ch === null ? "chapters" : "verses"}>
      {Array.from({ length: n }, (_, k) => k + 1).map((i) => (
        <button key={i} className={`picker-btn ${isCurrent(i) ? "current" : ""}`} onClick={() => onPick(i)} aria-label={label(i)}>
          {i}
        </button>
      ))}
    </div>
  );

  return (
    <div className="picker" role="dialog" aria-label="Go to a passage">
      <form
        className="picker-type"
        onSubmit={(e) => {
          e.preventDefault();
          find(typed);
        }}
      >
        <input
          ref={typing}
          value={typed}
          onChange={(e) => {
            setTyped(e.target.value);
            setErr(null);
          }}
          placeholder="A reference or a description: John 3:16, rom 8, the prodigal son"
          aria-label="Bible reference or description"
        />
        <button type="submit" className="btn primary" disabled={!typed.trim() || looking}>
          {looking ? "Looking…" : "Go"}
        </button>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
          ✕
        </button>
      </form>
      {err && <p className="error small">{err}</p>}
      <nav className="crumbs picker-crumbs" aria-label="Choosing">
        <button className="crumb" onClick={() => (setBook(null), setCh(null))} disabled={!book}>
          Books
        </button>
        {book && (
          <>
            <span className="sep"> › </span>
            <button className="crumb" onClick={() => setCh(null)} disabled={ch === null || book.verses.length === 1}>
              {book.name === "Psalm" ? "Psalms" : book.name}
            </button>
          </>
        )}
        {book && ch !== null && (
          <>
            <span className="sep"> › </span>
            <span className="crumb current">Chapter {ch}</span>
          </>
        )}
        <label className="picker-verse-too">
          <input type="checkbox" checked={verseToo} onChange={(e) => setVerseToo(e.target.checked)} /> Choose a verse too
        </label>
      </nav>
      {!outline.length && <p className="muted small">Loading the books…</p>}
      {!book &&
        (["ot", "nt"] as const).map((t) => (
          <div key={t} className="picker-testament">
            <h3>{t === "ot" ? "Old Testament" : "New Testament"}</h3>
            {BOOK_GROUPS.filter((g) => g.testament === t).map((g) => {
              const books = outline.filter((b) => b.ord >= g.from && b.ord <= g.to);
              return (
                books.length > 0 && (
                  <div key={g.label} className="picker-group">
                    <div className="picker-group-label">{g.label}</div>
                    <div className="picker-grid books">
                      {books.map((b) => (
                        <button key={b.ord} className={`picker-btn ${where?.book === b.name ? "current" : ""}`} onClick={() => choose(b)}>
                          {b.name === "Psalm" ? "Psalms" : b.name}
                        </button>
                      ))}
                    </div>
                  </div>
                )
              );
            })}
          </div>
        ))}
      {book && ch === null && (
        <>
          <div className="picker-group-label">
            Chapter{" "}
            <button className="link-btn small" onClick={() => onIntro(book.name)}>
              or the introduction
            </button>
          </div>
          {grid(
            book.verses.length,
            (i) => where?.book === book.name && where.ch === i,
            (i) => (verseToo ? setCh(i) : go(`${book.name} ${i}`)),
            (i) => `${book.name} ${i}`,
          )}
        </>
      )}
      {book && ch !== null && (
        <>
          <div className="picker-group-label">
            Verse{" "}
            <button className="link-btn small" onClick={() => go(`${book.name} ${ch}`)}>
              or the start of chapter {ch}
            </button>
          </div>
          {grid(
            book.verses[ch - 1] ?? 0,
            () => false,
            (v) => go(`${book.name} ${ch}:${v}`),
            (v) => `${book.name} ${ch}:${v}`,
          )}
        </>
      )}
    </div>
  );
}
