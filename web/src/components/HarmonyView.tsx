// The confession harmony in the side panel: a Westminster section with its 1647 text, Savoy and
// the 1689 beneath it, word by word. Words only in the Westminster text are struck through, words
// only in the other are underlined; spelling and punctuation are ignored unless asked for.
import { useEffect, useState } from "react";
import { harmonyTarget, labelClass, parseHarmony, type Harmony, type Run } from "../harmony";

export function Runs({ runs }: { runs: Run[] }) {
  return (
    <p className="harmony-text">
      {runs.map((r, i) =>
        r.op === "same" ? (
          <span key={i}>{r.text}</span>
        ) : r.op === "del" ? (
          <del key={i} title="Only in the text above">
            {r.text}
          </del>
        ) : (
          <ins key={i} title="Only in this text">
            {r.text}
          </ins>
        ),
      )}
    </p>
  );
}

const CHOICES: [string, string][] = [
  ["all", "All"],
  ["1647", "1647"],
  ["savoy", "Savoy"],
  ["lbcf", "1689"],
];

type Overview = { chapter: string; title: string; sections: { node_id: string; cite: string; labels: Record<string, string> }[] }[];
const SHORT: Record<string, string> = { wcf1647: "1647", savoy: "Savoy", lbcf: "1689" };

/** The whole Confession at a glance: each section's label against each other text. */
function HarmonyOverview({ onOpen, onTitle }: { onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const [data, setData] = useState<Overview | null>(null);
  useEffect(() => {
    onTitle("The confessions compared");
    fetch("/api/harmony/overview")
      .then((r) => (r.ok ? r.json() : []))
      .then(setData)
      .catch(() => setData([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!data) return <div className="panel-body"><p className="muted">Loading…</p></div>;
  const works = [...new Set(data.flatMap((c) => c.sections.flatMap((s) => Object.keys(s.labels))))];
  return (
    <div className="panel-body harmony">
      <p className="muted small">
        Each section of the Westminster Confession against {works.map((w) => SHORT[w] ?? w).join(", ")}. Choose a section
        to compare it.
      </p>
      <table className="harmony-overview">
        <thead>
          <tr>
            <th>Section</th>
            {works.map((w) => (
              <th key={w}>{SHORT[w] ?? w}</th>
            ))}
          </tr>
        </thead>
        {data.map((c) => (
          <tbody key={c.chapter}>
            <tr>
              <th colSpan={works.length + 1} className="harmony-chapter">
                {c.title}
              </th>
            </tr>
            {c.sections.map((s) => (
              <tr key={s.node_id}>
                <td>
                  <button className="link-btn" onClick={() => onOpen(harmonyTarget(s.node_id))}>
                    {s.cite}
                  </button>
                </td>
                {works.map((w) => (
                  <td key={w}>
                    <span className={`harmony-label ${labelClass(s.labels[w] ?? "")}`}>{s.labels[w] ?? ""}</span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}

export function HarmonyView({ target, onOpen, onTitle }: { target: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  if (parseHarmony(target).id === "overview") return <HarmonyOverview onOpen={onOpen} onTitle={onTitle} />;
  return <HarmonySection target={target} onOpen={onOpen} onTitle={onTitle} />;
}

function HarmonySection({ target, onOpen, onTitle }: { target: string; onOpen: (t: string) => void; onTitle: (t: string) => void }) {
  const { id, with: withWork } = parseHarmony(target);
  const [data, setData] = useState<Harmony | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [spelling, setSpelling] = useState(false);
  useEffect(() => {
    let live = true;
    setError(null);
    fetch(`/api/harmony/${encodeURIComponent(id)}?with=${withWork}${spelling ? "&spelling=true" : ""}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(r.status === 404 ? "This section isn't in the comparison." : `Error ${r.status}`);
        return r.json();
      })
      .then((d: Harmony) => {
        if (!live) return;
        setData(d);
        onTitle(`${d.base.cite} compared`);
      })
      .catch((e) => live && setError(String(e.message ?? e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, withWork, spelling]);

  if (error) return <div className="panel-body"><p className="error">{error}</p></div>;
  if (!data) return <div className="panel-body"><p className="muted">Loading…</p></div>;
  const { base } = data;
  const choices = data.family === "wcf" ? CHOICES : [];
  return (
    <div className="panel-body harmony">
      <div className="harmony-bar">
        {choices.length > 0 && (
          <div className="harmony-seg" role="group" aria-label="Compare with">
            {choices.map(([w, label]) => (
              <button key={w} aria-pressed={withWork === w} onClick={() => onOpen(harmonyTarget(base.node_id, w))}>
                {label}
              </button>
            ))}
          </div>
        )}
        <label className="small">
          <input type="checkbox" checked={spelling} onChange={(e) => setSpelling(e.target.checked)} /> Show spelling and
          punctuation
        </label>
      </div>
      <h3 className="harmony-head">
        <button className="link-btn" onClick={() => onOpen(base.node_id)}>
          {base.cite}
        </button>
        {base.label && <span className="harmony-label absent">{base.label}</span>}
      </h3>
      <p className="harmony-text">{base.text}</p>
      {data.others.map((o) => (
        <div key={o.work} className="harmony-other">
          <h4 className="harmony-head">
            {o.node_id ? (
              <button className="link-btn" onClick={() => onOpen(o.node_id!)}>
                {o.cite}
              </button>
            ) : (
              <span className="muted">{o.name[0].toUpperCase() + o.name.slice(1)}</span>
            )}
            <span className={`harmony-label ${labelClass(o.label)}`}>{o.label}</span>
          </h4>
          {o.node_id && o.label !== "Identical" && <Runs runs={o.runs} />}
        </div>
      ))}
      {data.notes.map((n, i) => (
        <p key={i} className="harmony-note">
          <strong>Note</strong> ({n.name}): {n.note}
        </p>
      ))}
      <p className="muted small harmony-key">
        <del>Struck through</del>: only in {base.cite}. <ins>Underlined</ins>: only in the other text.
      </p>
      {data.family === "wcf" && (
        <button className="link-btn small" onClick={() => onOpen("harmony:overview")}>
          The whole Confession at a glance ›
        </button>
      )}
      {(data.prev || data.next) && (
        <nav className="passage-nav" aria-label="Previous and next">
          {data.prev ? (
            <button className="link-btn" onClick={() => onOpen(harmonyTarget(data.prev!, withWork))}>
              ‹ Previous
            </button>
          ) : (
            <span />
          )}
          {data.next && (
            <button className="link-btn" onClick={() => onOpen(harmonyTarget(data.next!, withWork))}>
              Next ›
            </button>
          )}
        </nav>
      )}
    </div>
  );
}
