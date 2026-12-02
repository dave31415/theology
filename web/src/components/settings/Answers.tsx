import { useEffect, useState } from "react";
import { content } from "../../content";
import { listShelves, type Shelf } from "../../api";
import { TRADITIONS, type Lens, type Length, type Settings } from "../../settings";

const LENGTHS: { id: Length; label: string; hint: string }[] = [
  { id: "regular", label: "Regular", hint: "One to three paragraphs (the default)" },
  { id: "terse", label: "Terse", hint: "A one-paragraph summary of the regular answer" },
];

/** Settings › Answers. Length is display (which tab shows first); shelves and notes go to the agent
 *  when a chat starts; the lens isn't used yet. */
export function Answers({ settings, onSettings }: { settings: Settings; onSettings: (s: Partial<Settings>) => void }) {
  const [shelves, setShelves] = useState<Shelf[]>([]);
  const a = settings.answer;
  const p = settings.profile;

  useEffect(() => {
    listShelves().then(setShelves).catch(() => {});
  }, []);

  const setAnswer = (x: Partial<Settings["answer"]>) => onSettings({ answer: { ...a, ...x } });
  const toggleShelf = (id: string) =>
    setAnswer({ shelves: a.shelves.includes(id) ? a.shelves.filter((s) => s !== id) : [...a.shelves, id] });
  const setLens = (lens: Lens) => onSettings({ profile: { ...p, lens } });

  const own = TRADITIONS.find((t) => t.id === p.tradition);
  const hasOwn = !!own && !["other", "non-christian", "none", "unsure", "private"].includes(own.id);
  const lenses: { id: Lens; label: string; hint: string; disabled?: boolean }[] = [
    { id: "reformed", label: "Reformed theology", hint: "The library's strength: the Westminster Standards first" },
    {
      id: "own",
      label: hasOwn ? `My own tradition (${own!.label})` : "My own tradition",
      hint: !hasOwn ? "Choose your church background under About you first" : own!.reformed ? "The same as Reformed theology" : "Limited sources in the library for now",
      disabled: !hasOwn,
    },
    { id: "balanced", label: "Balanced Christianity", hint: "What Christians broadly share, with differences noted fairly" },
  ];

  return (
    <>
      <fieldset>
        <legend>Answers centre on</legend>
        {lenses.map((l) => (
          <label key={l.id} className={`choice ${l.disabled ? "disabled" : ""}`}>
            <input type="radio" name="lens" disabled={l.disabled} checked={p.lens === l.id} onChange={() => setLens(l.id)} />
            <span>
              {l.label} <span className="muted small">— {l.hint}</span>
            </span>
          </label>
        ))}
        <p className="muted small soon">Not used yet: answers are Reformed for now. You can always ask about another tradition in your question.</p>
      </fieldset>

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
        <div className="shelves">
          {shelves.map((s) => (
            <label key={s.id} className="choice">
              <input type="checkbox" checked={a.shelves.includes(s.id)} onChange={() => toggleShelf(s.id)} />
              <span>{s.name.charAt(0).toUpperCase() + s.name.slice(1)}</span>
            </label>
          ))}
        </div>
        <p className="muted small">{content.shelvesNote}</p>
      </fieldset>

      <fieldset>
        <legend>Other instructions</legend>
        <textarea
          aria-label="Other instructions"
          value={a.notes}
          maxLength={600}
          rows={3}
          placeholder="e.g. Explain technical terms. Give the Greek or Hebrew where it matters."
          onChange={(e) => setAnswer({ notes: e.target.value })}
        />
      </fieldset>
    </>
  );
}
