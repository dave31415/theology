// "Create public link" under an answer: after a look at what will be public, a page anyone with
// the link can read (theo.public), to share. The server publishes the answer it recorded for that
// turn, not text from this page.
import { useState } from "react";
import { createPublicLink, errorText, unpublish } from "../api";

type State =
  | { kind: "idle" }
  | { kind: "confirm" }
  | { kind: "working" }
  | { kind: "made"; key: string; url: string; copied: boolean }
  | { kind: "removed" };

export function PublicLink({ sid, idx, question, terse }: { sid: string; idx: number; question: string; terse: boolean }) {
  const [state, setState] = useState<State>({ kind: "idle" });
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    setState({ kind: "working" });
    setError(null);
    try {
      const r = await createPublicLink(sid, idx, question);
      setState({ kind: "made", key: r.key, url: r.url, copied: false });
    } catch (e) {
      setError(errorText(e));
      setState({ kind: "idle" });
    }
  };
  const copy = async (s: Extract<State, { kind: "made" }>) => {
    try {
      await navigator.clipboard.writeText(s.url);
      setState({ ...s, copied: true });
    } catch {
      /* the link is shown to copy by hand */
    }
  };
  const remove = async (key: string) => {
    try {
      await unpublish(key);
      setState({ kind: "removed" });
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <div className="public-link">
      {state.kind === "idle" && (
        <button className="link-btn small" onClick={() => setState({ kind: "confirm" })}>
          Create public link
        </button>
      )}
      {state.kind === "confirm" && (
        <div className="public-confirm">
          <p className="small">
            This question and {terse ? "the Regular version of its answer" : "its answer"} will be on a page anyone
            with the link can read. Your name isn't shown. Check the question for anything personal:
          </p>
          <p className="public-question">{question}</p>
          <div className="public-actions">
            <button className="btn primary small" onClick={create}>
              Create link
            </button>
            <button className="link-btn small" onClick={() => setState({ kind: "idle" })}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {state.kind === "working" && <span className="muted small">Creating the link…</span>}
      {state.kind === "made" && (
        <div className="public-made small">
          <span className="muted">Public link: </span>
          <a href={state.url} target="_blank" rel="noreferrer">
            {state.url}
          </a>
          <span className="public-actions">
            <button className="link-btn small" onClick={() => copy(state)}>
              {state.copied ? "Copied" : "Copy"}
            </button>
            <button className="link-btn small" onClick={() => remove(state.key)}>
              Unpublish
            </button>
          </span>
        </div>
      )}
      {state.kind === "removed" && <span className="muted small">Unpublished: the link no longer works.</span>}
      {error && <p className="error small">{error}</p>}
    </div>
  );
}
