import type { ConversationHit, ConversationSummary } from "../api";
import { signOut, useMe } from "./Auth";
import { ConversationSearch } from "./ConversationSearch";

export function Sidebar({
  open,
  collapsed,
  onCollapse,
  conversations,
  current,
  onOpenSettings,
  onOpenSources,
  onOpenGlossary,
  onOpenBible,
  onOpenJournal,
  onOpenAdmin,
  onOpenAbout,
  onOpenFeedback,
  onOpenUsage,
  onOpenWhatsNew,
  onNewChat,
  onOpenConversation,
  onOpenHit,
  onClose,
}: {
  open: boolean;
  /** Desktop only: shown as a narrow rail of buttons, to give the chat and side panel more room. */
  collapsed: boolean;
  onCollapse: (collapsed: boolean) => void;
  conversations: ConversationSummary[];
  current: string | null;
  onOpenSettings: () => void;
  onOpenSources: () => void;
  onOpenGlossary: () => void;
  onOpenBible: () => void;
  onOpenJournal: () => void;
  onOpenAdmin: () => void;
  onOpenAbout: () => void;
  onOpenFeedback: () => void;
  onOpenUsage: () => void;
  onOpenWhatsNew: () => void;
  onNewChat: () => void;
  onOpenConversation: (name: string) => void;
  /** A search result: the conversation, opened at the question that matched. */
  onOpenHit: (hit: ConversationHit) => void;
  onClose: () => void;
}) {
  const me = useMe();
  return (
    <>
      {open && <div className="scrim" onClick={onClose} aria-hidden="true" />}
      {collapsed && (
        <nav className="rail" aria-label="Menu (collapsed)">
          <button className="rail-btn" onClick={() => onCollapse(false)} title="Show the sidebar" aria-label="Show the sidebar">
            »
          </button>
          <span className="brand-mark rail-mark" aria-hidden="true" />
          <button className="rail-btn" onClick={onNewChat} title="New chat" aria-label="New chat">
            +
          </button>
          <button className="rail-btn" onClick={onOpenBible} title="Read the Bible" aria-label="Read the Bible">
            📖
          </button>
          <button className="rail-btn rail-end" onClick={onOpenSettings} title="Settings" aria-label="Settings">
            ⚙
          </button>
          {me.auth && (
            <button className="rail-btn" onClick={signOut} title={`Sign out (${me.name})`} aria-label="Sign out">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                   strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
            </button>
          )}
        </nav>
      )}
      <nav className={`sidebar ${open ? "open" : ""}`} aria-label="Conversations and settings">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          Theo
          <button className="collapse-btn" onClick={() => onCollapse(true)} title="Hide the sidebar" aria-label="Hide the sidebar">
            «
          </button>
        </div>
        <button className="btn primary wide" onClick={onNewChat}>
          New chat
        </button>
        <button className="btn wide" onClick={onOpenBible}>
          Read the Bible
        </button>
        <button className="btn wide" onClick={onOpenJournal}>
          My journal
        </button>
        <h2 className="side-h">Past conversations</h2>
        <ConversationSearch current={current} onOpen={onOpenHit}>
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
        </ConversationSearch>
        <div className="settings">
          <button className="btn wide" onClick={onOpenSettings}>
            Settings
          </button>
          <button className="btn wide" onClick={onOpenFeedback}>
            Feedback
          </button>
          {me.auth && me.role === "owner" && (
            <button className="btn wide" onClick={onOpenAdmin}>
              Admin
              {me.attention?.total ? (
                <span className="badge" aria-label={`${me.attention.total} need${me.attention.total === 1 ? "s" : ""} your attention`}>
                  {me.attention.total}
                </span>
              ) : null}
            </button>
          )}
          {/* the owner's invitations and usage are on the admin page (none without sign-in) */}
          {!(me.auth && me.role === "owner") && (
            <button className="btn wide" onClick={onOpenUsage}>
              {me.role === "owner" ? "Usage" : "Your usage"}
            </button>
          )}
          <button className="link-btn sources-link" onClick={onOpenSources}>
            Sources in the library
          </button>
          <button className="link-btn sources-link" onClick={onOpenGlossary}>
            Glossary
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
