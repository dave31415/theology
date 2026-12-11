// AI writing from the commentaries in the library, in the side panel's commentary section:
// - SummaryView: the summary of the commentaries on a chapter, written the first time anyone asks
//   and then saved for everyone (theo.summaries);
// - HistoryNoteView: how a passage was read through the centuries, from the writers Through the
//   centuries lists (theo.scripture.history), likewise written once and saved;
// - ExplainView: a quick explanation of verses chosen in the reader, or an answer to a question
//   about them (theo.explain), with "Ask Theo in depth" for the full research answer.
import { useEffect, useState } from "react";
import { errorText, streamExplanation, streamHistoryNote, streamSummary, type SummaryEvent, type SummarySource } from "../api";
import type { ChatPrefs } from "../settings";
import { Markdown } from "./Markdown";

/** The panel target for a quick explanation. `n` makes asking the same thing again a new target. */
export const explainTarget = (ref: string, question: string, n: number) =>
  `explain:${JSON.stringify({ ref, question: question.trim(), n })}`;

export function parseExplainTarget(t: string): { ref: string; question: string } {
  return JSON.parse(t.slice(8));
}

/** Text streamed from `start`, then the commentaries it came from. */
function useStream(start: (on: (e: SummaryEvent) => void) => Promise<void>, key: string) {
  const [text, setText] = useState("");
  const [sources, setSources] = useState<SummarySource[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    let live = true;
    setText("");
    setSources(null);
    setError(null);
    setDone(false);
    start((e) => {
      if (!live) return;
      if (e.type === "text") setText((t) => t + e.text);
      else {
        setSources(e.sources);
        setError(e.error);
        setDone(true);
      }
    }).catch((e) => live && (setError(errorText(e)), setDone(true)));
    return () => {
      live = false; // a kept one carries on being written and saved on the server
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return { text, sources, error, done };
}

function Sources({ sources, onOpen }: { sources: SummarySource[] | null; onOpen: (t: string) => void }) {
  // one entry per commentator, each linking to its first section on the passage
  const byName = new Map<string, SummarySource>();
  for (const s of sources ?? []) if (!byName.has(s.name)) byName.set(s.name, s);
  if (byName.size === 0) return null;
  return (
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
  );
}

export function SummaryView({
  reference,
  onOpen,
  onTitle,
}: {
  reference: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
}) {
  useEffect(() => onTitle(`AI summary of the commentaries on ${reference}`), [reference, onTitle]);
  const { text, sources, error, done } = useStream((on) => streamSummary(reference, on), reference);
  return (
    <div className="panel-body summary-view">
      <p className="summary-label muted small">
        A summary written by AI from the commentaries in the library. Check anything important in the commentaries
        themselves.
      </p>
      {!text && !done && (
        <p className="muted summary-writing">
          Reading the commentaries and writing a summary… This takes up to half a minute the first time; after that
          it's saved for everyone.
        </p>
      )}
      {text && <Markdown text={text} onPassage={onOpen} />}
      {error && <p className="error">{error}</p>}
      <Sources sources={sources} onOpen={onOpen} />
    </div>
  );
}

export function HistoryNoteView({
  reference,
  onOpen,
  onTitle,
}: {
  reference: string;
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
}) {
  useEffect(() => onTitle(`How ${reference} has been read over time`), [reference, onTitle]);
  const { text, sources, error, done } = useStream((on) => streamHistoryNote(reference, on), reference);
  return (
    <div className="panel-body summary-view">
      <p className="summary-label muted small">
        A note written by AI from the writers in the library, era by era (Through the centuries in the Bible reader).
        Check anything important in the sources themselves.
      </p>
      {!text && !done && (
        <p className="muted summary-writing">
          Reading what the library's writers say and writing a note… This takes up to half a minute the first time;
          after that it's saved for everyone.
        </p>
      )}
      {text && <Markdown text={text} onPassage={onOpen} />}
      {error && <p className="error">{error}</p>}
      <Sources sources={sources} onOpen={onOpen} />
    </div>
  );
}

export function ExplainView({
  target,
  prefs,
  busy,
  onOpen,
  onTitle,
  onAskDeep,
}: {
  target: string;
  prefs: ChatPrefs;
  busy: boolean; // a full answer is being written, so another can't be asked yet
  onOpen: (t: string) => void;
  onTitle: (t: string) => void;
  onAskDeep: (ref: string, question: string) => void;
}) {
  const { ref, question } = parseExplainTarget(target);
  useEffect(() => onTitle(ref), [ref, onTitle]);
  const { text, sources, error, done } = useStream((on) => streamExplanation(ref, question, prefs, on), target);
  return (
    <div className="panel-body summary-view">
      {question && <p className="explain-question">{question}</p>}
      {!text && !done && <p className="muted summary-writing">Reading the commentaries on {ref}…</p>}
      {text && <Markdown text={text} onPassage={onOpen} />}
      {error && <p className="error">{error}</p>}
      <Sources sources={sources} onOpen={onOpen} />
      {done && (
        <div className="explain-deeper">
          <p className="muted small">
            A quick explanation by AI from the commentaries. For a full answer from the whole library, with sources:
          </p>
          <button
            className="btn"
            disabled={busy}
            title={busy ? "Theo is still answering" : undefined}
            onClick={() => onAskDeep(ref, question)}
          >
            Ask Theo in depth
          </button>
        </div>
      )}
    </div>
  );
}
