import { useEffect, useRef, useState } from "react";
import { whatsNew } from "../whatsNew";

const KEY = "theo.whatsNewSeen";
// What this browser has seen: the latest entry's date and how many of its lines, so a line added
// to an entry of the same day still counts as new ("2026-12-01#7").
const latest = whatsNew[0] ? `${whatsNew[0].date}#${whatsNew[0].items.length}` : "";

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

/** The lines this browser hasn't seen: whole newer entries, and lines added to the entry it last saw. */
export function unseen(entries = whatsNew, mark = seen()): { date: string; items: string[] }[] {
  const [date, n] = mark.split("#");
  const count = Number(n) || 0;
  const out = [];
  for (const e of entries) {
    if (!date || e.date > date) out.push(e);
    else if (e.date === date && e.items.length > count) out.push({ date: e.date, items: e.items.slice(0, e.items.length - count) });
  }
  return out;
}

const day = (d: string) => new Date(d + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "long" });

/** On the welcome screen: one folded line, closed until opened, while this browser has changes
 *  it hasn't seen. The ✕ dismisses it until there is something newer. */
export function WhatsNewCard({ onOpenAll }: { onOpenAll: () => void }) {
  const [show, setShow] = useState(() => unseen().length > 0);
  if (!show) return null;
  const fresh = unseen().slice(0, 2);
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
