// The owner's admin page: Needs attention (always at the top: what is waiting for the owner, each
// a link to where it is dealt with), then three tabs: People, Activity and Settings.
import { useCallback, useEffect, useRef, useState } from "react";
import { getAttention, markSeen, type AttentionReport, type Seen } from "../../api";
import { ActivityTab } from "./ActivityTab";
import { needs, type AdminTab, type Need } from "./attention";
import { PeopleTab } from "./PeopleTab";
import { SettingsTab } from "./SettingsTab";

const TABS: { key: AdminTab; label: string }[] = [
  { key: "people", label: "People" },
  { key: "activity", label: "Activity" },
  { key: "settings", label: "Settings" },
];
const TAB_KEY = "theo.adminTab"; // the tab last open, for next time
/** What looking at each tab counts as having seen (src/theo/attention.py). */
const SEES: Record<AdminTab, Seen[]> = { people: ["locked", "flagged", "signins", "signups"], activity: ["answers"], settings: [] };
const WEEK = 7 * 86400_000; // the counts go back a week at most

function savedTab(): AdminTab {
  const t = localStorage.getItem(TAB_KEY);
  return t === "activity" || t === "settings" ? t : "people";
}

/** Scroll to a section once its tab has drawn it (sections load their data first). */
function scrollToWhenThere(id: string, tries = 30) {
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  else if (tries > 0) setTimeout(() => scrollToWhenThere(id, tries - 1), 50);
}

export function AdminView({
  onInvite,
  onChanged,
  onOpenLinks,
}: {
  onInvite: () => void;
  onChanged: () => void; // what needs the owner may have changed: the Admin button's count
  onOpenLinks: () => void; // the page listing every public link
}) {
  const [tab, setTab] = useState<AdminTab>(savedTab);
  const [report, setReport] = useState<AttentionReport | null>(null);
  // What was new when the page opened: still marked new on this visit after being looked at.
  const [arrived, setArrived] = useState<AttentionReport | null>(null);
  const marked = useRef(new Set<Seen>());

  const refresh = useCallback(() => {
    getAttention()
      .then((r) => {
        setReport(r);
        setArrived((a) => a ?? r);
      })
      .catch(() => {});
  }, []);
  useEffect(refresh, [refresh]);

  const changed = useCallback(() => {
    refresh();
    onChanged();
  }, [refresh, onChanged]);

  useEffect(() => {
    localStorage.setItem(TAB_KEY, tab);
  }, [tab]);

  // Looking at a tab marks what it shows as seen, once the counts have arrived.
  useEffect(() => {
    if (!arrived) return;
    const todo = SEES[tab].filter((w) => arrived[w] > 0 && !marked.current.has(w));
    if (!todo.length) return;
    todo.forEach((w) => marked.current.add(w));
    Promise.all(todo.map(markSeen))
      .then(() => changed())
      .catch(() => {});
  }, [tab, arrived, changed]);

  const go = (n: Need) => {
    setTab(n.tab);
    scrollToWhenThere(n.anchor);
  };

  // Waiting and feedback are live; the "since you looked" ones are as they were on arriving.
  const shownNeeds = report && arrived ? needs({ ...arrived, waiting: report.waiting, feedback: report.feedback }) : [];
  const weekAgo = new Date(Date.now() - WEEK).toISOString();
  const since = (w: Seen) => (arrived ? [arrived.seen[w], weekAgo].sort()[1] : undefined);
  const count = (t: AdminTab) => shownNeeds.filter((n) => n.tab === t).reduce((a, n) => a + n.n, 0);

  return (
    <div className="admin">
      <h1 className="admin-title">Admin</h1>

      <div className={`admin-attention ${shownNeeds.length ? "on" : ""}`} role="status">
        <strong>Needs attention</strong>
        {!report ? (
          <span className="muted small">Looking…</span>
        ) : shownNeeds.length === 0 ? (
          <span className="muted small">✓ Nothing needs you.</span>
        ) : (
          <ul>
            {shownNeeds.map((n) => (
              <li key={n.key}>
                <button className="link-btn" onClick={() => go(n)}>
                  {n.text}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="admin-tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            className={`admin-tab ${tab === t.key ? "on" : ""}`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
            {count(t.key) > 0 && <span className="badge">{count(t.key)}</span>}
          </button>
        ))}
      </div>

      <div role="tabpanel" className="admin-panel">
        {tab === "people" ? (
          <PeopleTab
            onInvite={onInvite}
            onChanged={changed}
            since={{ signins: since("signins"), signups: since("signups"), locked: since("locked"), flagged: since("flagged") }}
          />
        ) : tab === "activity" ? (
          <ActivityTab onChanged={changed} onOpenLinks={onOpenLinks} since={since("answers")} />
        ) : (
          <SettingsTab />
        )}
      </div>
    </div>
  );
}
