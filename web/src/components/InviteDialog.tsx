import { useEffect, useRef, useState } from "react";
import { createInvitation } from "../api";

/** Owner only: make a one-time invitation link to send a friend. */
export function InviteDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [note, setNote] = useState("");
  const [link, setLink] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setNote("");
      setLink(null);
      setError(null);
      setCopied(false);
      d.showModal();
    }
    if (!open && d.open) d.close();
  }, [open]);

  const make = async () => {
    setError(null);
    try {
      setLink((await createInvitation(note)).link);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  const copy = async () => {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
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
            <div className="prefs-actions">
              {error && <span className="error small">{error}</span>}
              <button className="btn" onClick={() => ref.current?.close()}>Cancel</button>
              <button className="btn primary" onClick={make}>Create link</button>
            </div>
          </>
        ) : (
          <>
            <p className="muted small">
              Send this link to them. It works once, for 14 days, and they choose their own username and password.
            </p>
            <input className="text-input" readOnly value={link} onFocus={(e) => e.target.select()} />
            <div className="prefs-actions">
              <button className="btn" onClick={copy}>{copied ? "Copied" : "Copy link"}</button>
              <button className="btn primary" onClick={() => ref.current?.close()}>Done</button>
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}
