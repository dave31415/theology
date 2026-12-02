import { AUDIENCES, TRADITIONS, type Profile, type Settings } from "../../settings";

/** Settings › About you: who the reader is. Kept on its own so the sign-up flow can reuse it. Not
 *  used in answers yet. */
export function AboutYou({ settings, onSettings }: { settings: Settings; onSettings: (s: Partial<Settings>) => void }) {
  const p = settings.profile;
  const set = (x: Partial<Profile>) => onSettings({ profile: { ...p, ...x } });
  return (
    <>
      <p className="muted small soon">
        Theo doesn't use this yet. Soon it will shape answers to you: how they're explained, and what they
        take for granted.
      </p>
      <fieldset>
        <legend>Which describes you best?</legend>
        {AUDIENCES.map((a) => (
          <label key={a.id} className="choice">
            <input type="radio" name="audience" checked={p.audience === a.id} onChange={() => set({ audience: a.id })} />
            <span>{a.label}</span>
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend>Your church background</legend>
        <select className="text-input" aria-label="Your church background" value={p.tradition} onChange={(e) => set({ tradition: e.target.value })}>
          <option value="">Choose…</option>
          {TRADITIONS.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
        <p className="muted small">Optional. It's used only to shape your own answers.</p>
      </fieldset>
    </>
  );
}
