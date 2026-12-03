// "Create public link" under an answer: after a look at the questions it will hold, a page anyone
// with the link can read (theo.public), to share. It holds the conversation up to this answer (or
// this answer alone), as the server's transcript has it, not text from this page. A link already
// made under this answer is looked up on the server, so it's shown whenever the answer is: after
// the Bible reader, a reload, a restart, or in a conversation reopened later. A reader's links are
// all listed in Settings › Public links.
import { useEffect, useState } from "react";
import {
  createPublicLink,
  errorText,
  existingPublicLink,
  forgetPublicLinks,
  previewPublicLink,
  unpublish,
  type PublicLinkMade,
} from "../api";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "confirm"; questions: string[] }
  | { kind: "working" }
  | { kind: "removed" };

export function PublicLink({
  conversation,
  question,
  extended,
  terse,
}: {
  conversation: string;
  question: string;
  extended: boolean; // showing Go deeper's version: publish that
  terse: boolean; // showing the terse summary: the Regular answer is published
}) {
  const [state, setState] = useState<State>({ kind: "idle" });
  const [made, setMade] = useState<PublicLinkMade | null>(null);
  const onMade = (link: PublicLinkMade | null) => {
    forgetPublicLinks(conversation);
    setMade(link);
  };
  useEffect(() => {
    let live = true;
    existingPublicLink(conversation, question)
      .then((link) => live && link && setMade(link))
      .catch(() => {}); // no link shown: one can be made again (the server gives back the same)
    return () => {
      live = false;
    };
  }, [conversation, question]);
  const [earlier, setEarlier] = useState(true);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = async () => {
    setState({ kind: "loading" });
    setError(null);
    try {
      const { questions } = await previewPublicLink(conversation, question);
      setEarlier(true);
      setState({ kind: "confirm", questions });
    } catch (e) {
      setError(errorText(e));
      setState({ kind: "idle" });
    }
  };
  const create = async (withEarlier: boolean) => {
    setState({ kind: "working" });
    setError(null);
    try {
      const r = await createPublicLink(conversation, question, withEarlier, extended);
      setCopied(false);
      onMade({ key: r.key, url: r.url });
      setState({ kind: "idle" });
    } catch (e) {
      setError(errorText(e));
      setState({ kind: "idle" });
    }
  };
  const copy = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      /* the link is shown to copy by hand */
    }
  };
  const remove = async (key: string) => {
    try {
      await unpublish(key);
      onMade(null);
      setState({ kind: "removed" });
    } catch (e) {
      setError(errorText(e));
    }
  };

  if (made)
    return (
      <div className="public-link">
        <div className="public-made small">
          <span className="muted">Public link: </span>
          <a href={made.url} target="_blank" rel="noreferrer">
            {made.url}
          </a>
          <span className="public-actions">
            <button className="link-btn small" onClick={() => copy(made.url)}>
              {copied ? "Copied" : "Copy"}
            </button>
            <button className="link-btn small" onClick={() => remove(made.key)}>
              Unpublish
            </button>
          </span>
        </div>
        {error && <p className="error small">{error}</p>}
      </div>
    );

  return (
    <div className="public-link">
      {(state.kind === "idle" || state.kind === "removed") && (
        <>
          {state.kind === "removed" && <span className="muted small">Unpublished: that link no longer works. </span>}
          <button className="link-btn small" onClick={start}>
            Create public link
          </button>
        </>
      )}
      {state.kind === "loading" && <span className="muted small">One moment…</span>}
      {state.kind === "confirm" && (
        <div className="public-confirm">
          <p className="small">
            {state.questions.length > 1 && earlier ? "This conversation" : "This question and its answer"} will be on
            a page anyone with the link can read{terse ? " (with the Regular version of the answer)" : ""}. Your name
            isn't shown. Check the {state.questions.length > 1 && earlier ? "questions" : "question"} for anything
            personal:
          </p>
          <ol className="public-questions">
            {state.questions.map((q, i) => (
              <li key={i} className={i < state.questions.length - 1 && !earlier ? "left-out" : ""}>
                {q}
              </li>
            ))}
          </ol>
          {state.questions.length > 1 && (
            <label className="public-earlier small">
              <input type="checkbox" checked={earlier} onChange={(e) => setEarlier(e.target.checked)} /> Include the{" "}
              {state.questions.length === 2 ? "earlier question" : `${state.questions.length - 1} earlier questions`} in
              this conversation
            </label>
          )}
          <div className="public-actions">
            <button className="btn primary small" onClick={() => create(earlier)}>
              Create link
            </button>
            <button className="link-btn small" onClick={() => setState({ kind: "idle" })}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {state.kind === "working" && <span className="muted small">Creating the link…</span>}
      {error && <p className="error small">{error}</p>}
    </div>
  );
}
