// The proof texts of a confession or catechism opened in the Passage section: each footnote
// marker is a button that opens its verses under the paragraph, in the reader's Bible, and
// "Show all proof texts" opens every one (proofs.ts has the rules).
import { Children, useEffect, useState, type ReactNode } from "react";
import type { Element as HastElement, ElementContent } from "hast";
import { footnoteLabel, labelKey, type Footnote, type Proofs } from "../proofs";

/** What the Markdown needs to draw footnote markers as buttons and panels under paragraphs. */
export type FootnoteView = {
  open: Set<string>; // label keys
  toggle: (key: string) => void;
  byKey: Map<string, Footnote>;
  highlight: string | null; // label key whose clause is marked
  onOpen: (target: string) => void;
};

export function useProofs(id: string, version: string, enabled: boolean): Proofs | null {
  const [data, setData] = useState<Proofs | null>(null);
  useEffect(() => {
    if (!enabled || !id) return setData(null);
    let live = true;
    fetch(`/api/proofs/${encodeURIComponent(id)}?version=${version}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d: Proofs | null) => live && setData(d && d.footnotes.length ? d : null))
      .catch(() => live && setData(null));
    return () => {
      live = false;
    };
  }, [id, version, enabled]);
  return data;
}

/** The labels of the footnote markers inside a paragraph, in order. */
export function labelsIn(node: HastElement | undefined): string[] {
  const out: string[] = [];
  const walk = (n: ElementContent) => {
    if (n.type !== "element") return;
    if (n.tagName === "a") {
      const l = footnoteLabel(String(n.properties?.href ?? ""));
      if (l) out.push(labelKey(l));
    }
    n.children.forEach(walk);
  };
  node?.children.forEach(walk);
  return out;
}

/** The paragraph's children with the words footnote `key` is attached to marked: those between
 *  the previous marker (or the start) and its own. */
export function markClause(node: HastElement | undefined, children: ReactNode, key: string): ReactNode {
  const kids = Children.toArray(children);
  const hast = node?.children ?? [];
  if (hast.length !== kids.length) return children;
  const keysOf = (n: ElementContent) => labelsIn({ type: "element", tagName: "p", properties: {}, children: [n] });
  const at = hast.findIndex((n) => keysOf(n).includes(key));
  if (at < 0) return children;
  let from = at - 1;
  while (from >= 0 && keysOf(hast[from]).length === 0) from--;
  return [
    ...kids.slice(0, from + 1),
    <mark key="clause" className="proof-clause">
      {kids.slice(from + 1, at)}
    </mark>,
    ...kids.slice(at),
  ];
}

/** One footnote's proof texts, under its paragraph. */
export function ProofPanel({ note, onOpen }: { note: Footnote; onOpen: (target: string) => void }) {
  const MOST = 12;
  return (
    <div className="proof-panel" role="region" aria-label={`Proof texts ${note.marker}`}>
      {note.refs.map((r) => (
        <div key={r.ref} className="proof-ref">
          <div className="proof-ref-head">
            <strong>{r.ref}</strong>{" "}
            <button className="link-btn small" onClick={() => onOpen(`bible:${r.ref}`)}>
              Open in the reader ›
            </button>
          </div>
          {r.verses.length === 0 && <p className="muted small">Not in this Bible.</p>}
          <p className="proof-verses">
            {r.verses.slice(0, MOST).map((v) => (
              <span key={`${v.chapter}:${v.verse}`} className={v.omitted ? "omitted" : ""}>
                <sup className="vnum">{r.verses[0].chapter !== r.verses[r.verses.length - 1].chapter ? `${v.chapter}:${v.verse}` : v.verse}</sup>{" "}
                {v.omitted && <span className="muted small">(Not in this Bible; in the KJV:) </span>}
                {v.text}{" "}
              </span>
            ))}
            {r.verses.length > MOST && <span className="muted small">… {r.verses.length - MOST} more verses</span>}
          </p>
        </div>
      ))}
    </div>
  );
}
