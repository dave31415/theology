// A reminder for the owner, away from the admin page, when something needs them: people waiting
// for approval, new feedback, answers that went wrong, sign-in problems or sign-ups. "Later" puts
// it away until something changes; it doesn't come back for the same things in this browser tab.
import { useEffect, useState } from "react";
import type { Attention } from "../../api";
import { needsSentence, signature } from "./attention";

const DISMISSED = "theo.reminderDismissed";
const EVERY_MS = 5 * 60_000; // how often to ask the server again while Theo is open

export function AdminReminder({
  attention,
  hidden,
  onOpen,
  onRefresh,
}: {
  attention: Attention | undefined;
  hidden: boolean; // on the admin page already
  onOpen: () => void;
  onRefresh: () => void; // fetch what needs the owner again (useRefreshMe)
}) {
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem(DISMISSED) ?? "");

  useEffect(() => {
    const t = setInterval(onRefresh, EVERY_MS);
    const back = () => document.visibilityState === "visible" && onRefresh();
    document.addEventListener("visibilitychange", back);
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", back);
    };
  }, [onRefresh]);

  if (!attention || attention.total === 0 || hidden) return null;
  const sig = signature(attention);
  if (sig === dismissed) return null;
  const later = () => {
    sessionStorage.setItem(DISMISSED, sig);
    setDismissed(sig);
  };
  return (
    <div className="admin-reminder" role="status">
      <div>
        <strong>Needs your attention</strong>
        <div className="small">{needsSentence(attention)}.</div>
      </div>
      <div className="admin-reminder-actions">
        <button
          className="btn primary"
          onClick={() => {
            later();
            onOpen();
          }}
        >
          Open Admin
        </button>
        <button className="btn" onClick={later}>
          Later
        </button>
      </div>
    </div>
  );
}
