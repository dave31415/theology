import { useEffect, useRef, useState } from "react";
import { DEFAULTS, type Settings } from "../settings";
import { AboutYou } from "./settings/AboutYou";
import { Answers } from "./settings/Answers";
import { Display } from "./settings/Display";
import { PublicLinks } from "./settings/PublicLinks";

export type SettingsSection = "about" | "answers" | "display" | "public";

const SECTIONS: { id: SettingsSection; label: string; applies: string }[] = [
  { id: "about", label: "About you", applies: "Applies to new chats." },
  { id: "answers", label: "Answers", applies: "Applies to new chats, except how answers are first shown." },
  { id: "display", label: "Display", applies: "Applies at once." },
  { id: "public", label: "Public links", applies: "Pages you've shared with \"Create public link\". Anyone with a link can read it." },
];
const TAB_KEY = "theo.settingsSection";

function lastSection(): SettingsSection {
  try {
    const s = localStorage.getItem(TAB_KEY);
    if (SECTIONS.some((x) => x.id === s)) return s as SettingsSection;
  } catch {
    /* private window */
  }
  return "answers";
}

/** All of a reader's settings in one dialog: sections down the side on a computer; on a phone, a
 *  list of sections that each open with a Back button. Changes apply as they're made; Done closes.
 *  Opens on the section used last, unless `section` names one (e.g. from sign-up). */
export function SettingsDialog({
  open,
  section,
  settings,
  onSettings,
  onClose,
}: {
  open: boolean;
  section?: SettingsSection;
  settings: Settings;
  onSettings: (s: Partial<Settings>) => void;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [tab, setTab] = useState<SettingsSection>(lastSection);
  const [picking, setPicking] = useState(true); // phone: showing the list of sections

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      if (section) setTab(section);
      setPicking(!section);
      d.showModal();
    } else if (!open && d.open) d.close();
  }, [open, section]);

  const choose = (id: SettingsSection) => {
    setTab(id);
    setPicking(false);
    try {
      localStorage.setItem(TAB_KEY, id);
    } catch {
      /* not remembered */
    }
  };
  const current = SECTIONS.find((s) => s.id === tab)!;

  return (
    <dialog
      ref={ref}
      className="prefs settings-dialog"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="settings-title"
    >
      <form method="dialog" className={`settings-body ${picking ? "picking" : "reading"}`}>
        <header className="settings-head">
          <button type="button" className="link-btn settings-back" onClick={() => setPicking(true)}>
            ‹ Settings
          </button>
          <h2 id="settings-title">Settings</h2>
          <button className="btn primary">Done</button>
        </header>
        <nav className="settings-nav" role="tablist" aria-label="Settings sections">
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              type="button"
              role="tab"
              id={`settings-tab-${s.id}`}
              aria-selected={tab === s.id}
              aria-controls="settings-panel"
              className={`settings-tab ${tab === s.id ? "active" : ""}`}
              onClick={() => choose(s.id)}
            >
              {s.label}
              <span className="chev" aria-hidden="true">
                ›
              </span>
            </button>
          ))}
          <button
            type="button"
            className="link-btn settings-reset"
            onClick={() => window.confirm("Put every setting back to how Theo starts out?") && onSettings(DEFAULTS)}
          >
            Restore defaults
          </button>
        </nav>
        <section className="settings-panel" id="settings-panel" role="tabpanel" aria-labelledby={`settings-tab-${tab}`}>
          <h3>{current.label}</h3>
          <p className="muted small">{current.applies}</p>
          {tab === "about" && <AboutYou settings={settings} onSettings={onSettings} />}
          {tab === "answers" && <Answers settings={settings} onSettings={onSettings} />}
          {tab === "display" && <Display settings={settings} onSettings={onSettings} />}
          {tab === "public" && open && <PublicLinks />}
        </section>
      </form>
    </dialog>
  );
}
