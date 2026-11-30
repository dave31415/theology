import { useEffect, useRef } from "react";
import { useMe } from "./Auth";
import type { FontSize, Settings, Theme } from "../settings";

const THEMES: { id: Theme; label: string }[] = [
  { id: "system", label: "System" },
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
];
const SIZES: { id: FontSize; label: string }[] = [
  { id: "small", label: "Small" },
  { id: "medium", label: "Medium" },
  { id: "large", label: "Large" },
];

/** Display settings, in a dialog like Answer preferences. Changes apply at once. */
export function DisplayDialog({
  open,
  settings,
  onSettings,
  onClose,
}: {
  open: boolean;
  settings: Settings;
  onSettings: (s: Partial<Settings>) => void;
  onClose: () => void;
}) {
  const me = useMe();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    else if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="prefs"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="display-title"
    >
      <form method="dialog" className="prefs-body">
        <h2 id="display-title">Display</h2>
        <fieldset>
          <legend>Theme</legend>
          <div className="seg">
            {THEMES.map((t) => (
              <label key={t.id} className="choice">
                <input type="radio" name="theme" checked={settings.theme === t.id} onChange={() => onSettings({ theme: t.id })} />
                <span>{t.label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Text size</legend>
          <div className="seg">
            {SIZES.map((t) => (
              <label key={t.id} className="choice">
                <input
                  type="radio"
                  name="fontsize"
                  checked={settings.fontSize === t.id}
                  onChange={() => onSettings({ fontSize: t.id })}
                />
                <span>{t.label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        {me.role === "owner" && (
        <fieldset>
          <legend>Details</legend>
          <label className="choice">
            <input type="checkbox" checked={settings.details} onChange={(e) => onSettings({ details: e.target.checked })} />
            <span>
              Show technical details <span className="muted small">(tool calls, raw output and cost)</span>
            </span>
          </label>
        </fieldset>
        )}
        <div className="prefs-actions">
          <button className="btn primary">Done</button>
        </div>
      </form>
    </dialog>
  );
}
