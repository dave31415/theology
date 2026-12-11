// Through the centuries: how the library's writers read the passage, era by era (/api/history):
// the commentary on it, sermons on it, and the sections that cite it, with the sentence that does
// (the reference emphasised). The second tab of "On this passage" (BibleView.tsx).
import { useEffect, useState } from "react";
import { historyTarget, splitMark, visible, where, type History, type HistoryEra, type HistoryItem } from "../history";

export function Item({ item, onOpen }: { item: HistoryItem; onOpen: (t: string) => void }) {
  const open = () => onOpen(`commentary:${item.node_id}`);
  if (item.kind !== "cites") {
    return (
      <li>
        <button className="link-btn" onClick={open} title={item.cite}>
          {item.name}
        </button>
        <span className="muted">
          {item.kind === "sermon" ? (
            <>
              , sermon: {item.title} · <em>sermon</em>
            </>
          ) : (
            <>
              , <em>{item.work}</em> · <em>on</em> {item.span}
            </>
          )}
        </span>
      </li>
    );
  }
  const [before, ref, after] = splitMark(item.excerpt ?? "", item.mark);
  return (
    <li className="history-cite">
      <button className="link-btn" onClick={open} title={item.cite}>
        {item.name}
      </button>
      <span className="muted">
        , <span className="history-where">{where(item)}</span> · <em>cites</em>
      </span>
      {item.excerpt && (
        <q className="history-excerpt">
          {before}
          {ref && <strong>{ref}</strong>}
          {after}
        </q>
      )}
    </li>
  );
}

function Era({ era, shown, onOpen }: { era: HistoryEra; shown: number; onOpen: (t: string) => void }) {
  const [all, setAll] = useState(false);
  const { items, hidden } = visible(era, shown, all);
  return (
    <div className="history-era">
      <div className="on-passage-kind">
        {era.name} <span className="history-years">({era.years})</span>
      </div>
      <ul>
        {items.map((i) => (
          <Item key={i.node_id} item={i} onOpen={onOpen} />
        ))}
      </ul>
      {hidden > 0 && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          {hidden} more
        </button>
      )}
      {all && era.more > 0 && <p className="muted small">and {era.more} more that say less about it</p>}
    </div>
  );
}

export function HistoryView({ passage, onOpen }: { passage: string; onOpen: (t: string) => void }) {
  const [data, setData] = useState<History | null>(null);
  const [info, setInfo] = useState(false);
  useEffect(() => {
    let live = true;
    setData(null);
    fetch(`/api/history?ref=${encodeURIComponent(passage)}`)
      .then((r) => (r.ok ? r.json() : { ref: passage, eras: [], shown: 5 }))
      .then((d: History) => live && setData(d))
      .catch(() => live && setData({ ref: passage, eras: [], shown: 5 }));
    return () => {
      live = false;
    };
  }, [passage]);
  if (!data) return <p className="muted small">Loading…</p>;
  return (
    <div className="history-view">
      <p className="muted small history-about">
        How the library's writers read {passage}, grouped by when each was written.{" "}
        <button className="link-btn small" aria-expanded={info} onClick={() => setInfo(!info)} aria-label="About these eras">
          ⓘ
        </button>
      </p>
      {info && (
        <p className="muted small history-info" role="note">
          Each work is placed by when it was written or first published (not when it was translated): the early church
          to 600, medieval 600–1500, the Reformation 1500–1600, the Puritans and Reformed orthodox 1600–1750, the 18th
          and 19th centuries 1750–1900, and the 20th century after that. The boundaries are conventions. Under each era
          come the commentaries on the passage, sermons on it, then the places that cite it, those most about it first.
          Proof texts in the confessions are under In the standards.
        </p>
      )}
      {data.eras.length === 0 && <p className="muted small">Nothing in the library comments on or cites this passage yet.</p>}
      {data.eras.map((e) => (
        <Era key={e.id} era={e} shown={data.shown} onOpen={onOpen} />
      ))}
      {data.eras.length > 0 && (
        /* nothing is written until it's clicked; then it's kept for everyone */
        <button className="link-btn small ai-summary-link" onClick={() => onOpen(historyTarget(passage))}>
          How has this been read over time?
        </button>
      )}
    </div>
  );
}
