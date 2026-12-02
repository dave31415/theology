import type { ConversationSummary } from "../api";
import { signOut, useMe } from "./Auth";

export function Sidebar({
  open,
  conversations,
  current,
  onOpenSettings,
  onOpenSources,
  onOpenBible,
  onOpenAdmin,
  onOpenAbout,
  onOpenFeedback,
  onOpenInvite,
  onOpenUsage,
  onOpenWhatsNew,
  onNewChat,
  onOpenConversation,
  onClose,
}: {
  open: boolean;
  conversations: ConversationSummary[];
  current: string | null;
  onOpenSettings: () => void;
  onOpenSources: () => void;
  onOpenBible: () => void;
  onOpenAdmin: () => void;
  onOpenAbout: () => void;
  onOpenFeedback: () => void;
  onOpenInvite: () => void;
  onOpenUsage: () => void;
  onOpenWhatsNew: () => void;
  onNewChat: () => void;
  onOpenConversation: (name: string) => void;
  onClose: () => void;
}) {
  const me = useMe();
  return (
    <>
      {open && <div className="scrim" onClick={onClose} aria-hidden="true" />}
      <nav className={`sidebar ${open ? "open" : ""}`} aria-label="Conversations and settings">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          Theo
        </div>
        <button className="btn primary wide" onClick={onNewChat}>
          New chat
        </button>
        <button className="btn wide" onClick={onOpenBible}>
          Read the Bible
        </button>
        <h2 className="side-h">Past conversations</h2>
        <ul className="history">
          {conversations.length === 0 && <li className="muted small">None yet</li>}
          {conversations.map((c) => (
            <li key={c.name}>
              <button
                className={`history-item ${c.name === current ? "active" : ""}`}
                onClick={() => onOpenConversation(c.name)}
                title={c.title}
              >
                <span className="h-title">{c.title}</span>
                <span className="h-date">{c.date}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="settings">
          <button className="btn wide" onClick={onOpenSettings}>
            Settings…
          </button>
          <button className="btn wide" onClick={onOpenFeedback}>
            Feedback…
          </button>
          {me.auth && me.role === "owner" && (
            <button className="btn wide" onClick={onOpenAdmin}>
              Admin{me.waiting ? <span className="badge" aria-label={`${me.waiting} waiting for approval`}>{me.waiting}</span> : null}
            </button>
          )}
          {me.auth && me.role === "owner" && (
            <button className="btn wide" onClick={onOpenInvite}>
              Invite a friend…
            </button>
          )}
          <button className="btn wide" onClick={onOpenUsage}>
            {me.role === "owner" ? "Usage…" : "Your usage…"}
          </button>
          <button className="link-btn sources-link" onClick={onOpenSources}>
            Sources in the library
          </button>
          <button className="link-btn sources-link" onClick={onOpenAbout}>
            About Theo
          </button>
          <button className="link-btn sources-link" onClick={onOpenWhatsNew}>
            What's new
          </button>
          {me.auth && (
            <div className="side-user">
              <span title={me.username}>{me.name}</span>
              <button className="link-btn" onClick={signOut}>
                Sign out
              </button>
            </div>
          )}
        </div>
      </nav>
    </>
  );
}
