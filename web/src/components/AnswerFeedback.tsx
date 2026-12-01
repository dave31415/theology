import { useEffect, useState } from "react";
import { listAnswerFeedback, sendAnswerFeedback, type FeedbackItem } from "../api";

/** How useful an answer was, 1-5, with the word shown on hover. */
export const SCALE: [string, string][] = [
  ["1", "Not useful"],
  ["2", "A little useful"],
  ["3", "Somewhat useful"],
  ["4", "Useful"],
  ["5", "Very useful"],
];

const when = (at: string) => new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short" });

/** Under an answer: helpful or not, comments, and what the reader has already said about it. */
export function AnswerFeedback({ question, answer, conversation }: { question: string; answer: string; conversation: string | null }) {
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [writing, setWriting] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    let live = true;
    listAnswerFeedback(question, conversation)
      .then((f) => live && setItems(f))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [question, conversation]);

  const send = async (f: { rating?: string; text?: string }) => {
    setSending(true);
    setError(null);
    try {
      const item = await sendAnswerFeedback({ question, answer: answer.slice(0, 4000), conversation, ...f });
      setItems((xs) => [...xs, item]);
      setWriting(false);
      setText("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSending(false);
    }
  };
  const rated = items.find((i) => i.rating)?.rating ?? null;

  return (
    <div className="answer-feedback">
      <div className="af-row">
        <span className="muted small">{rated ? "Thanks for rating it." : "How useful was this answer?"}</span>
        <span className="af-scale" role="group" aria-label="How useful, from 1 (not useful) to 5 (very useful)">
          {SCALE.map(([n, label]) => (
            <button key={n} className={`af-btn ${rated === n ? "on" : ""}`} title={label} aria-label={`${n}: ${label}`}
                    disabled={sending || rated !== null} onClick={() => send({ rating: n })}>
              {n}
            </button>
          ))}
        </span>
        {!rated && <span className="muted small af-legend">1 = not useful, 5 = very useful</span>}
        {!writing && (
          <button className="link-btn small" onClick={() => setWriting(true)}>
            {items.some((i) => i.text) ? "Add more" : "Add a comment"}
          </button>
        )}
      </div>
      {items.some((i) => i.text) && (
        <ul className="af-mine" aria-label="Your feedback on this answer">
          {items
            .filter((i) => i.text)
            .map((i) => (
              <li key={i.id}>
                <span className="muted small">{when(i.at)}: </span>
                {i.text}
              </li>
            ))}
        </ul>
      )}
      {writing && (
        <div className="af-write">
          <textarea rows={3} maxLength={4000} autoFocus value={text} onChange={(e) => setText(e.target.value)}
                    placeholder="What was good, missing or wrong in this answer?" />
          <div className="af-actions">
            {error && <span className="error small">{error}</span>}
            <button className="btn" onClick={() => (setWriting(false), setText(""))}>Cancel</button>
            <button className="btn primary" disabled={!text.trim() || sending} onClick={() => send({ text })}>
              {sending ? "Sending…" : "Send"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
