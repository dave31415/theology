// The proof texts of the confessions and catechisms in the Passage section: each footnote marker
// is a button opening its verses under the paragraph, in the reader's Bible (Settings › Answers);
// "Show all proof texts" opens every one. Footnotes the text doesn't mark (the 1689's, one per
// paragraph) are listed after it.
import { useContext, useEffect, useState } from "react";
import { getProofs, type ProofFootnote } from "../api";
import { BibleContext } from "../settings";
import { Markdown } from "./Markdown";

/** The footnote labels a passage's Markdown marks in its text (`[^1.1a]`, not the definitions). */
export function markedLabels(markdown: string): Set<string> {
  return new Set(Array.from(markdown.matchAll(/\[\^([^\]\s]+)\](?!:)/g), (m) => m[1].toLowerCase()));
}

/** One footnote's references, each with its verses and a way to the Bible reader. */
export function ProofPanel({ footnote, onOpen }: { footnote: ProofFootnote; onOpen: (t: string) => void }) {
  return (
    <div className="proof-panel">
      {footnote.refs.map((r, i) => {
        const multi = new Set(r.verses.map((v) => v.chapter)).size > 1;
        return (
          <div className="proof-ref" key={`${r.ref}-${i}`}>
            <div className="proof-ref-head">
              <strong>{r.ref}</strong>{" "}
              <button className="link-btn small" onClick={() => onOpen(`bible:${r.ref}`)}>
                Open in the reader
              </button>
            </div>
            <p className="proof-verses">
              {r.verses.length === 0 && <span className="muted">Not in this Bible.</span>}
              {r.verses.map((v) => (
                <span key={`${v.chapter}:${v.verse}`}>
                  <sup>{multi ? `${v.chapter}:${v.verse}` : v.verse}</sup> {v.text}
                  {v.omitted && <em className="muted"> (from the KJV: this Bible leaves it out)</em>}{" "}
                </span>
              ))}
              {r.more > 0 && <span className="muted">… and {r.more} more verses.</span>}
            </p>
          </div>
        );
      })}
    </div>
  );
}

/** A passage's Markdown with its proof texts, if it has any; otherwise just the Markdown. */
export function ProofTexts({ id, markdown, onOpen }: { id: string; markdown: string; onOpen: (t: string) => void }) {
  const bible = useContext(BibleContext);
  const [proofs, setProofs] = useState<ProofFootnote[] | null>(null);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [all, setAll] = useState(false);
  const footnoted = markdown.includes("[^");
  useEffect(() => {
    let live = true;
    setProofs(null);
    if (footnoted)
      getProofs(id, bible)
        .then((p) => live && setProofs(p))
        .catch(() => live && setProofs([]));
    return () => {
      live = false;
    };
  }, [id, bible, footnoted]);
  useEffect(() => {
    setOpen(new Set());
    setAll(false);
  }, [id]);

  if (!proofs?.length) return <Markdown text={markdown} onPassage={onOpen} />;
  const byLabel = new Map<string, ProofFootnote[]>();
  for (const f of proofs) byLabel.set(f.marker.toLowerCase(), [...(byLabel.get(f.marker.toLowerCase()) ?? []), f]);
  const marked = markedLabels(markdown);
  const unmarked = proofs.filter((f) => !marked.has(f.marker.toLowerCase()));
  const isOpen = (key: string) => all || open.has(key);
  const toggle = (key: string) =>
    setOpen((s) => {
      const next = new Set(s);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  return (
    <div className="with-proofs">
      <div className="proof-toolbar">
        <button
          className="link-btn small"
          aria-pressed={all}
          onClick={() => {
            setAll(!all);
            setOpen(new Set());
          }}
        >
          {all ? "Hide the proof texts" : "Show all proof texts"}
        </button>
      </div>
      <Markdown
        text={markdown}
        onPassage={onOpen}
        footnotes={{
          onClick: toggle,
          open: isOpen,
          after: (labels) =>
            labels
              .filter(isOpen)
              .flatMap((l) => byLabel.get(l) ?? [])
              .map((f) => <ProofPanel key={`${f.node_id}-${f.marker}`} footnote={f} onOpen={onOpen} />),
        }}
      />
      {unmarked.length > 0 && (
        <div className="proof-unmarked">
          <div className="on-passage-kind">Proof texts</div>
          {unmarked.map((f) => {
            const key = `${f.node_id}|${f.marker}`;
            return (
              <div key={key}>
                <button className="link-btn small" aria-expanded={isOpen(key)} onClick={() => toggle(key)}>
                  {isOpen(key) ? "▾" : "▸"} {f.marker}: {f.refs.map((r) => r.ref).join("; ")}
                </button>
                {isOpen(key) && <ProofPanel footnote={f} onOpen={onOpen} />}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
