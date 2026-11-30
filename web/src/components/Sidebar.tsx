import type { ConversationSummary } from "../api";

export function Sidebar({
  open,
  conversations,
  current,
  onOpenPrefs,
  onOpenDisplay,
  onOpenSources,
  onOpenFeedback,
  onNewChat,
  onOpenConversation,
  onClose,
}: {
  open: boolean;
  conversations: ConversationSummary[];
  current: string | null;
  onOpenPrefs: () => void;
  onOpenDisplay: () => void;
  onOpenSources: () => void;
  onOpenFeedback: () => void;
  onNewChat: () => void;
  onOpenConversation: (name: string) => void;
  onClose: () => void;
}) {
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
          <button className="btn wide" onClick={onOpenPrefs}>
            Answer preferences…
          </button>
          <button className="btn wide" onClick={onOpenDisplay}>
            Display…
          </button>
          <button className="btn wide" onClick={onOpenFeedback}>
            Feedback…
          </button>
          <button className="link-btn sources-link" onClick={onOpenSources}>
            Sources in the library
          </button>
        </div>
      </nav>
    </>
  );
}
