// A timeline drawn from a ```timeline block in an answer (timelineSpec.ts): small inside the
// answer (`compact`), full size in the side panel's Timeline section ("timeline:<block>").
// - a linear scale of years, BC and AD (no year 0), with periods (the judges, the divided
//   kingdom) as shaded, labelled bands behind the events;
// - each event a mark on the axis with its label in a lane above, packed so labels don't collide
//   (packLanes): the more important (weight) keep their labels as the view zooms out, the rest
//   keep only their mark. A span (a reign) is a bar; a disputed date is a hatched band from the
//   earliest proposal to the latest, with a tick for each. Biblical events are circles, church
//   history diamonds, so nothing is told by colour alone;
// - in the side panel: zoom and pan (drag, the wheel, pinch, + and −), the arrow keys to move
//   between events and Enter to open one, a search for any event, and the chosen event's details:
//   its date and how certain it is, each proposal and who holds it, its verses, people, places
//   (with a small map) and, for church history, its sources in the library.
// The events are Theographic's and Theo's own church history (st.index.events).
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { errorText, getEvent, getEvents, type EventDetail, type TimelineData, type TimelineEvent } from "../api";
import { readTarget } from "./NamePage";
import { Opener, useShared } from "./Shared";
import { fromAxis, packLanes, parseTimelineSpec, ticks, timelineTitle, toAxis, yearText } from "../timelineSpec";

const MapView = lazy(() => import("./MapView"));

const PAD = 12; // pixels left and right of the scale
const MIN_SPAN = 3; // years: the closest zoom
const MAX_SPAN = 8000;

const start = (e: TimelineEvent) => toAxis(e.lo ?? e.year!);
const finish = (e: TimelineEvent) => toAxis(Math.max(e.end_year ?? e.year!, e.hi ?? e.year!));
const labelWidth = (t: string, compact: boolean) => t.length * (compact ? 6 : 6.6) + 10;

/** The years to show at first: the block's range, else the events (or periods) with a margin. */
function fit(events: TimelineEvent[], periods: TimelineEvent[], range: [number, number] | null): [number, number] {
  if (range) return [toAxis(range[0]), toAxis(range[1])];
  const pool = events.length ? events : periods;
  if (!pool.length) return [toAxis(-1000), 0];
  let a = Math.min(...pool.map(start));
  let b = Math.max(...pool.map(finish));
  const margin = Math.max((b - a) * 0.06, 3);
  a -= margin;
  b += margin;
  return [a, b];
}

export default function TimelineView({
  source,
  compact = false,
  onOpen,
  onTitle,
}: {
  source: string; // the ```timeline block's text
  compact?: boolean; // the small timeline inside an answer
  onOpen: (t: string) => void;
  onTitle?: (t: string) => void;
}) {
  const spec = useMemo(() => parseTimelineSpec(source), [source]);
  const title = timelineTitle(spec);
  const [data, setData] = useState<TimelineData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [added, setAdded] = useState<TimelineEvent[]>([]); // found with the search
  const [view, setView] = useState<[number, number]>([toAxis(-1000), 0]);
  const [width, setWidth] = useState(600);
  const [chosen, setChosen] = useState<string | null>(null);
  const [focused, setFocused] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const openLarge = () => onOpen(`timeline:${source}`);

  useEffect(() => onTitle?.(title), [title, onTitle]);

  // the events (waiting a moment, as the block may still be arriving while the answer streams)
  const key = JSON.stringify([spec.events, spec.periods, spec.passage]);
  useEffect(() => {
    let live = true;
    setError(null);
    setChosen(null);
    setAdded([]);
    if (!spec.events.length && !spec.periods.length && !spec.passage) {
      setData({ events: [], periods: [], missing: [], chronology: "", credits: [] });
      return;
    }
    const t = setTimeout(() => {
      getEvents({ ids: spec.events, periods: spec.periods, ref: spec.passage })
        .then((d) => {
          if (!live) return;
          setData(d);
          setView(fit(d.events.filter((e) => e.year !== null), d.periods, spec.range));
        })
        .catch((e) => live && setError(errorText(e)));
    }, 250);
    return () => {
      live = false;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  // the width it is drawn at
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(240, e.contentRect.width)));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);

  const all = useMemo(() => {
    const seen = new Set<string>();
    return [...(data?.events ?? []), ...added].filter((e) => !seen.has(e.id) && !!seen.add(e.id));
  }, [data, added]);
  const dated = useMemo(() => all.filter((e) => e.year !== null).sort((a, b) => a.seq - b.seq), [all]);
  const undated = all.filter((e) => e.year === null);
  const periods = data?.periods ?? [];

  const height = compact ? 200 : 320;
  const axisY = height - 30;
  const lanes = compact ? 6 : 12;
  const laneY = (i: number) => axisY - 22 - i * 17;
  const [a, b] = view;
  const inner = width - 2 * PAD;
  const x = (axis: number) => PAD + ((axis - a) / (b - a)) * inner;

  // where a label starts: at its mark (after a point's dot), kept inside the picture at the right
  const labelX = (e: TimelineEvent) => {
    const at = e.proposals.length || e.end_year !== null ? x(start(e)) : x(toAxis(e.year!)) + 4;
    return Math.max(2, Math.min(at, width - labelWidth(e.title, compact)));
  };
  const laneOf = useMemo(
    () =>
      packLanes(
        dated
          .filter((e) => x(finish(e)) >= 0 && x(start(e)) <= width)
          .map((e) => {
            const lx = labelX(e);
            return {
              id: e.id,
              x0: Math.min(x(start(e)), lx),
              x1: Math.max(x(finish(e)), lx + labelWidth(e.title, compact)),
              width: 0,
              weight: e.weight,
              seq: e.seq,
            };
          }),
        lanes,
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [dated, a, b, width, compact],
  );

  // ---- zoom and pan ----
  const zoom = (factor: number, at = 0.5) =>
    setView(([p, q]) => {
      const span = Math.min(MAX_SPAN, Math.max(MIN_SPAN, (q - p) * factor));
      const pivot = p + (q - p) * at;
      return [pivot - span * at, pivot - span * at + span];
    });
  const centreOn = (e: TimelineEvent) =>
    setView(([p, q]) => {
      const mid = (start(e) + finish(e)) / 2;
      const span = Math.max(q - p, finish(e) - start(e) + 10);
      return [mid - span / 2, mid + span / 2];
    });
  const pointers = useRef(new Map<number, number>());
  const drag = useRef<{ x: number; view: [number, number]; dist: number } | null>(null);
  const moved = useRef(false);

  useEffect(() => {
    const el = svg.current;
    if (!el || compact) return; // inside an answer, the wheel scrolls the answer
    const onWheel = (ev: WheelEvent) => {
      ev.preventDefault();
      const r = el.getBoundingClientRect();
      zoom(Math.exp(ev.deltaY * 0.0015), Math.min(1, Math.max(0, (ev.clientX - r.left - PAD) / inner)));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [compact, inner]);

  const onDown = (ev: ReactPointerEvent<SVGSVGElement>) => {
    if (compact) return;
    pointers.current.set(ev.pointerId, ev.clientX);
    const xs = [...pointers.current.values()];
    drag.current = { x: xs.reduce((s, v) => s + v, 0) / xs.length, view, dist: xs.length > 1 ? Math.abs(xs[0] - xs[1]) : 0 };
    moved.current = false;
  };
  const onMove = (ev: ReactPointerEvent<SVGSVGElement>) => {
    if (!drag.current || !pointers.current.has(ev.pointerId)) return;
    pointers.current.set(ev.pointerId, ev.clientX);
    const xs = [...pointers.current.values()];
    const mid = xs.reduce((s, v) => s + v, 0) / xs.length;
    const [p, q] = drag.current.view;
    let span = q - p;
    if (xs.length > 1 && drag.current.dist > 0) {
      const dist = Math.abs(xs[0] - xs[1]);
      span = Math.min(MAX_SPAN, Math.max(MIN_SPAN, (span * drag.current.dist) / Math.max(dist, 1)));
    }
    const shift = ((mid - drag.current.x) / inner) * span;
    if (Math.abs(mid - drag.current.x) > 3) moved.current = true;
    if (!moved.current && xs.length < 2) return;
    ev.currentTarget.setPointerCapture?.(ev.pointerId);
    const centre = (p + q) / 2 - shift;
    setView([centre - span / 2, centre + span / 2]);
  };
  const onUp = (ev: ReactPointerEvent<SVGSVGElement>) => {
    pointers.current.delete(ev.pointerId);
    drag.current = null;
  };

  const choose = (id: string) => {
    if (moved.current) return; // the end of a drag, not a click
    if (compact) return openLarge();
    setChosen(id === chosen ? null : id);
    setFocused(id);
  };

  const onKey = (ev: React.KeyboardEvent) => {
    if (!dated.length) return;
    const i = dated.findIndex((e) => e.id === focused);
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
      ev.preventDefault();
      const next = dated[ev.key === "ArrowRight" ? Math.min(dated.length - 1, i + 1) : Math.max(0, i < 0 ? 0 : i - 1)];
      setFocused(next.id);
      if (x(start(next)) < PAD || x(start(next)) > width - PAD) centreOn(next);
    } else if ((ev.key === "Enter" || ev.key === " ") && focused) {
      ev.preventDefault();
      setChosen(focused);
    } else if (ev.key === "+" || ev.key === "=") zoom(0.7);
    else if (ev.key === "-") zoom(1 / 0.7);
  };
  const focusedEvent = dated.find((e) => e.id === focused);

  const status = (
    <>
      {error && <p className="error small">{error}</p>}
      {!data && !error && <p className="muted small">Finding the events…</p>}
      {data && all.length === 0 && periods.length === 0 && !error && <p className="muted small">No events to show.</p>}
    </>
  );

  const picture = (
    <svg
      ref={svg}
      className={`tl-svg ${compact ? "compact" : ""}`}
      width={width}
      height={height}
      role={compact ? "img" : "group"}
      aria-label={`Timeline: ${title}`}
      tabIndex={compact ? undefined : 0}
      onKeyDown={compact ? undefined : onKey}
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={onUp}
      onPointerCancel={onUp}
      onClick={compact ? openLarge : undefined}
    >
      <defs>
        <pattern id="tl-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="6" className="tl-hatch-line" />
        </pattern>
      </defs>
      {periods.map((p, i) => {
        const x0 = Math.max(0, x(toAxis(p.year!)));
        const x1 = Math.min(width, x(toAxis(p.end_year ?? p.year!)));
        if (x1 <= 0 || x0 >= width) return null;
        return (
          <g key={p.id} className={`tl-period ${i % 2 ? "alt" : ""}`}>
            <title>{`${p.title}, ${p.date}`}</title>
            <rect x={x0} y={0} width={Math.max(1, x1 - x0)} height={axisY} />
            {x1 - x0 > 40 && (
              <text x={x0 + 4} y={13} className="tl-period-label">
                {p.title.length * 6 > x1 - x0 - 8 ? p.title.slice(0, Math.max(3, Math.floor((x1 - x0 - 8) / 6) - 1)) + "…" : p.title}
              </text>
            )}
          </g>
        );
      })}
      <line x1={0} x2={width} y1={axisY} y2={axisY} className="tl-axis" />
      {ticks(a, b, width).map(([t, label]) => (
        <g key={t} className="tl-tick">
          <line x1={x(t)} x2={x(t)} y1={axisY} y2={axisY + 5} />
          <text x={x(t)} y={axisY + 18} textAnchor="middle">
            {label}
          </text>
        </g>
      ))}
      {dated.map((e) => {
        const lane = laneOf.get(e.id);
        if (lane === undefined) return null; // out of view
        const x0 = x(start(e));
        const at = x(toAxis(e.year!));
        const span = e.end_year !== null;
        const disputed = e.proposals.length > 0;
        const y = lane >= 0 ? laneY(lane) : axisY;
        const cls = `tl-event ${e.kind} ${e.id === chosen ? "chosen" : ""} ${e.id === focused ? "focused" : ""} w${e.weight}`;
        return (
          <g
            key={e.id}
            className={cls}
            onClick={(ev) => {
              ev.stopPropagation();
              choose(e.id);
            }}
          >
            <title>{`${e.title}, ${e.date}${disputed ? " (disputed)" : ""}`}</title>
            {disputed && (
              <>
                <rect x={x(toAxis(e.lo!))} y={y - 5} width={Math.max(2, x(toAxis(e.hi!)) - x(toAxis(e.lo!)))} height={10} className="tl-disputed" />
                {e.proposals.map((p) => (
                  <line key={p.year} x1={x(toAxis(p.year))} x2={x(toAxis(p.year))} y1={y - 7} y2={y + 7} className="tl-proposal" />
                ))}
              </>
            )}
            {span && !disputed && (
              <rect x={x0} y={y - 3} width={Math.max(2, x(toAxis(e.end_year!)) - x0)} height={6} rx={3} className="tl-span" />
            )}
            {lane >= 0 && !span && !disputed && <line x1={at} x2={at} y1={axisY} y2={y} className="tl-stem" />}
            {e.kind === "church" ? (
              <rect x={at - 4} y={axisY - 4} width={8} height={8} transform={`rotate(45 ${at} ${axisY})`} className="tl-mark" />
            ) : (
              <circle cx={at} cy={axisY} r={e.weight >= 3 ? 4.5 : 3.5} className="tl-mark" />
            )}
            {lane >= 0 && (
              <text x={labelX(e)} y={y - (span || disputed ? 8 : 3)} className="tl-label">
                {e.title}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );

  const credit = data && (data.credits.length > 0 || data.chronology) && (
    <p className="muted small map-note">
      {data.credits.join(". ")}.
      {data.chronology && all.some((e) => e.kind === "bible") && (
        <details className="tl-about">
          <summary aria-label="About these dates">ⓘ</summary>
          {data.chronology}
        </details>
      )}
    </p>
  );

  if (compact)
    return (
      <figure className="map-card tl-card">
        <figcaption>
          <span className="map-card-title">{title}</span>
          <button className="link-btn small" onClick={openLarge}>
            Larger timeline and details
          </button>
        </figcaption>
        <div className="tl-box" ref={box}>
          {picture}
        </div>
        {status}
        {credit}
      </figure>
    );

  return (
    <div className="panel-body tl-view">
      <div className="tl-controls">
        <button className="icon-btn" aria-label="Zoom in" onClick={() => zoom(0.6)}>
          +
        </button>
        <button className="icon-btn" aria-label="Zoom out" onClick={() => zoom(1 / 0.6)}>
          −
        </button>
        <button className="link-btn small" onClick={() => setView(fit(dated, periods, spec.range))}>
          Fit
        </button>
        <span className="muted small">
          {yearText(fromAxis(a))} – {yearText(fromAxis(b))}
        </span>
        <EventSearch
          onPick={(e) => {
            if (e.year === null) return;
            setAdded((x) => (x.some((y) => y.id === e.id) ? x : [...x, e]));
            centreOn(e);
            setChosen(e.id);
            setFocused(e.id);
          }}
        />
      </div>
      <div className="tl-box" ref={box}>
        {picture}
      </div>
      <p className="sr-only" aria-live="polite">
        {focusedEvent ? `${focusedEvent.title}, ${focusedEvent.date}` : ""}
      </p>
      <p className="muted small tl-legend">
        <span aria-hidden="true">●</span> event in the Bible · <span aria-hidden="true">◆</span> church history ·{" "}
        <span aria-hidden="true">▬</span> a span of years · <span aria-hidden="true">▨</span> a disputed date, from the earliest proposal to
        the latest, a tick for each. Drag or scroll to move and zoom; arrow keys move between events and Enter opens one.
      </p>
      {status}
      {chosen && <EventDetails id={chosen} onClose={() => setChosen(null)} onOpen={onOpen} />}
      {undated.length > 0 && (
        <p className="small">
          Undated:{" "}
          {undated.map((e, i) => (
            <span key={e.id}>
              {i > 0 && ", "}
              <button className="link-btn" onClick={() => setChosen(e.id)}>
                {e.title}
              </button>
            </span>
          ))}
        </p>
      )}
      {data && data.missing.length > 0 && <p className="muted small">Not found: {data.missing.join(", ")}.</p>}
      {credit}
    </div>
  );
}

/** A search for any event, by title, person, place, passage or years ("1500..1650"). */
function EventSearch({ onPick }: { onPick: (e: TimelineEvent) => void }) {
  if (useShared()) return null;                     // a public page can't look events up
  return <EventSearchBox onPick={onPick} />;
}

function EventSearchBox({ onPick }: { onPick: (e: TimelineEvent) => void }) {
  const [q, setQ] = useState("");
  const [found, setFound] = useState<TimelineEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const search = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!q.trim()) return;
    setError(null);
    getEvents({ q: q.trim() })
      .then((d) => setFound(d.events.slice(0, 12)))
      .catch((e) => setError(errorText(e)));
  };
  return (
    <form className="tl-search" onSubmit={search} role="search">
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find an event" aria-label="Find an event" />
      {error && <span className="error small">{error}</span>}
      {found && (
        <ul className="tl-found" aria-label="Events found">
          {found.length === 0 && <li className="muted small">No events found.</li>}
          {found.map((e) => (
            <li key={e.id}>
              <button
                type="button"
                className="link-btn"
                onClick={() => {
                  onPick(e);
                  setFound(null);
                }}
              >
                {e.title}
              </button>{" "}
              <span className="muted small">{e.date}</span>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}

/** The chosen event in full. */
function EventDetails({ id, onClose, onOpen }: { id: string; onClose: () => void; onOpen: (t: string) => void }) {
  const [d, setD] = useState<EventDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setD(null);
    setError(null);
    getEvent(id)
      .then((x) => live && setD(x))
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
  }, [id]);
  if (error) return <p className="error small">{error}</p>;
  if (!d) return <p className="muted small">Loading…</p>;
  const located = d.places.filter((p) => p.lon !== null);
  const certainty =
    d.kind === "bible"
      ? `Dated by one chronology, Ussher's as revised by Jones${d.about ? "; approximate" : ""}.`
      : d.about
        ? "The date is approximate."
        : "";
  return (
    <div className="place-detail tl-detail">
      <h3>
        {d.title}
        <button className="icon-btn" aria-label="Close" onClick={onClose}>
          ✕
        </button>
      </h3>
      <p className="small">
        <strong>{d.date}</strong> {certainty && <span className="muted">{certainty}</span>}
      </p>
      {d.proposals.length > 0 && (
        <>
          <p className="small">Scholars date it differently:</p>
          <ul className="small tl-proposals">
            {d.proposals.map((p) => (
              <li key={p.year}>
                <strong>{yearText(p.year, p.about, p.year > 0 && p.year < 1000)}</strong>, {p.label}
                {p.basis && `: ${p.basis}`}
              </li>
            ))}
          </ul>
        </>
      )}
      {d.note && <p className="small">{d.note}</p>}
      {d.verses.length > 0 && (
        <p className="small">
          Verses:{" "}
          {d.verses.map((g, i) => (
            <span key={g.book}>
              {i > 0 && "; "}
              {g.book}{" "}
              {g.refs.slice(0, 8).map((r, j) => (
                <span key={r}>
                  {j > 0 && ", "}
                  <Opener onClick={() => onOpen(readTarget(g.book.replace(/^Psalms$/, "Psalm"), r))}>{r}</Opener>
                </span>
              ))}
              {g.refs.length > 8 && " …"}
            </span>
          ))}
        </p>
      )}
      {d.people.length > 0 && (
        <p className="small">
          People:{" "}
          {d.people.map((p, i) => (
            <span key={p.id}>
              {i > 0 && ", "}
              <Opener onClick={() => onOpen(`person:${p.id}`)}>{p.title}</Opener>
            </span>
          ))}
        </p>
      )}
      {d.places.length > 0 && (
        <>
          <p className="small">
            Places:{" "}
            {d.places.map((p, i) => (
              <span key={p.id}>
                {i > 0 && ", "}
                <Opener onClick={() => onOpen(`place:${p.id}`)}>{p.name}</Opener>
              </span>
            ))}
          </p>
          {located.length > 0 && (
            <Suspense fallback={<p className="muted small">Loading the map…</p>}>
              <MapView source={`title: ${d.title}\nplaces: ${located.map((p) => p.id).join(", ")}`} compact onOpen={onOpen} />
            </Suspense>
          )}
        </>
      )}
      {d.sources !== null &&
        (d.sources.length > 0 ? (
          <div className="small">
            In the library:
            <ul className="tl-sources">
              {d.sources.map((s) => (
                <li key={s.id}>
                  <Opener onClick={() => onOpen(s.id)}>{s.cite}</Opener>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="small muted">Not in the library: none of its books covers this event.</p>
        ))}
      <p className="muted small">{d.credit}.</p>
    </div>
  );
}
