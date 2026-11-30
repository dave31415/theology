import { useEffect, useRef, useState } from "react";
import { getCosts, type CostReport } from "../api";

const usd = (n: number) => `$${n.toFixed(2)}`;
const tokens = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : `${n ?? 0}`);

/** Owner only: what the API has cost, by user, purpose, model and day. */
export function UsageDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [days, setDays] = useState(7);
  const [data, setData] = useState<CostReport | null>(null);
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
    getCosts(days).then(setData).catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [open, days]);

  return (
    <dialog
      ref={ref}
      className="prefs usage"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      aria-labelledby="usage-title"
    >
      <div className="prefs-body">
        <h2 id="usage-title">Usage</h2>
        <div className="seg">
          {[1, 7, 30, 90].map((d) => (
            <label key={d} className="choice">
              <input type="radio" name="usage-days" checked={days === d} onChange={() => setDays(d)} />
              <span>{d === 1 ? "Today" : `${d} days`}</span>
            </label>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
        {!data && !error && <p className="muted">Loading…</p>}
        {data && (
          <>
            <p>
              <strong>{usd(data.total.cost)}</strong> over {data.total.calls.toLocaleString()} API calls
              {data.total.cached ? ` (${data.total.cached.toLocaleString()} replayed from Theo's cache, free)` : ""}.
              {data.total.unpriced ? <span className="error small"> {data.total.unpriced} calls used a model without a price.</span> : null}
            </p>
            <fieldset>
              <legend>By person</legend>
              <table className="usage-table">
                <thead>
                  <tr><th>Who</th><th>Cost</th><th>Questions</th><th>Per question</th></tr>
                </thead>
                <tbody>
                  {data.users.map((u) => (
                    <tr key={u.username ?? u.name}>
                      <td title={u.username ?? ""}>{u.name}</td>
                      <td>{usd(u.cost)}</td>
                      <td>{u.questions}</td>
                      <td>{u.per_question == null ? "–" : usd(u.per_question)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </fieldset>
            <fieldset>
              <legend>By purpose</legend>
              <table className="usage-table">
                <tbody>
                  {data.kinds.map((k) => (
                    <tr key={k.kind}><td>{k.label}</td><td>{usd(k.cost)}</td><td>{k.calls} calls</td></tr>
                  ))}
                </tbody>
              </table>
            </fieldset>
            <fieldset>
              <legend>By model</legend>
              <table className="usage-table">
                <tbody>
                  {data.models.map((m) => (
                    <tr key={m.model}>
                      <td>{m.model || "?"}</td>
                      <td>{usd(m.cost)}</td>
                      <td className="muted small">
                        in {tokens(m.input)} · cache {tokens(m.cache_write)} written, {tokens(m.cache_read)} read · out {tokens(m.output)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </fieldset>
            {data.speed.length > 0 && (
              <fieldset>
                <legend>Speed (average seconds per answer)</legend>
                <table className="usage-table">
                  <thead>
                    <tr><th>Kind</th><th>Total</th><th>Model</th><th>Tools</th><th>Start</th><th>Other</th><th>Turns</th></tr>
                  </thead>
                  <tbody>
                    {data.speed.map((s) => (
                      <tr key={s.kind} title={`${s.answers} answers; slowest ${Math.round(s.slowest)}s; ${s.tool_calls.toFixed(1)} tool calls`}>
                        <td>{s.label} <span className="muted small">({s.answers})</span></td>
                        <td>{s.total.toFixed(0)}s</td>
                        <td>{(s.model ?? 0).toFixed(0)}s</td>
                        <td>{s.tools.toFixed(0)}s</td>
                        <td>{s.start.toFixed(1)}s</td>
                        <td>{s.other.toFixed(0)}s</td>
                        <td>{(s.turns ?? 0).toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="muted small">Model: waiting on the API. Tools: library lookups. Start: starting the agent. Other: Claude Code's own work and the network. Answers replayed from Theo's cache are left out.</p>
              </fieldset>
            )}
            <fieldset>
              <legend>By day</legend>
              <table className="usage-table">
                <tbody>
                  {data.daily.map((d) => (
                    <tr key={d.day}><td>{d.day}</td><td>{usd(d.cost)}</td><td>{d.calls} calls</td></tr>
                  ))}
                </tbody>
              </table>
            </fieldset>
            <p className="muted small">
              Worked out from the tokens each call used, at list prices. The bill itself is on the Anthropic
              Console's Usage and Cost pages for Theo's workspace.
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
