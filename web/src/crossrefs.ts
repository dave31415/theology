// Cross-references in the Bible reader: the pure parts (components/CrossRefs.tsx draws them).
//
// /api/crossrefs lists the passages most linked to the chosen verses (OpenBible.info's data),
// best first, already merged over several verses (votes added up, links within the verses left
// out), each with its text in the reader's Bible.

export type CrossRefProof = { node_id: string; marker: string; cite: string };
export type CrossRef = {
  ref: string;
  votes: number;
  reverse: boolean;
  from: string[]; // the chosen verses it is linked from
  proof: CrossRefProof[]; // Westminster footnotes giving both as proof texts
  text: string; // "[22] The LORD possessed me … [23] I was set up …" (its first 12 verses)
  verses: number; // how many verses it has in this Bible (0: not in it)
};
export type CrossRefs = { ref: string; credit: string; total: number; first: number; links: CrossRef[] };

/** Whether a passage names verses (cross-references are verse by verse), not only chapters. */
export const hasVerses = (passage: string) => /\d:\d/.test(passage);

/** A passage's text cut to about `most` characters, at a word, with "…". */
export function cut(text: string, most = 140): string {
  if (text.length <= most) return text;
  const head = text.slice(0, most);
  const at = head.lastIndexOf(" ");
  return `${(at > most / 2 ? head.slice(0, at) : head).replace(/[\s,;:]+$/, "")} …`;
}

/** The text with its verse numbers ("[22] ", "[8:22] ") apart: [number or null, words][]. */
export function verseParts(text: string): [string | null, string][] {
  const out: [string | null, string][] = [];
  const re = /\[(\d+(?::\d+)?)\] /g;
  let last = 0;
  let num: string | null = null;
  for (let m = re.exec(text); m; m = re.exec(text)) {
    if (m.index > last || num !== null) out.push([num, text.slice(last, m.index)]);
    num = m[1];
    last = m.index + m[0].length;
  }
  out.push([num, text.slice(last)]);
  return out.filter(([n, t]) => n !== null || t);
}

/** Which of the chosen verses a link is from, shortly ("8:28, 8:29"; in full when they are in
 *  different books), when several were chosen. */
export function fromShort(from: string[]): string {
  const book = (f: string) => f.replace(/ \d+:.*$/, "");
  if (new Set(from.map(book)).size > 1) return from.join(", ");
  return from.map((f) => f.replace(/^.* (?=\d+:)/, "")).join(", ");
}
