// Proof texts in the confession reader: the pure parts (ProofTexts.tsx draws them).
//
// A standard's node Markdown keeps its footnotes ("…unexcusable;[^1.1a] … [^1.1a]: Rom. 2:14–15").
// remark-gfm turns each marker into a link to "#user-content-fn-<label>"; the reader makes it a
// button that opens the proof texts under the paragraph (/api/proofs).

export type ProofVerse = { chapter: number; verse: number; text: string; omitted: boolean };
export type Footnote = {
  node_id: string;
  marker: string;
  text: string; // the references as printed
  clause: string;
  marked: boolean;
  refs: { ref: string; verses: ProofVerse[] }[];
};
export type Proofs = { node_id: string; version: string; footnotes: Footnote[] };

/** The footnote label a marker links to ("#user-content-fn-1.1a" -> "1.1a"), or null. */
export function footnoteLabel(href: string | undefined): string | null {
  const m = href?.match(/#(?:user-content-)*fn-(.+)$/);
  return m ? decodeURIComponent(m[1]) : null;
}

/** The same label as remark-gfm writes it in the link, for comparing ("Q1A" -> "q1a"). */
export const labelKey = (label: string) => label.toLowerCase();

/** The 1689's footnotes have no marker in the text, so remark-gfm would drop them: give each one
 *  a marker at the end of the paragraph before its definition. */
export function markUnmarked(md: string): string {
  const defs = [...md.matchAll(/^\[\^([^\]\s]+)\]:/gm)].map((m) => m[1]);
  let out = md;
  for (const label of defs) {
    const esc = label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (new RegExp(`\\[\\^${esc}\\](?!:)`).test(out)) continue;
    // the last non-empty paragraph before the definition
    out = out.replace(new RegExp(`([^\\n])(\\n\\s*\\n(?:\\[\\^[^\\]]+\\]:[^\\n]*\\n)*\\[\\^${esc}\\]:)`), `$1[^${label}]$2`);
  }
  return out;
}

/** A link target that opens a node with one footnote's clause marked ("wcf.1.1#fn=1.1a"), and
 *  back. */
export const proofTarget = (node: string, marker: string) => `${node}#fn=${marker}`;
export function parseTarget(target: string): { id: string; marker: string | null } {
  const i = target.indexOf("#fn=");
  return i < 0 ? { id: target, marker: null } : { id: target.slice(0, i), marker: target.slice(i + 4) };
}
