// The cross-references of the chosen verses, under "On this passage": the passages most often
// linked to them, best first, each with its words in the reader's Bible (one request), ▸ to open
// it, and a mark where a Westminster standard cites the two together (crossrefs.ts has the rules).
import { useContext, useEffect, useState } from "react";
import { BibleContext } from "../settings";
import { proofTarget } from "../proofs";
import { cut, fromShort, verseParts, type CrossRef, type CrossRefs as Data } from "../crossrefs";

export function useCrossRefs(passage: string, version: string): Data | null {
  const [data, setData] = useState<Data | null>(null);
  useEffect(() => {
    let live = true;
    setData(null);
    fetch(`/api/crossrefs?ref=${encodeURIComponent(passage)}&version=${version}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d: Data | null) => live && setData(d))
      .catch(() => live && setData(null));
    return () => {
      live = false;
    };
  }, [passage, version]);
  return data;
}

function Words({ text }: { text: string }) {
  return (
    <>
      {verseParts(text).map(([n, t], i) => (
        <span key={i}>
          {n && <sup className="vnum">{n}</sup>}
          {n && " "}
          {t}
        </span>
      ))}
    </>
  );
}

export function CrossRefLine({ link, several, onOpen }: { link: CrossRef; several: boolean; onOpen: (t: string) => void }) {
  const [full, setFull] = useState(false);
  const short = cut(link.text);
  const long = short !== link.text || link.verses > 12;
  return (
    <li className="xref">
      <button className="link-btn xref-ref" onClick={() => onOpen(`bible:${link.ref}`)} title={`Open ${link.ref} in the reader`}>
        <strong>{link.ref}</strong> ▸
      </button>
      {several && <span className="muted small"> (from {fromShort(link.from)})</span>}
      {" · "}
      {link.verses === 0 ? (
        <span className="muted small">Not in this Bible.</span>
      ) : long ? (
        <span
          className="xref-text"
          role="button"
          tabIndex={0}
          aria-expanded={full}
          title={full ? undefined : link.text.replace(/\[(\d+(?::\d+)?)\] /g, "$1 ")}
          onClick={() => setFull(!full)}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), setFull(!full))}
        >
          <Words text={full ? link.text : short} />
          {full && link.verses > 12 && <span className="muted small"> … {link.verses - 12} more verses</span>}
        </span>
      ) : (
        <span className="xref-text">
          <Words text={link.text} />
        </span>
      )}
      {link.proof.length > 0 && (
        <span className="xref-proof">
          {" · "}
          <em>also proof texts together in</em>{" "}
          {link.proof.map((p, i) => (
            <span key={`${p.node_id}#${p.marker}`}>
              {i > 0 && ", "}
              <button className="link-btn small" onClick={() => onOpen(proofTarget(p.node_id, p.marker))}>
                {p.cite}
              </button>
            </span>
          ))}
        </span>
      )}
    </li>
  );
}

/** The list itself, for data already fetched. */
export function CrossRefList({ data, onOpen }: { data: Data; onOpen: (t: string) => void }) {
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [data]);
  if (!data.links.length) return null;
  const several = data.links.some((l) => l.from.length > 1) || new Set(data.links.flatMap((l) => l.from)).size > 1;
  const shown = all ? data.links : data.links.slice(0, data.first);
  return (
    <>
      <div className="on-passage-kind">Cross-references</div>
      <ul className="xrefs">
        {shown.map((l) => (
          <CrossRefLine key={l.ref} link={l} several={several} onOpen={onOpen} />
        ))}
      </ul>
      {shown.length < data.links.length && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          Show more ({data.links.length - shown.length})
        </button>
      )}
      <p className="muted small xref-credit">{data.credit}</p>
    </>
  );
}

/** The cross-references of `passage` (verses, not a whole chapter), in the reader's Bible. */
export function CrossRefs({ passage, version, onOpen }: { passage: string; version?: string; onOpen: (t: string) => void }) {
  const preferred = useContext(BibleContext);
  const data = useCrossRefs(passage, version ?? preferred);
  return data ? <CrossRefList data={data} onOpen={onOpen} /> : null;
}

/** The cross-references of verses chosen in the full reader, in the side panel's Commentary
 *  section ("xrefs:<ref>"). */
export function CrossRefsView({ target, onOpen, onTitle }: { target: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const passage = target.replace(/^xrefs:/, "");
  const preferred = useContext(BibleContext);
  const data = useCrossRefs(passage, preferred);
  useEffect(() => onTitle(`Cross-references · ${passage}`), [passage, onTitle]);
  return (
    <div className="panel-body">
      <div className="on-passage">
        <div className="on-passage-head">On {passage}</div>
        {!data && <p className="muted small">Loading…</p>}
        {data && !data.links.length && <p className="muted small">No cross-references for {passage}.</p>}
        {data && <CrossRefList data={data} onOpen={onOpen} />}
      </div>
    </div>
  );
}
