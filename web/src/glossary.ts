// The glossary: theological and biblical terms defined in the words of the library's authors
// (data/glossary.yaml, served by /api/glossary). Loaded once; answers mark the first use of each
// term as a link (#term:<id>) that shows its definition on hover (TermCard.tsx).
//
// Like scripture.ts, marking works on the Markdown, after Scripture references are linked:
//   - whole words only, case-insensitive, except names written in capitals ("LXX");
//   - the first occurrence of each term in an answer, and only terms with underline: true
//     (everyday words such as "grace" are in the glossary but not marked);
//   - never in code, links, HTML tags, headings or block quotations (Scripture quoted at length).
import { useSyncExternalStore } from "react";

export type ShortDef = { node: string; quote: string; cite: string; author: string };
export type GlossaryTerm = {
  id: string;
  term: string;
  aka: string[];
  group: string;
  underline: boolean;
  related: string[];
  short: ShortDef;
};
export type GlossaryDef = ShortDef & { work: string; ord: number };
export type GlossaryEntry = Omit<GlossaryTerm, "short" | "related"> & {
  group_name: string;
  defs: GlossaryDef[];
  related: { id: string; term: string }[];
};

let terms: GlossaryTerm[] = [];
let byId = new Map<string, GlossaryTerm>();
let groups: Record<string, string> = {};
let byName = new Map<string, string>(); // lower-case name -> term ID (underlined terms only)
let anyCase: RegExp | null = null;
let capitals: RegExp | null = null;
let ready = false;
const listeners = new Set<() => void>();

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// a name's spaces match any run of spaces; straight and curly apostrophes match each other
const namePattern = (n: string) => esc(n).replace(/\s+/g, "\\s+").replace(/['’]/g, "['’]");
const key = (s: string) => s.toLowerCase().replace(/\s+/g, " ").replace(/’/g, "'");
const bounded = (names: string[], flags: string) =>
  names.length
    ? new RegExp(`(?<![\\w'’-])(?:${names.sort((a, b) => b.length - a.length).map(namePattern).join("|")})(?![\\w-])`, flags)
    : null;

export function setGlossary(list: GlossaryTerm[], groupNames: Record<string, string> = {}) {
  terms = list;
  groups = groupNames;
  byId = new Map(list.map((t) => [t.id, t]));
  byName = new Map();
  const lower: string[] = [];
  const upper: string[] = [];
  for (const t of list) {
    if (!t.underline) continue;
    for (const n of [t.term, ...t.aka]) {
      if (!byName.has(key(n))) byName.set(key(n), t.id);
      (n.length > 1 && n === n.toUpperCase() ? upper : lower).push(n);
    }
  }
  anyCase = bounded(lower, "gi");
  capitals = bounded(upper, "g");
  ready = true;
  listeners.forEach((f) => f());
}

let loading: Promise<void> | null = null;
export function loadGlossary(): Promise<void> {
  loading ??= fetch("/api/glossary")
    .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.statusText))))
    .then((d: { terms: GlossaryTerm[]; groups: Record<string, string> }) => setGlossary(d.terms, d.groups))
    .catch(() => {
      loading = null; // no marking until the server answers; try again next time
    });
  return loading;
}

/** Re-render once the glossary has loaded. */
export function useGlossary(): { terms: GlossaryTerm[]; groups: Record<string, string>; ready: boolean } {
  const isReady = useSyncExternalStore(
    (f) => (listeners.add(f), () => listeners.delete(f)),
    () => ready,
    () => ready, // rendered to a string too (the export's print page, tests)
  );
  return { terms, groups, ready: isReady };
}

export const termById = (id: string): GlossaryTerm | undefined => byId.get(id);

export async function getTermEntry(id: string): Promise<GlossaryEntry> {
  const r = await fetch(`/api/glossary/${encodeURIComponent(id)}`);
  if (!r.ok) throw new Error(r.status === 404 ? "That term isn't in the glossary." : r.statusText);
  return r.json();
}

/** The term a link opens, if it is one: `#term:<id>` (rehype-sanitize may prefix user-content-). */
export function termId(href: string | undefined): string | null {
  const m = href?.match(/^#(?:user-content-)?term:([\w-]+)$/);
  return m ? m[1] : null;
}

// Fenced code passes through whole; within a line, code spans, links, HTML tags and URLs do.
const PROTECTED = /(`[^`\n]*`|!?\[[^\]\n]*\]\([^)\n]*\)|<[^>\n]+>|https?:\/\/\S+)/;

function markPlain(text: string, used: Set<string>): string {
  const hits: { at: number; end: number; id: string }[] = [];
  for (const re of [anyCase, capitals]) {
    if (!re) continue;
    re.lastIndex = 0;
    for (let m; (m = re.exec(text)); ) {
      const id = byName.get(key(m[0]));
      if (id && !used.has(id) && !hits.some((h) => h.at < m!.index + m![0].length && m!.index < h.end)) {
        used.add(id);
        hits.push({ at: m.index, end: m.index + m[0].length, id });
      }
    }
  }
  hits.sort((a, b) => b.at - a.at);
  for (const h of hits) text = `${text.slice(0, h.at)}[${text.slice(h.at, h.end)}](#term:${h.id})${text.slice(h.end)}`;
  return text;
}

/** The answer's Markdown with the first use of each underlined term linked to it. `used` carries
 *  the terms already marked, for an answer shown in parts. */
export function markTerms(md: string, used: Set<string> = new Set()): string {
  if (!anyCase && !capitals) return md;
  let fenced = false;
  return md
    .split("\n")
    .map((line) => {
      if (/^\s*(```|~~~)/.test(line)) {
        fenced = !fenced;
        return line;
      }
      if (fenced || /^\s*(#|>)/.test(line)) return line;
      return line
        .split(PROTECTED)
        .map((part, i) => (i % 2 ? part : markPlain(part, used)))
        .join("");
    })
    .join("\n");
}
