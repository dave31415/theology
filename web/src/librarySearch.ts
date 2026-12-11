// The library search on the Sources page (GET /api/search, theo.search): its results, grouped by
// work, and the passage target that opens a hit at the place it was found.

export type Snippet = { text: string; marks: [number, number][] };

export type Hit = {
  work_id: string;
  author: string;
  title: string;
  year: number | null;
  node_id: string;
  path: string[];
  page: string | null;
  cite: string;
  snippet: Snippet;
  anchor: string; // a few words of the best sentence, to find it on the page
  chunk_id: number | null;
};

export type Verse = { ref: string; snippet: Snippet };

export type SearchResult =
  | { kind: "library"; query: string; exact: boolean; hits: Hit[] }
  | { kind: "bible"; query: string; exact: boolean; version: string; verses: Verse[] }
  | { kind: "reference"; query: string; ref: string };

export type SearchParams = {
  q: string;
  shelf?: string; // a top-level shelf, or "bible"
  author?: string;
  work?: string; // more from one work
  within?: string; // one work or node
  k?: number;
  version?: string;
  text?: boolean; // search for a Bible reference rather than going to it
};

export async function search(p: SearchParams): Promise<SearchResult> {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== "" && v !== false) qs.set(k, String(v));
  const r = await fetch(`/api/search?${qs}`);
  if (!r.ok) {
    let msg = r.statusText;
    try {
      msg = (await r.json()).detail ?? msg;
    } catch {
      /* not JSON */
    }
    throw new Error(msg);
  }
  return r.json();
}

export const FIRST = 3; // hits shown per work before "more from this work"

export type WorkGroup = { work_id: string; author: string; title: string; year: number | null; hits: Hit[] };

/** The hits grouped by work, the works in the order of their best hit (the server's order). */
export function groupByWork(hits: Hit[]): WorkGroup[] {
  const out: WorkGroup[] = [];
  const at = new Map<string, WorkGroup>();
  for (const h of hits) {
    let g = at.get(h.work_id);
    if (!g) {
      g = { work_id: h.work_id, author: h.author, title: h.title, year: h.year, hits: [] };
      at.set(h.work_id, g);
      out.push(g);
    }
    g.hits.push(h);
  }
  return out;
}

/** The hits with one work's replaced by `more` (the search again, within that work), in place. */
export function withMore(hits: Hit[], work: string, more: Hit[]): Hit[] {
  const i = hits.findIndex((h) => h.work_id === work);
  if (i < 0) return hits;
  const rest = hits.filter((h) => h.work_id !== work);
  const before = hits.slice(0, i).filter((h) => h.work_id !== work).length;
  return [...rest.slice(0, before), ...more.filter((h) => h.work_id === work), ...rest.slice(before)];
}

/** The snippet as runs of plain and marked text. Offsets count characters as Python does (code
 *  points), so a letter outside the Basic Multilingual Plane doesn't shift them. */
export function segments(s: Snippet): { text: string; mark: boolean }[] {
  const chars = Array.from(s.text);
  const out: { text: string; mark: boolean }[] = [];
  let at = 0;
  for (const [a, b] of [...s.marks].sort((x, y) => x[0] - y[0])) {
    if (a < at || b <= a) continue;
    if (a > at) out.push({ text: chars.slice(at, a).join(""), mark: false });
    out.push({ text: chars.slice(a, b).join(""), mark: true });
    at = b;
  }
  if (at < chars.length) out.push({ text: chars.slice(at).join(""), mark: false });
  return out;
}

/** The side panel's target for a hit: the passage, opened where it was found ("<node>?chunk=…&at=…"). */
export function hitTarget(h: Pick<Hit, "node_id" | "chunk_id" | "anchor">): string {
  const qs = new URLSearchParams();
  if (h.chunk_id) qs.set("chunk", String(h.chunk_id));
  if (h.anchor) qs.set("at", h.anchor);
  const s = qs.toString();
  return s ? `${h.node_id}?${s}` : h.node_id;
}

/** A passage target read back: the node, and the chunk and words to open it at. */
export function parseTarget(target: string): { id: string; chunk: number | null; at: string } {
  const i = target.indexOf("?");
  if (i < 0) return { id: target, chunk: null, at: "" };
  const qs = new URLSearchParams(target.slice(i + 1));
  const chunk = Number(qs.get("chunk"));
  return { id: target.slice(0, i), chunk: Number.isFinite(chunk) && chunk > 0 ? chunk : null, at: qs.get("at") ?? "" };
}

/** Text reduced to its words, for finding a hit's sentence on the page whatever the punctuation,
 *  emphasis or footnote numbers between them. */
export function plainWords(s: string): string {
  return s
    .toLowerCase()
    .replace(/[’']/g, "")
    .replace(/[^\p{L}]+/gu, " ")
    .trim();
}

export type Shelf = { id: string; name: string };

/** The search's shelves, from the Sources page's categories ("theology/systematic" -> Theology). */
export function shelvesOf(categories: string[]): Shelf[] {
  const out: Shelf[] = [];
  for (const c of categories) {
    const id = c.split("/")[0];
    if (!out.some((s) => s.id === id)) out.push({ id, name: id[0].toUpperCase() + id.slice(1) });
  }
  return out;
}
