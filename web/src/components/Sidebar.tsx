import type { ConversationSummary } from "../api";
import type { FontSize, Settings, Theme } from "../settings";

export function Sidebar({
  open,
  conversations,
  current,
  settings,
  onSettings,
  onOpenPrefs,
  onNewChat,
  onOpenConversation,
  onClose,
}: {
  open: boolean;
  conversations: ConversationSummary[];
  current: string | null;
  settings: Settings;
  onSettings: (s: Partial<Settings>) => void;
  onOpenPrefs: () => void;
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
          <h2 className="side-h">Display</h2>
          <label>
            Theme
            <select value={settings.theme} onChange={(e) => onSettings({ theme: e.target.value as Theme })}>
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </label>
          <label>
            Text size
            <select
              value={settings.fontSize}
              onChange={(e) => onSettings({ fontSize: e.target.value as FontSize })}
            >
              <option value="small">Small</option>
              <option value="medium">Medium</option>
              <option value="large">Large</option>
            </select>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={settings.details}
              onChange={(e) => onSettings({ details: e.target.checked })}
            />
            Show technical details
          </label>
        </div>
      </nav>
    </>
  );
}
