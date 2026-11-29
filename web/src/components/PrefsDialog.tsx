import { useEffect, useRef, useState } from "react";
import { listShelves, type Shelf } from "../api";
import type { Length, Settings, SourcesMode } from "../settings";

const LENGTHS: { id: Length; label: string; hint: string }[] = [
  { id: "regular", label: "Regular", hint: "One to three paragraphs (the default)" },
  { id: "terse", label: "Terse", hint: "A one-paragraph summary of the regular answer" },
];

const SOURCES: { id: SourcesMode; label: string }[] = [
  { id: "collapsed", label: "Collapsed" },
  { id: "expanded", label: "Expanded" },
  { id: "hidden", label: "Hidden" },
];

/** Answer preferences. Length, shelves and notes go to the agent when a chat starts; the Sources
 *  setting only changes how answers are shown. */
export function PrefsDialog({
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
  const ref = useRef<HTMLDialogElement>(null);
  const [shelves, setShelves] = useState<Shelf[]>([]);
  const [notes, setNotes] = useState(settings.answer.notes);
  const a = settings.answer;

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setNotes(settings.answer.notes);
      d.showModal();
    } else if (!open && d.open) d.close();
  }, [open, settings.answer.notes]);

  useEffect(() => {
    if (open && !shelves.length) listShelves().then(setShelves).catch(() => {});
  }, [open, shelves.length]);

  const setAnswer = (p: Partial<Settings["answer"]>) => onSettings({ answer: { ...a, ...p } });
  const toggleShelf = (id: string) =>
    setAnswer({ shelves: a.shelves.includes(id) ? a.shelves.filter((s) => s !== id) : [...a.shelves, id] });

  return (
    <dialog
      ref={ref}
      className="prefs"
      onClose={() => {
        if (notes !== a.notes) setAnswer({ notes });
        onClose();
      }}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="prefs-title"
    >
      <form method="dialog" className="prefs-body">
        <h2 id="prefs-title">Answer preferences</h2>
        <fieldset>
          <legend>Show answers as</legend>
          {LENGTHS.map((l) => (
            <label key={l.id} className="choice">
              <input type="radio" name="length" checked={settings.length === l.id} onChange={() => onSettings({ length: l.id })} />
              <span>
                {l.label} <span className="muted small">— {l.hint}</span>
              </span>
            </label>
          ))}
          <p className="muted small">
            Every answer has Terse and Regular tabs, and a Go deeper tab for a thorough look (slower and dearer).
          </p>
        </fieldset>

        <fieldset>
          <legend>Give more attention to</legend>
          <p className="muted small">This and the instructions below apply to new chats.</p>
          <div className="shelves">
            {shelves.map((s) => (
              <label key={s.id} className="choice">
                <input type="checkbox" checked={a.shelves.includes(s.id)} onChange={() => toggleShelf(s.id)} />
                <span>{s.name.charAt(0).toUpperCase() + s.name.slice(1)}</span>
              </label>
            ))}
          </div>
          <p className="muted small">
            Scripture and the Westminster Standards still come first; these shelves are searched as well.
          </p>
        </fieldset>

        <fieldset>
          <legend>Other instructions</legend>
          <textarea
            value={notes}
            maxLength={600}
            rows={3}
            placeholder="e.g. Explain technical terms. Give the Greek or Hebrew where it matters."
            onChange={(e) => setNotes(e.target.value)}
            onBlur={() => notes !== a.notes && setAnswer({ notes })}
          />
        </fieldset>

        <fieldset>
          <legend>Sources list</legend>
          <div className="seg">
            {SOURCES.map((s) => (
              <label key={s.id} className="choice">
                <input type="radio" name="sources" checked={settings.sources === s.id} onChange={() => onSettings({ sources: s.id })} />
                <span>{s.label}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="prefs-actions">
          <button className="btn primary">Done</button>
        </div>
      </form>
    </dialog>
  );
}
