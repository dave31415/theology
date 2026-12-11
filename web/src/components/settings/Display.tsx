import { useMe } from "../Auth";
import type { FontSize, Settings, SourcesMode, Theme } from "../../settings";

const THEMES: { id: Theme; label: string }[] = [
  { id: "system", label: "System" },
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
];
const SIZES: { id: FontSize; label: string }[] = [
  { id: "small", label: "Small" },
  { id: "medium", label: "Medium" },
  { id: "large", label: "Large" },
  { id: "xlarge", label: "Extra large" },
];
const SOURCES: { id: SourcesMode; label: string }[] = [
  { id: "collapsed", label: "Collapsed" },
  { id: "expanded", label: "Expanded" },
  { id: "hidden", label: "Hidden" },
];

/** Settings › Display. Everything here applies at once and never reaches the agent. */
export function Display({ settings, onSettings }: { settings: Settings; onSettings: (s: Partial<Settings>) => void }) {
  const me = useMe();
  const radios = <T extends string>(name: string, opts: { id: T; label: string }[], value: T, set: (v: T) => void) => (
    <div className="seg">
      {opts.map((o) => (
        <label key={o.id} className="choice">
          <input type="radio" name={name} checked={value === o.id} onChange={() => set(o.id)} />
          <span>{o.label}</span>
        </label>
      ))}
    </div>
  );
  return (
    <>
      <fieldset>
        <legend>Theme</legend>
        {radios("theme", THEMES, settings.theme, (theme) => onSettings({ theme }))}
        <p className="muted small">System matches your device: light or dark as it's set, switching when it does.</p>
      </fieldset>
      <fieldset>
        <legend>Text size</legend>
        {radios("fontsize", SIZES, settings.fontSize, (fontSize) => onSettings({ fontSize }))}
      </fieldset>
      <fieldset>
        <legend>Sources list under each answer</legend>
        {radios("sources", SOURCES, settings.sources, (sources) => onSettings({ sources }))}
      </fieldset>
      <fieldset>
        <legend>Glossary</legend>
        <label className="choice">
          <input type="checkbox" checked={settings.terms} onChange={(e) => onSettings({ terms: e.target.checked })} />
          <span>
            Underline terms with a definition{" "}
            <span className="muted small">(point at one to read it in the words of the library's authors)</span>
          </span>
        </label>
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
    </>
  );
}
