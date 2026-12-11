// A timeline in an answer: the agent writes a ```timeline block (see study/CLAUDE.md), e.g.
//
//   title: The kings of Judah and Israel
//   events: kingdom-divided, fall-of-samaria, fall-of-jerusalem
//   periods: united-monarchy, divided-kingdom
//   range: -1050..-580
//
// - `events:` event IDs from `st events` (st.index.events);
// - `periods:` periods drawn as shaded bands behind them (none given: those the events begin in);
// - `range:` the years first shown (negative for BC, or "1050 BC..580 BC"); without it the
//   timeline fits its events;
// - `passage:` every event a passage covers;
// - `title:` the heading.
// A block with no keys at all is a passage ("1 Kings 12"), so "timeline:1 Kings 12" opens that
// passage's events.
//
// Also here, as pure functions (tested in test/timelineSpec.test.ts): the year scale (BC years
// are negative and there is no year 0), axis ticks, and the lane packing that keeps labels apart.

export interface TimelineSpec {
  title: string;
  events: string[];
  periods: string[];
  range: [number, number] | null; // historical years, lo <= hi
  passage: string;
}

const list = (s: string) =>
  s
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);

const KEY = /^(title|events?|periods?|range|years|passage)\s*:/i;

/** "-1050..-580", "1050 BC..580 BC", "1050..580 BC", "4 BC..AD 70", "1500–1650" → [lo, hi]. */
export function parseRange(text: string): [number, number] | null {
  const sides = text.trim().split(/\s*(?:\.\.|–|—|\bto\b)\s*/);
  if (sides.length !== 2) return null;
  const read = sides.map((s) => s.trim().match(/^(?:(AD|BC)\s*)?(-?\d+)\s*(AD|BC)?$/i));
  if (!read[0] || !read[1]) return null;
  const eras = read.map((m) => ({ era: (m![1] ?? m![3] ?? "").toUpperCase(), n: parseInt(m![2], 10) }));
  if (eras[1].era === "BC" && !eras[0].era) eras[0].era = "BC"; // "1050..580 BC": both BC
  const [a, b] = eras.map(({ era, n }) => (era === "BC" ? -Math.abs(n) : n));
  if (a === 0 || b === 0) return null;
  return a <= b ? [a, b] : [b, a];
}

export function parseTimelineSpec(text: string): TimelineSpec {
  const spec: TimelineSpec = { title: "", events: [], periods: [], range: null, passage: "" };
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const keyed = lines.filter((l) => KEY.test(l));
  if (!keyed.length) {
    spec.passage = lines.join(" ");
    return spec;
  }
  for (const l of keyed) {
    const m = l.match(KEY)!;
    const key = m[1].toLowerCase();
    const value = l.slice(m[0].length).trim();
    if (key === "title") spec.title = value;
    else if (key === "passage") spec.passage = value;
    else if (key === "range" || key === "years") spec.range = parseRange(value);
    else if (key.startsWith("event")) spec.events.push(...list(value));
    else spec.periods.push(...list(value));
  }
  spec.events = [...new Set(spec.events)];
  spec.periods = [...new Set(spec.periods)];
  return spec;
}

/** The heading for a timeline: its title, else its passage, else "Timeline". */
export function timelineTitle(spec: TimelineSpec): string {
  return spec.title || spec.passage || "Timeline";
}

/** The block for a timeline of these events (a person's or place's page). */
export function timelineBlock(title: string, events: string[]): string {
  return `title: ${title}\nevents: ${events.join(", ")}`;
}

// ---- the scale --------------------------------------------------------------------------------

/** A historical year (-1 is 1 BC, no year 0) on a continuous scale (1 BC is 0, AD 1 is 1). */
export const toAxis = (year: number) => (year < 0 ? year + 1 : year);
/** The other way: the year a point on the scale falls in. */
export const fromAxis = (x: number) => {
  const y = Math.floor(x);
  return y <= 0 ? y - 1 : y;
};

/** A year in words: 1491 BC, AD 30 (with `era` or under AD 1000), 1643; "c." first if `about`. */
export function yearText(year: number, about = false, era = false): string {
  const c = about ? "c. " : "";
  if (year < 0) return `${c}${-year} BC`;
  return era || year < 1000 ? `${c}AD ${year}` : `${c}${year}`;
}

const STEPS = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000];

/** Axis ticks for the scale from `a` to `b` (axis years) across `width` pixels: about one per
 *  `every` pixels, at round years ("1000 BC", "AD 70", "1600"). Each is [axis position, label]. */
export function ticks(a: number, b: number, width: number, every = 90): [number, string][] {
  const span = Math.max(b - a, 1);
  const want = span / Math.max(width / every, 1);
  const step = STEPS.find((s) => s >= want) ?? Math.ceil(want / 1000) * 1000;
  const out: [number, string][] = [];
  // round historical years: 1000 BC sits at axis -999
  for (let y = Math.ceil(fromAxis(a) / step) * step; toAxis(y || 1) <= b; y += step) {
    const year = y === 0 ? 1 : y; // no year 0: AD 1 stands in for it
    const x = toAxis(year);
    if (x >= a) out.push([x, year < 0 ? `${-year} BC` : year < 1000 ? `AD ${year}` : `${year}`]);
  }
  return out;
}

// ---- lane packing -----------------------------------------------------------------------------

export interface Placeable {
  id: string;
  x0: number; // where its mark starts, in pixels
  x1: number; // where its mark ends (= x0 for a point)
  width: number; // its label's width, in pixels, drawn from x0
  weight: number; // 1 minor … 3 major
  seq: number; // order, for ties
}

/** Lanes for labels, so that none overlap: the more important events are placed first (by
 *  weight, then in order), each in the lowest lane where it fits, and an event that fits in none
 *  of `lanes` gets no label (-1), so labels thin out as the timeline zooms out. */
export function packLanes(items: Placeable[], lanes: number, gap = 6): Map<string, number> {
  const taken: [number, number][][] = Array.from({ length: lanes }, () => []);
  const out = new Map<string, number>();
  const order = [...items].sort((p, q) => q.weight - p.weight || p.seq - q.seq);
  for (const it of order) {
    const lo = it.x0;
    const hi = Math.max(it.x1, it.x0 + it.width) + gap;
    const lane = taken.findIndex((spans) => spans.every(([a, b]) => hi <= a || lo >= b));
    out.set(it.id, lane);
    if (lane >= 0) taken[lane].push([lo, hi]);
  }
  return out;
}
