// A map in an answer: the agent writes a ```map block (see study/CLAUDE.md), e.g.
//
//   title: Paul's second missionary journey
//   route: antioch-1, derbe, lystra, troas, philippi
//   places: jerusalem
//   star (miracles): lystra
//   passage: Acts 16
//
// - `places:` separate markers, by place ID from `st places` / `st place` (a name works too);
// - `route:` places joined in order (a journey); there may be several route lines;
// - `star:`, `square:`, `triangle:`, `diamond:` places drawn with that symbol instead of a dot
//   (route places too); a word in brackets after the symbol says what it means, for the legend;
// - `passage:` every place a passage names;
// - `title:` the map's heading.
// A block with no keys at all is a passage ("Acts 16"), so "map:Acts 16" opens that passage's map.

export const SYMBOLS = ["star", "square", "triangle", "diamond"] as const;
export type MapSymbol = (typeof SYMBOLS)[number];

export interface MapSpec {
  title: string;
  places: string[]; // IDs, in order: route places first, then the separate ones
  routes: string[][];
  passage: string;
  symbols: Record<string, MapSymbol>; // place (as written) → its symbol
  legend: { symbol: MapSymbol; label: string }[]; // the symbols given a meaning, in order
}

const list = (s: string) =>
  s
    .split(/,|→|->|—|–/)
    .map((x) => x.trim())
    .filter(Boolean);

const KEY = /^(title|places?|route|passage|(stars?|squares?|triangles?|diamonds?)(\s*\(([^)]*)\))?)\s*:/i;

export function parseMapSpec(text: string): MapSpec {
  const spec: MapSpec = { title: "", places: [], routes: [], passage: "", symbols: {}, legend: [] };
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const keyed = lines.filter((l) => KEY.test(l));
  if (!keyed.length) {
    spec.passage = lines.join(" ");
    return spec;
  }
  const extra: string[] = [];
  for (const l of keyed) {
    const m = l.match(KEY)!;
    const key = m[1].toLowerCase();
    const value = l.slice(m[0].length).trim();
    if (key === "title") spec.title = value;
    else if (key === "passage") spec.passage = value;
    else if (key === "route") {
      const r = list(value);
      if (r.length) spec.routes.push(r);
    } else if (m[2]) {
      const symbol = m[2].toLowerCase().replace(/s$/, "") as MapSymbol;
      const label = (m[4] ?? "").trim();
      if (label && !spec.legend.some((e) => e.symbol === symbol && e.label === label))
        spec.legend.push({ symbol, label });
      for (const p of list(value)) {
        spec.symbols[p] = symbol;
        extra.push(p);
      }
    } else extra.push(...list(value));
  }
  spec.places = [...new Set([...spec.routes.flat(), ...extra])];
  return spec;
}

/** The heading for a map: its title, else its passage, else "Map". */
export function mapTitle(spec: MapSpec): string {
  return spec.title || spec.passage || "Map";
}

/** A symbol as SVG, `size` pixels across, for map markers and the legend. */
export function symbolSvg(symbol: MapSymbol, size: number, className = ""): string {
  const shape = {
    star: '<polygon points="12,1.5 15.1,8.6 22.8,9.3 17,14.4 18.7,22 12,18 5.3,22 7,14.4 1.2,9.3 8.9,8.6"/>',
    square: '<rect x="4" y="4" width="16" height="16"/>',
    triangle: '<polygon points="12,2.5 22,20.5 2,20.5"/>',
    diamond: '<polygon points="12,1.5 22.5,12 12,22.5 1.5,12"/>',
  }[symbol];
  return `<svg class="${className}" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">${shape}</svg>`;
}
