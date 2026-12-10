// A map in an answer: the agent writes a ```map block (see study/CLAUDE.md), e.g.
//
//   title: Paul's second missionary journey
//   route: antioch-1, derbe, lystra, troas, philippi
//   places: jerusalem
//   passage: Acts 16
//
// - `places:` separate markers, by place ID from `st places` / `st place` (a name works too);
// - `route:` places joined in order (a journey); there may be several route lines;
// - `passage:` every place a passage names;
// - `title:` the map's heading.
// A block with no keys at all is a passage ("Acts 16"), so "map:Acts 16" opens that passage's map.

export interface MapSpec {
  title: string;
  places: string[]; // IDs, in order: route places first, then the separate ones
  routes: string[][];
  passage: string;
}

const list = (s: string) =>
  s
    .split(/,|→|->|—|–/)
    .map((x) => x.trim())
    .filter(Boolean);

export function parseMapSpec(text: string): MapSpec {
  const spec: MapSpec = { title: "", places: [], routes: [], passage: "" };
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const keyed = lines.filter((l) => /^(title|places?|route|passage)\s*:/i.test(l));
  if (!keyed.length) {
    spec.passage = lines.join(" ");
    return spec;
  }
  const extra: string[] = [];
  for (const l of keyed) {
    const i = l.indexOf(":");
    const key = l.slice(0, i).trim().toLowerCase();
    const value = l.slice(i + 1).trim();
    if (key === "title") spec.title = value;
    else if (key === "passage") spec.passage = value;
    else if (key === "route") {
      const r = list(value);
      if (r.length) spec.routes.push(r);
    } else extra.push(...list(value));
  }
  spec.places = [...new Set([...spec.routes.flat(), ...extra])];
  return spec;
}

/** The heading for a map: its title, else its passage, else "Map". */
export function mapTitle(spec: MapSpec): string {
  return spec.title || spec.passage || "Map";
}
