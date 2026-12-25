import { useEffect, useRef, useState } from "react";
import { createInvitation } from "../api";
import { content } from "../content";

/** The invitation message with the link, the site's address and the link's lifetime filled in. */
function message(link: string, days: number, questions: number | null): string {
  const site = new URL(link).origin;
  return content.inviteMessage
    .replace("{link}", link)
    .replace("{site}", site)
    .replace("{days}", String(days))
    .replace("{questions}", questions == null ? "unlimited" : String(questions));
}

/** Owner only: make a one-time invitation link to send a friend. */
export function InviteDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [note, setNote] = useState("");
  const [abroad, setAbroad] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setNote("");
      setAbroad(false);
      setLink(null);
      setText("");
      setError(null);
      setCopied(false);
      d.showModal();
    }
    if (!open && d.open) d.close();
  }, [open]);

  const make = async () => {
    setError(null);
    try {
      const inv = await createInvitation(note, abroad);
      const url = window.location.origin + inv.path;   // this site's own address, as the browser sees it
      setLink(url);
      setText(message(url, inv.days, inv.daily_questions));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  const [copied2, setCopied2] = useState<"message" | "link" | null>(null);
  const copy = async (what: "message" | "link") => {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(what === "message" ? text : link);
      setCopied(true);
      setCopied2(what);
    } catch {
      /* select it by hand */
    }
  };

  return (
    <dialog
      ref={ref}
      className="prefs"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="invite-title"
    >
      <div className="prefs-body">
        <h2 id="invite-title">Invite a friend</h2>
        {!link ? (
          <>
            <fieldset>
              <legend>Who is it for?</legend>
              <input className="text-input" value={note} onChange={(e) => setNote(e.target.value)}
                     placeholder="e.g. John Smith (for your own reference)" autoFocus />
            </fieldset>
            <label className="choice">
              <input type="checkbox" checked={abroad} onChange={(e) => setAbroad(e.target.checked)} />
              <span>
                Allow from outside the US{" "}
                <span className="muted small">(otherwise they can join and sign in only from the US)</span>
              </span>
            </label>
            <div className="prefs-actions">
              {error && <span className="error small">{error}</span>}
              <button className="btn" onClick={() => ref.current?.close()}>Cancel</button>
              <button className="btn primary" onClick={make}>Create link</button>
            </div>
          </>
        ) : (
          <>
            <p className="muted small">
              Send this to them by text or email; edit it as you like. The link works once, for 14 days, and they
              choose their own username and password.
            </p>
            <textarea className="invite-message" rows={9} value={text} onChange={(e) => setText(e.target.value)} />
            <div className="prefs-actions">
              <button className="btn" onClick={() => copy("link")}>{copied && copied2 === "link" ? "Link copied" : "Copy link only"}</button>
              <button className="btn primary" onClick={() => copy("message")}>{copied && copied2 === "message" ? "Message copied" : "Copy message"}</button>
              <button className="btn" onClick={() => ref.current?.close()}>Done</button>
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}
