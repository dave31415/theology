// The confession harmony in the side panel's Passage section (`harmony:<node>[?with=…]`, or
// `harmony:overview`): a section of the Westminster Standards word by word against Savoy, the 1689
// or its own 1647 text, a chapter as a table of its sections, or where the confessions differ.
// Words only this text has are struck through, words only the other has underlined: never colour
// alone.
import { useEffect, useState } from "react";
import {
  getHarmony,
  getHarmonyOverview,
  type HarmonyChapter,
  type HarmonyOverview,
  type HarmonyRun,
  type HarmonySection,
} from "../api";

/** "harmony:wcf.28.1?with=lbcf" -> its node and the works chosen ("" for all). */
export function parseHarmony(target: string): { id: string; with: string } {
  const rest = target.replace(/^harmony:/, "");
  const i = rest.indexOf("?");
  if (i < 0) return { id: rest, with: "" };
  return { id: rest.slice(0, i), with: new URLSearchParams(rest.slice(i + 1)).get("with") ?? "" };
}

/** A diff as one paragraph: struck, underlined and plain runs. */
export function DiffRuns({ runs }: { runs: HarmonyRun[] }) {
  return (
    <p className="harmony-diff">
      {runs.map((r, i) =>
        r.op === "same" ? (
          <span key={i}>{r.text}</span>
        ) : r.op === "del" ? (
          <del key={i} className="hd-del" title="Only in this text">
            {r.text}
          </del>
        ) : (
          <ins key={i} className="hd-ins" title="Only in the other">
            {r.text}
          </ins>
        ),
      )}
    </p>
  );
}

const KIND_CLASS: Record<string, string> = { same: "same", wording: "wording", changed: "changed", missing: "missing" };

export function SectionView({ c, onOpen }: { c: HarmonySection; onOpen: (t: string) => void }) {
  return (
    <>
      {c.added && <p className="harmony-kind changed">{c.added}: no Westminster section corresponds.</p>}
      {c.note && (
        <p className="harmony-note">
          <em>Note</em> {c.note}
        </p>
      )}
      {c.comparisons.map((x) => (
        <div className="harmony-cmp" key={x.work}>
          <div className="harmony-cmp-head">
            <strong>{x.label}</strong>
            {x.id && (
              <>
                {", "}
                <button className="link-btn" onClick={() => onOpen(x.id!)}>
                  {x.cite}
                </button>
              </>
            )}
            <span className={`harmony-kind ${KIND_CLASS[x.kind]}`}>{x.kind_label}</span>
          </div>
          {x.kind !== "missing" && <DiffRuns runs={x.runs} />}
        </div>
      ))}
    </>
  );
}

function ChapterView({ c, onOpen, withWorks }: { c: HarmonyChapter; onOpen: (t: string) => void; withWorks: string }) {
  const cols = c.options.filter((o) => !withWorks || withWorks.split(",").includes(o.work));
  return (
    <table className="harmony-table">
      <thead>
        <tr>
          <th>Section</th>
          {cols.map((o) => (
            <th key={o.work}>{o.label}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {c.sections.map((s) => (
          <tr key={s.id}>
            <td>
              <button className="link-btn" onClick={() => onOpen(`harmony:${s.id}${withWorks ? `?with=${withWorks}` : ""}`)}>
                {s.cite}
              </button>
            </td>
            {s.added ? (
              <td colSpan={cols.length}>{s.added}</td>
            ) : (
              cols.map((o) => (
                <td key={o.work} className={`harmony-kind ${KIND_CLASS[s.kind_ids[o.work]] ?? ""}`}>
                  {s.kinds[o.work]}
                </td>
              ))
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function OverviewView({ o, onOpen }: { o: HarmonyOverview; onOpen: (t: string) => void }) {
  return (
    <div className="harmony-overview">
      <p className="muted small">
        Each chapter of the Westminster Confession ({o.base === "wcf" ? "the American text" : "the 1647 text"}) where another
        confession changed a section or left it out. Open a chapter to compare it section by section.
      </p>
      {o.chapters.map((ch) => (
        <div key={ch.id} className="harmony-ov-chapter">
          <button className="link-btn" onClick={() => onOpen(`harmony:${ch.id}`)}>
            <strong>{ch.heading}</strong>
          </button>
          <div className="small">
            {Object.entries(ch.counts)
              .map(
                ([w, n]) =>
                  `${o.works[w] ?? w}: ` +
                  [n.changed && `${n.changed} changed`, n.missing && `${n.missing} not there`].filter(Boolean).join(", "),
              )
              .join(" · ")}
          </div>
          {ch.notes.map((n) => (
            <p key={n.id} className="harmony-note small">
              <em>Note</em>{" "}
              <button className="link-btn" onClick={() => onOpen(`harmony:${n.id}`)}>
                {n.cite}
              </button>
              : {n.note}
            </p>
          ))}
        </div>
      ))}
      {o.added.length > 0 && (
        <>
          <div className="on-passage-kind">With no Westminster counterpart</div>
          <ul>
            {o.added.map((a) => (
              <li key={`${a.work}-${a.chapter}`}>
                {a.label}:{" "}
                <button className="link-btn" onClick={() => onOpen(a.chapter)}>
                  {a.heading}
                </button>{" "}
                <span className="muted">({a.ids.map((i) => i.split(".").slice(1).join(".")).join(", ")})</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export default function HarmonyView({
  target,
  onOpen,
  onTitle,
}: {
  target: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
}) {
  const { id, with: withWorks } = parseHarmony(target);
  const [spelling, setSpelling] = useState(false);
  const [data, setData] = useState<HarmonySection | HarmonyChapter | HarmonyOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null);
    setError(null);
    const got = id === "overview" ? getHarmonyOverview() : getHarmony(id, withWorks, spelling);
    got
      .then((d) => {
        if (!live) return;
        setData(d);
        onTitle(id === "overview" ? "Where the confessions differ" : `${(d as HarmonySection).cite} compared`);
      })
      .catch((e) => live && setError(String(e.message ?? e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, withWorks, spelling]);

  if (error) return <p className="error panel-body">{error}</p>;
  if (!data) return <p className="muted panel-body">Loading…</p>;
  if ("chapters" in data)
    return (
      <div className="panel-body">
        <OverviewView o={data} onOpen={onOpen} />
      </div>
    );
  const choose = (w: string) => onOpen(`harmony:${id}${w ? `?with=${w}` : ""}`);
  return (
    <div className="panel-body harmony">
      <nav className="harmony-choose" aria-label="Compare with">
        <button className="link-btn" onClick={() => onOpen(id)}>
          ‹ {data.cite}
        </button>
        <span className="muted"> compared with </span>
        {data.options.map((o) => (
          <button key={o.work} className={`chip-btn${withWorks === o.work ? " on" : ""}`} aria-pressed={withWorks === o.work} onClick={() => choose(o.work)}>
            {o.label}
          </button>
        ))}
        {data.options.length > 1 && (
          <button className={`chip-btn${!withWorks ? " on" : ""}`} aria-pressed={!withWorks} onClick={() => choose("")}>
            All
          </button>
        )}
      </nav>
      {"sections" in data ? (
        <ChapterView c={data} onOpen={onOpen} withWorks={withWorks} />
      ) : (
        <>
          <label className="small harmony-spelling">
            <input type="checkbox" checked={spelling} onChange={(e) => setSpelling(e.target.checked)} /> Show spelling
            differences
          </label>
          <SectionView c={data} onOpen={onOpen} />
        </>
      )}
      <p className="muted small harmony-key">
        <del className="hd-del">Struck through</del>: only in {data.cite}. <ins className="hd-ins">Underlined</ins>: only in the other.
      </p>
    </div>
  );
}
