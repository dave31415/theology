// The admin page's Settings tab: the limits and the site's address, everything about Theo the
// owner may change while it runs (kept in app.db, never in environment variables).
import { useEffect, useState } from "react";
import { errorText, getAdminSettings, putAdminSettings, type AdminSettings, type Limit } from "../../api";
import { Section } from "./Section";

/** Limits on Theo as a whole, rather than on each reader (src/theo/accounts/site.py LIMITS). */
const SERVER = new Set(["signups_per_address", "signups_per_day", "max_active"]);

export function SettingsTab() {
  const [s, setS] = useState<AdminSettings | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [check, setCheck] = useState("new");
  const [site, setSite] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const show = (d: AdminSettings) => {
    setS(d);
    setValues(Object.fromEntries(d.limits.map((l) => [l.key, String(l.value)])));
    setSite(d.site_url);
    setCheck(d.second_check);
  };
  useEffect(() => {
    getAdminSettings()
      .then((d) => {
        // the first visit fills in the site's address from this browser (for `theo invite`)
        if (!d.site_url) return putAdminSettings({ site_url: window.location.origin });
        return d;
      })
      .then(show)
      .catch((e) => setError(errorText(e)));
  }, []);
  if (!s) return error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>;
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const limits: Record<string, number> = {};
    for (const l of s.limits) {
      const v = values[l.key]?.trim();
      if (!/^\d+$/.test(v ?? "")) return setError(`${l.label}: a whole number, please.`);
      limits[l.key] = Number(v);
    }
    try {
      show(await putAdminSettings({ limits, site_url: site, second_check: check }));
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (err) {
      setError(errorText(err));
    }
  };
  const field = (l: Limit) => (
    <label key={l.key} className="admin-setting">
      <span className="admin-setting-name">{l.label}</span>
      <input
        className="admin-limit"
        inputMode="numeric"
        value={values[l.key] ?? ""}
        onChange={(e) => setValues((v) => ({ ...v, [l.key]: e.target.value }))}
      />
      <span className="muted small admin-setting-help">
        {l.help}
        {l.value !== l.default && ` (Default ${l.default}.)`}
      </span>
    </label>
  );
  return (
    <form className="admin-settings" onSubmit={save}>
      <p className="muted small">Changes take effect straight away.</p>
      <Section title="Limits for each reader">
        <div className="admin-settings-group">{s.limits.filter((l) => !SERVER.has(l.key)).map(field)}</div>
      </Section>
      <Section title="Theo as a whole">
        <div className="admin-settings-group">
          {s.limits.filter((l) => SERVER.has(l.key)).map(field)}
          <label className="admin-setting">
            <span className="admin-setting-name">Site address</span>
            <input className="admin-site" value={site} onChange={(e) => setSite(e.target.value)} placeholder="https://…" />
            <span className="muted small admin-setting-help">
              For invitation links made with <code>theo invite</code>; filled in from your browser.
            </span>
          </label>
        </div>
      </Section>
      <Section title="Security">
        <div className="admin-settings-group">
          {!s.own_words && (
            <p className="notice-limit">
              Theo's checks on questions are using the plain wording that is public with its code, not your private
              one. To put yours in place, run deploy/push-gates.sh.
            </p>
          )}
          <label className="admin-setting">
            <span className="admin-setting-name">Second check on questions</span>
            <select value={check} onChange={(e) => setCheck(e.target.value)}>
              {Object.entries(s.second_checks).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
            <span className="muted small admin-setting-help">
              Jev checks every message for attempts to exploit Theo. This says which ones a stronger AI also reads;
              it decides, and locks the account if the attempt is clear. Your own account is treated like any other, so don't use Theo's chat to work on Theo itself.
            </span>
          </label>
        </div>
      </Section>
      <div className="admin-actions">
        <button className="btn primary">{saved ? "Saved" : "Save settings"}</button>
      </div>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
