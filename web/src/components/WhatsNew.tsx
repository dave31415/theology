import { useEffect, useRef, useState } from "react";
import { whatsNew } from "../whatsNew";

const KEY = "theo.whatsNewSeen";
const latest = whatsNew[0]?.date ?? "";

function seen(): string {
  try {
    return localStorage.getItem(KEY) ?? "";
  } catch {
    return latest; // no storage: don't nag
  }
}

function markSeen() {
  try {
    localStorage.setItem(KEY, latest);
  } catch {
    /* ignore */
  }
}

const day = (d: string) => new Date(d + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "long" });

/** On the welcome screen: one folded line, closed until opened, while this browser has changes
 *  it hasn't seen. The ✕ dismisses it until there is something newer. */
export function WhatsNewCard({ onOpenAll }: { onOpenAll: () => void }) {
  const [show, setShow] = useState(() => latest !== "" && seen() < latest);
  if (!show) return null;
  const since = seen();
  const fresh = whatsNew.filter((e) => e.date > since).slice(0, 2);
  const count = fresh.reduce((n, e) => n + e.items.length, 0);
  const dismiss = () => (markSeen(), setShow(false));
  return (
    <div className="whats-new-row">
      <details className="whats-new-card">
        <summary>
          <span className="new-badge">New</span>
          <strong>What's new</strong>
          <span className="muted small">
            {" "}· {count} change{count === 1 ? "" : "s"} since your last visit
          </span>
        </summary>
        {fresh.map((e) => (
          <ul key={e.date}>
            {e.items.map((i) => (
              <li key={i}>{i}</li>
            ))}
          </ul>
        ))}
        <button className="link-btn small" onClick={() => (dismiss(), onOpenAll())}>
          All changes
        </button>
      </details>
      <button className="icon-btn whats-new-dismiss" aria-label="Dismiss What's new" onClick={dismiss}>
        ✕
      </button>
    </div>
  );
}

/** Every entry, from the sidebar. */
export function WhatsNewDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      markSeen();
      d.showModal();
    }
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      className="prefs"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="whats-new-title"
    >
      <div className="prefs-body">
        <h2 id="whats-new-title">What's new</h2>
        {whatsNew.map((e) => (
          <fieldset key={e.date}>
            <legend>{day(e.date)}</legend>
            <ul className="whats-new-list">
              {e.items.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          </fieldset>
        ))}
        <div className="prefs-actions">
          <button className="btn primary" onClick={() => ref.current?.close()}>Done</button>
        </div>
      </div>
    </dialog>
  );
}
