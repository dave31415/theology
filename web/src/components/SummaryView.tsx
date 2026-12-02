// The AI summary of the commentaries on a Bible chapter, in the side panel's commentary section:
// written as it streams in the first time anyone asks, then saved for everyone (theo.summaries).
import { useEffect, useRef, useState } from "react";
import { errorText, streamSummary, type SummarySource } from "../api";
import { Markdown } from "./Markdown";

export function SummaryView({
  reference,
  onOpen,
  onTitle,
}: {
  reference: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
}) {
  const [text, setText] = useState("");
  const [sources, setSources] = useState<SummarySource[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const started = useRef(Date.now());

  useEffect(() => {
    let live = true;
    setText("");
    setSources(null);
    setError(null);
    setDone(false);
    started.current = Date.now();
    onTitle(`AI summary of the commentaries on ${reference}`);
    streamSummary(reference, (e) => {
      if (!live) return;
      if (e.type === "text") setText((t) => t + e.text);
      else {
        setSources(e.sources);
        setError(e.error);
        setDone(true);
      }
    }).catch((e) => live && (setError(errorText(e)), setDone(true)));
    return () => {
      live = false; // the summary carries on being written and saved on the server
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reference]);

  // one entry per commentator, each linking to its first section on the chapter
  const byName = new Map<string, SummarySource>();
  for (const s of sources ?? []) if (!byName.has(s.name)) byName.set(s.name, s);

  return (
    <div className="panel-body summary-view">
      <p className="summary-label muted small">
        A summary written by AI from the commentaries in the library. Check anything important in the commentaries
        themselves.
      </p>
      {!text && !done && (
        <p className="muted summary-writing">
          Reading the commentaries and writing a summary… This takes up to a minute the first time; after that it's
          saved for everyone.
        </p>
      )}
      {text && <Markdown text={text} onPassage={onOpen} />}
      {error && <p className="error">{error}</p>}
      {byName.size > 0 && (
        <div className="summary-sources small">
          <span className="muted">From </span>
          {[...byName.values()].map((s, i) => (
            <span key={s.id}>
              {i > 0 && <span className="muted">, </span>}
              <button className="link-btn" onClick={() => onOpen(`commentary:${s.id}`)} title={`${s.author}, ${s.work}`}>
                {s.name}
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
