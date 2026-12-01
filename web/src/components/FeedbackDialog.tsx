import { useEffect, useRef, useState } from "react";
import { listMyFeedback, type FeedbackItem } from "../api";

const LABELS: Record<string, string> = {
  suggestion: "Suggestion", feature: "Feature request", problem: "Something went wrong",
  content: "Wrong or missing content", other: "Other", answer: "On an answer",
};
const when = (at: string) => new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

/** Everything this reader has sent, newest first. */
function MyFeedback({ onBack }: { onBack: () => void }) {
  const [items, setItems] = useState<FeedbackItem[] | null>(null);
  useEffect(() => {
    listMyFeedback().then(setItems).catch(() => setItems([]));
  }, []);
  return (
    <div className="prefs-body">
      <h2>Your feedback</h2>
      {!items && <p className="muted">Loading…</p>}
      {items && items.length === 0 && <p className="muted">You haven't sent any feedback yet.</p>}
      {items && items.length > 0 && (
        <ul className="my-feedback">
          {items.map((i) => (
            <li key={i.id}>
              <div className="muted small">
                {when(i.at)} · {LABELS[i.kind] ?? i.kind}
                {i.rating ? ` · ${/^[1-5]$/.test(i.rating) ? `rated ${i.rating} of 5` : i.rating === "up" ? "helpful" : "not helpful"}` : ""}
              </div>
              {i.question && <div className="small"><em>{i.question}</em></div>}
              {i.text && <div>{i.text}</div>}
            </li>
          ))}
        </ul>
      )}
      <div className="prefs-actions">
        <button type="button" className="btn" onClick={onBack}>Back</button>
      </div>
    </div>
  );
}

const KINDS = [
  { id: "suggestion", label: "Suggestion" },
  { id: "feature", label: "New feature request" },
  { id: "problem", label: "Something went wrong" },
  { id: "content", label: "Wrong or missing content" },
  { id: "other", label: "Other" },
];

export type FeedbackContext = { question: string; answer: string; conversation: string | null };

/** Feedback for the developers, in a dialog like Answer preferences. It can carry the current
 *  question and answer, so a report about an answer has its context. */
export function FeedbackDialog({
  open,
  context,
  onClose,
}: {
  open: boolean;
  context: FeedbackContext | null;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [kind, setKind] = useState("suggestion");
  const [text, setText] = useState("");
  const [include, setInclude] = useState(true);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [mine, setMine] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setState("idle");
      setMine(false);
      d.showModal();
    } else if (!open && d.open) d.close();
  }, [open]);

  const send = async () => {
    if (!text.trim()) return;
    setState("sending");
    try {
      const r = await fetch("/api/feedback", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ kind, text, context: include && context ? context : null }),
      });
      if (!r.ok) throw new Error(r.statusText);
      setState("sent");
      setText("");
      setTimeout(() => ref.current?.close(), 1200);
    } catch {
      setState("error");
    }
  };

  return (
    <dialog
      ref={ref}
      className="prefs"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="feedback-title"
    >
      {mine ? (
        <MyFeedback onBack={() => setMine(false)} />
      ) : (
      <form
        className="prefs-body"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <h2 id="feedback-title">Feedback</h2>
        <p className="muted small">
          Suggestions and problems go to the people who maintain Theo.{" "}
          <button type="button" className="link-btn small" onClick={() => setMine(true)}>
            See what you've sent
          </button>
        </p>
        <fieldset>
          <legend>About</legend>
          <div className="seg">
            {KINDS.map((k) => (
              <label key={k.id} className="choice">
                <input type="radio" name="kind" checked={kind === k.id} onChange={() => setKind(k.id)} />
                <span>{k.label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Your feedback</legend>
          <textarea
            value={text}
            rows={5}
            maxLength={4000}
            placeholder="What would you like to see, or what went wrong?"
            onChange={(e) => setText(e.target.value)}
            autoFocus
          />
        </fieldset>
        {context && (
          <label className="choice">
            <input type="checkbox" checked={include} onChange={(e) => setInclude(e.target.checked)} />
            <span>
              Include my current question and answer{" "}
              <span className="muted small">(“{context.question.slice(0, 60)}{context.question.length > 60 ? "…" : ""}”)</span>
            </span>
          </label>
        )}
        <div className="prefs-actions">
          {state === "sent" && <span className="muted small">Thank you, sent.</span>}
          {state === "error" && <span className="error small">Couldn't send it. Try again?</span>}
          <button type="button" className="btn" onClick={() => ref.current?.close()}>
            Cancel
          </button>
          <button type="submit" className="btn primary" disabled={!text.trim() || state === "sending"}>
            {state === "sending" ? "Sending…" : "Send"}
          </button>
        </div>
      </form>
      )}
    </dialog>
  );
}
