import { useEffect, useRef, useState } from "react";
import { getMyUsage, type MyUsage } from "../api";

const usd = (n: number) => `$${n.toFixed(2)}`;

/** A reader's own usage: today's questions against their limit, and what their questions cost. */
export function MyUsageDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [days, setDays] = useState(30);
  const [data, setData] = useState<MyUsage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    setData(null);
    setError(null);
    getMyUsage(days).then(setData).catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [open, days]);

  return (
    <dialog
      ref={ref}
      className="prefs usage"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="my-usage-title"
    >
      <div className="prefs-body">
        <h2 id="my-usage-title">Your usage</h2>
        {error && <p className="error">{error}</p>}
        {!data && !error && <p className="muted">Loading…</p>}
        {data && (
          <>
            {data.quota.limit != null && (
              <fieldset>
                <legend>{data.quota.kind === "trial" ? "Your free questions" : "Today"}</legend>
                <p>
                  {data.quota.used} of {data.quota.limit} {data.quota.kind === "trial" ? "free " : ""}questions used
                  <span className="muted small">
                    {data.quota.kind === "trial"
                      ? " (after these, your account waits for approval; then you get a daily allowance)"
                      : " (each day's allowance counts the last 24 hours)"}
                  </span>
                </p>
                <div className="quota-bar" aria-hidden="true">
                  <span style={{ width: `${Math.min(100, (100 * data.quota.used) / Math.max(1, data.quota.limit))}%` }} />
                </div>
              </fieldset>
            )}
            <fieldset>
              <legend>What your questions cost</legend>
              <div className="seg">
                {[7, 30, 90].map((d) => (
                  <label key={d} className="choice">
                    <input type="radio" name="my-usage-days" checked={days === d} onChange={() => setDays(d)} />
                    <span>{d} days</span>
                  </label>
                ))}
              </div>
              <p>
                <strong>{usd(data.cost)}</strong> for {data.questions} question{data.questions === 1 ? "" : "s"}
                {data.questions ? ` (about ${usd(data.cost / data.questions)} each)` : ""}.
              </p>
              {data.kinds.length > 1 && (
                <table className="usage-table">
                  <tbody>
                    {data.kinds.map((k) => (
                      <tr key={k.label}><td>{k.label}</td><td>{usd(k.cost)}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
            </fieldset>
            <p className="muted small">
              Theo's owner covers this; you aren't charged. It's shown so you can see what a question costs: a
              follow-up in the same chat costs less than a new chat, and Go deeper costs more.
            </p>
          </>
        )}
        <div className="prefs-actions">
          <button className="btn primary" onClick={() => ref.current?.close()}>Done</button>
        </div>
      </div>
    </dialog>
  );
}
