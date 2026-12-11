// The owner's admin page: who uses Theo (approving people who signed up, daily limits, disabling,
// password resets), the sign-up question, and the way to invitations and usage.
import { useCallback, useEffect, useState } from "react";
import {
  changePerson,
  changeSummary,
  changeIntro,
  getAllIntros,
  errorText,
  getAdminSettings,
  getAllFeedback,
  getAllSummaries,
  getAnswerReport,
  getPublicPages,
  getAuthEvents,
  getPeople,
  getSignupSettings,
  resetPassword,
  putAdminSettings,
  setFeedbackDone,
  setSignupSettings,
  type AdminFeedback,
  type AdminSettings,
  type AnswerReport,
  type PublicPage,
  type SavedSummary,
  type SavedIntro,
  type AuthEvent,
  type Person,
  type SignupSettings,
} from "../api";

/** "just now", "5 min ago", "3 h ago", "2 days ago", or the date. */
export function ago(iso: string | null): string {
  if (!iso) return "never";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 30 * 86400) return `${Math.round(s / 86400)} days ago`;
  return iso.slice(0, 10);
}

const money = (n: number) => (n < 0.005 ? "–" : `$${n.toFixed(2)}`);

export function AdminView({
  onInvite,
  onUsage,
  onChanged,
  onOpenLinks,
}: {
  onInvite: () => void;
  onUsage: () => void;
  onChanged: () => void;
  onOpenLinks: () => void; // the page listing every public link
}) {
  const [people, setPeople] = useState<Person[] | null>(null);
  const [trial, setTrial] = useState(10);
  const [error, setError] = useState<string | null>(null);
  const [passwords, setPasswords] = useState<Record<number, string>>({});

  const load = useCallback(() => {
    getPeople()
      .then((d) => {
        setPeople(d.people);
        setTrial(d.trial_questions);
      })
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);

  const act = async (p: Person, change: Parameters<typeof changePerson>[1]) => {
    setError(null);
    try {
      await changePerson(p.id, change);
      load();
      onChanged(); // the sidebar's count of people waiting
    } catch (e) {
      setError(errorText(e));
    }
  };
  const reset = async (p: Person) => {
    if (!window.confirm(`Give ${p.name} a new password? They'll be signed out everywhere.`)) return;
    try {
      const pw = await resetPassword(p.id);
      setPasswords((x) => ({ ...x, [p.id]: pw }));
    } catch (e) {
      setError(errorText(e));
    }
  };

  const waiting = people?.filter((p) => p.waiting) ?? [];
  const status = (p: Person) =>
    p.disabled
      ? "Disabled"
      : p.role === "owner"
        ? "Owner"
        : p.waiting
          ? "Waiting for approval"
          : p.status === "trial"
            ? `Trial: ${p.total} of ${trial}`
            : "Approved";

  return (
    <div className="admin">
      <h1 className="admin-title">Admin</h1>
      {error && <p className="error">{error}</p>}
      {!people && !error && <p className="muted">Loading…</p>}

      {waiting.length > 0 && (
        <section className="admin-section">
          <h2>Waiting for approval</h2>
          <p className="muted small">They've used their {trial} free questions. Approve them for the daily allowance.</p>
          {waiting.map((p) => (
            <div key={p.id} className="admin-card">
              <div className="admin-card-head">
                <strong>{p.name}</strong> <span className="muted">{p.username}</span>
                <span className="muted small"> · joined {ago(p.created)} · {money(p.cost_30d)}</span>
              </div>
              {p.asked && p.asked.length > 0 && (
                <ul className="admin-asked">
                  {p.asked.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              )}
              <div className="admin-actions">
                <button className="btn primary" onClick={() => act(p, { approved: true })}>
                  Approve
                </button>
                <button className="btn" onClick={() => act(p, { disabled: true })}>
                  Disable
                </button>
              </div>
            </div>
          ))}
        </section>
      )}

      {people && (
        <section className="admin-section">
          <h2>People</h2>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Status</th>
                  <th className="num">Today</th>
                  <th className="num">All</th>
                  <th className="num">30 days</th>
                  <th className="num" title="Library searches in the last 30 days">Searches</th>
                  <th>Last seen</th>
                  <th>Daily limit</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {people.map((p) => (
                  <tr key={p.id} className={p.disabled ? "disabled" : ""}>
                    <td>
                      {p.name}
                      <div className="muted small">{p.username}</div>
                    </td>
                    <td>
                      <span className={`chip ${p.waiting ? "warn" : ""}`}>{status(p)}</span>
                    </td>
                    <td className="num">{p.today}</td>
                    <td className="num">{p.total}</td>
                    <td className="num">{money(p.cost_30d)}</td>
                    <td className="num">{p.searches_30d ?? 0}</td>
                    <td className="small">{ago(p.last_seen)}</td>
                    <td>{p.role === "owner" ? <span className="muted">none</span> : <LimitInput person={p} onSave={act} />}</td>
                    <td className="admin-row-actions">
                      {p.role !== "owner" && (
                        <>
                          {p.status === "trial" && !p.disabled && (
                            <button className="link-btn small" onClick={() => act(p, { approved: true })}>
                              Approve
                            </button>
                          )}
                          <button className="link-btn small" onClick={() => act(p, { disabled: !p.disabled })}>
                            {p.disabled ? "Enable" : "Disable"}
                          </button>
                        </>
                      )}
                      <button className="link-btn small" onClick={() => reset(p)}>
                        New password
                      </button>
                      {passwords[p.id] && (
                        <div className="admin-password small">
                          New password: <code>{passwords[p.id]}</code>
                          <div className="muted">Give it to them now; it isn't shown again.</div>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <AnswersSection />

      <FeedbackSection />

      <SummariesSection />
      <IntrosSection />

      <PublicSection onOpenAll={onOpenLinks} />

      <SignupSection />

      <SettingsSection onSaved={load} />

      <EventsSection />

      <section className="admin-section">
        <h2>Invitations and usage</h2>
        <p className="muted small">People you invite skip the free trial: they're approved from the start.</p>
        <div className="admin-actions">
          <button className="btn" onClick={onInvite}>
            Invite someone
          </button>
          <button className="btn" onClick={onUsage}>
            Usage and costs
          </button>
        </div>
      </section>
    </div>
  );
}

/** A person's daily limit: blank for the default; saved on Enter or leaving the box. */
function LimitInput({ person, onSave }: { person: Person; onSave: (p: Person, c: { limit?: number; default_limit?: boolean }) => void }) {
  const [value, setValue] = useState(person.daily_limit == null ? "" : String(person.daily_limit));
  useEffect(() => setValue(person.daily_limit == null ? "" : String(person.daily_limit)), [person.daily_limit]);
  const save = () => {
    const v = value.trim();
    if (v === (person.daily_limit == null ? "" : String(person.daily_limit))) return;
    if (v === "") onSave(person, { default_limit: true });
    else if (/^\d+$/.test(v)) onSave(person, { limit: Number(v) });
    else setValue(person.daily_limit == null ? "" : String(person.daily_limit));
  };
  return (
    <input
      className="admin-limit"
      inputMode="numeric"
      value={value}
      placeholder={`${person.default_limit ?? ""} (default)`}
      aria-label={`Daily limit for ${person.name}`}
      onChange={(e) => setValue(e.target.value)}
      onBlur={save}
      onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
    />
  );
}

const FEEDBACK_LABELS: Record<string, string> = {
  suggestion: "Suggestion",
  feature: "Feature request",
  problem: "Something went wrong",
  content: "Wrong or missing content",
  other: "Other",
  answer: "On an answer",
};

/** What readers have sent: Feedback-dialog messages and notes on answers. New ones first;
 *  "Handled" hides one (Show handled brings them back). */
function FeedbackSection() {
  const [items, setItems] = useState<AdminFeedback[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [which, setWhich] = useState<"all" | "messages" | "answers">("all");
  const [showDone, setShowDone] = useState(false);
  const [all, setAll] = useState(false);
  const load = useCallback(() => {
    getAllFeedback()
      .then((d) => setItems(d.items))
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);
  const mark = async (f: AdminFeedback, done: boolean) => {
    setItems((xs) => xs && xs.map((x) => (x.id === f.id ? { ...x, done } : x)));   // at once; the server follows
    try {
      await setFeedbackDone(f.id, done);
    } catch (e) {
      setError(errorText(e));
      load();
    }
  };
  if (!items) return error ? <p className="error">{error}</p> : null;
  const open = items.filter((f) => !f.done).length;
  const shown = items.filter(
    (f) =>
      (showDone || !f.done) &&
      (which === "all" || (which === "answers" ? f.kind === "answer" : f.kind !== "answer")),
  );
  const rows = all ? shown : shown.slice(0, 20);
  return (
    <section className="admin-section">
      <h2>
        Feedback{open > 0 && <span className="badge">{open} new</span>}
      </h2>
      <p className="muted small">
        Messages from the Feedback button, and notes on answers (how useful, and any comment). Mark
        one handled once you've dealt with it.
      </p>
      {error && <p className="error">{error}</p>}
      <div className="admin-filter-row small">
        {(["all", "messages", "answers"] as const).map((w) => (
          <button key={w} className={`chip-btn ${which === w ? "on" : ""}`} onClick={() => setWhich(w)}>
            {w === "all" ? "All" : w === "messages" ? "Messages" : "Notes on answers"}
          </button>
        ))}
        <label className="admin-filter">
          <input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} /> Show handled
        </label>
      </div>
      {shown.length === 0 && <p className="muted small">{items.length ? "Nothing new." : "No feedback yet."}</p>}
      {rows.map((f) => (
        <div key={f.id} className={`admin-card feedback-card ${f.done ? "done" : ""}`}>
          <div className="admin-card-head">
            <span className={`chip ${f.kind === "problem" || f.kind === "content" ? "warn" : ""}`}>
              {FEEDBACK_LABELS[f.kind] ?? f.kind}
            </span>{" "}
            {f.rating && /^[1-5]$/.test(f.rating) && <span className="feedback-rating">{f.rating}/5</span>}{" "}
            <strong>{f.name ?? "Someone"}</strong>
            <span className="muted small"> · {ago(f.at)}</span>
          </div>
          {f.text && <p className="feedback-text">{f.text}</p>}
          {f.question && (
            <details className="feedback-context small">
              <summary>
                On: <em>{f.question}</em>
              </summary>
              {f.answer && <p className="muted">{f.answer.length > 1200 ? f.answer.slice(0, 1200) + "…" : f.answer}</p>}
            </details>
          )}
          <div className="admin-actions">
            <button className="link-btn small" onClick={() => mark(f, !f.done)}>
              {f.done ? "Mark as new" : "Handled"}
            </button>
          </div>
        </div>
      ))}
      {shown.length > rows.length && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          Show all {shown.length}
        </button>
      )}
    </section>
  );
}

/** Public links: how many there are and how often they've been opened, the newest few, and the
 *  page listing them all (PublicLinksView). */
function PublicSection({ onOpenAll }: { onOpenAll: () => void }) {
  const [pages, setPages] = useState<PublicPage[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    getPublicPages()
      .then((d) => setPages(d.pages))
      .catch((e) => setError(errorText(e)));
  }, []);
  if (!pages) return error ? <p className="error">{error}</p> : null;
  const views = pages.reduce((n, p) => n + p.views, 0);
  const people = new Set(pages.map((p) => p.name ?? "someone")).size;
  return (
    <section className="admin-section">
      <h2>Public links</h2>
      <p className="admin-count">
        <strong>{pages.length}</strong> public link{pages.length === 1 ? "" : "s"}
        {pages.length > 0 && (
          <span className="muted">
            {" "}
            made by {people} {people === 1 ? "person" : "people"}, opened {views} time{views === 1 ? "" : "s"} in all
          </span>
        )}
      </p>
      {pages.length > 0 && (
        <ul className="admin-newest">
          {pages.slice(0, 3).map((p) => (
            <li key={p.key}>
              <a href={`/pub/${p.key}`} target="_blank" rel="noreferrer">
                {p.question}
              </a>
              <span className="muted small">
                {p.questions > 1 ? ` … up to: ${p.last}` : ""} · {ago(p.created)}
              </span>
            </li>
          ))}
        </ul>
      )}
      <button className="btn" onClick={onOpenAll}>
        See all public links
      </button>
    </section>
  );
}

/** The AI summaries of chapters' commentaries written so far: read them, withdraw one (Hide), or
 *  delete it so the next reader to ask has it written again. */
function SummariesSection() {
  const [items, setItems] = useState<SavedSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const load = useCallback(() => {
    getAllSummaries()
      .then((d) => setItems(d.summaries))
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);
  const act = async (s: SavedSummary, change: { hidden?: boolean; again?: boolean }) => {
    if (change.again && !window.confirm(`Delete the summary of ${s.book} ${s.chapter}? The next reader to ask will have a new one written.`))
      return;
    try {
      await changeSummary(s.book, s.chapter, change);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  };
  if (!items) return error ? <p className="error">{error}</p> : null;
  const rows = all ? items : items.slice(0, 10);
  return (
    <section className="admin-section">
      <h2>Commentary summaries</h2>
      <p className="muted small">
        AI summaries of a chapter's commentaries, written when a reader first asks in the Bible reader. Read them over:
        Hide withdraws one; Write again deletes it, so the next reader to ask gets a new one.
      </p>
      {error && <p className="error">{error}</p>}
      {items.length === 0 && <p className="muted small">None written yet.</p>}
      {rows.map((s) => (
        <div key={`${s.book} ${s.chapter}`} className={`admin-card ${s.hidden ? "feedback-card done" : ""}`}>
          <details>
            <summary className="admin-card-head">
              <strong>
                {s.book} {s.chapter}
              </strong>
              {s.hidden && <span className="chip warn"> Hidden</span>}
              <span className="muted small">
                {" "}
                · {s.name ?? "someone"} · {ago(s.created)} · from {[...new Set(s.sources.map((x) => x.name))].join(", ")}
              </span>
            </summary>
            <div className="summary-preview">{s.text}</div>
          </details>
          <div className="admin-actions">
            <button className="link-btn small" onClick={() => act(s, { hidden: !s.hidden })}>
              {s.hidden ? "Show again" : "Hide"}
            </button>
            <button className="link-btn small" onClick={() => act(s, { again: true })}>
              Write again
            </button>
          </div>
        </div>
      ))}
      {items.length > rows.length && (
        <button className="link-btn small" onClick={() => setAll(true)}>
          Show all {items.length}
        </button>
      )}
    </section>
  );
}

/** The books' introductions, written ahead of time with `theo intros write`: read them, withdraw
 *  one (Hide), or write it again now. Those the check flagged (a verse range not in the book) are
 *  marked. */
function IntrosSection() {
  const [d, setD] = useState<{ intros: SavedIntro[]; writing: string[]; missing: string[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => {
    getAllIntros()
      .then(setD)
      .catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);
  const act = async (r: SavedIntro, change: { hidden?: boolean; again?: boolean }) => {
    if (change.again && !window.confirm(`Write the introduction to ${r.title} again now? (One call, about 6 cents.)`)) return;
    try {
      await changeIntro(r.book, change);
      load();
    } catch (e) {
      setError(errorText(e));
    }
  };
  if (!d) return error ? <p className="error">{error}</p> : null;
  return (
    <section className="admin-section">
      <h2>Book introductions</h2>
      <p className="muted small">
        The introduction at the start of each book in the Bible reader, written ahead of time (
        <code>theo intros write BOOK…</code> or <code>--all</code>). Hide withdraws one; Write again writes it afresh
        now. {d.intros.length} of 66 written
        {d.writing.length > 0 && <>; writing {d.writing.join(", ")}</>}.
      </p>
      {error && <p className="error">{error}</p>}
      {d.intros.map((r) => (
        <div key={r.book} className={`admin-card ${r.hidden ? "feedback-card done" : ""}`}>
          <details>
            <summary className="admin-card-head">
              <strong>{r.title}</strong>
              {r.hidden && <span className="chip warn"> Hidden</span>}
              {r.problems.length > 0 && <span className="chip warn"> Check: {r.problems.join("; ")}</span>}
              <span className="muted small">
                {" "}
                · {ago(r.created)} · from {[...new Set(r.sources.map((x) => x.name))].join(", ")}
              </span>
            </summary>
            <div className="summary-preview">{r.text}</div>
          </details>
          <div className="admin-actions">
            <button className="link-btn small" onClick={() => act(r, { hidden: !r.hidden })}>
              {r.hidden ? "Show again" : "Hide"}
            </button>
            <button className="link-btn small" onClick={() => act(r, { again: true })} disabled={d.writing.includes(r.title)}>
              {d.writing.includes(r.title) ? "Writing…" : "Write again"}
            </button>
          </div>
        </div>
      ))}
      {d.missing.length > 0 && <p className="muted small">Not written yet: {d.missing.join(", ")}.</p>}
    </section>
  );
}

/** Sign-ups and sign-in problems over the last 30 days: who, from where, and why it failed. */
/** Answers that went wrong lately: an error, no answer written, or a conversation that wasn't saved.
 *  The session names the transcript on the server, to look into it. */
function AnswersSection() {
  const [report, setReport] = useState<AnswerReport | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => {
    getAnswerReport(7)
      .then(setReport)
      .catch(() => setReport(null));
  }, []);
  if (!report) return null;
  const n = (k: string) => report.counts[k] ?? 0;
  const total = Object.values(report.counts).reduce((a, b) => a + b, 0);
  const rows = all ? report.problems : report.problems.slice(0, 10);
  return (
    <section className="admin-section">
      <h2>Answers that went wrong</h2>
      <p className="muted small">
        Last {report.days} days: {total} answer{total === 1 ? "" : "s"}, {n("error")} with an error, {n("empty")} with
        no answer written, {n("stopped")} stopped by the reader, {report.unsaved} not saved to Past conversations.
      </p>
      {report.problems.length === 0 ? (
        <p className="muted small">Nothing went wrong.</p>
      ) : (
        <>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>When</th>
                  <th>What</th>
                  <th>Who</th>
                  <th>Why</th>
                  <th>Session</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((p, i) => (
                  <tr key={i}>
                    <td className="small" title={p.at}>
                      {ago(p.at)}
                    </td>
                    <td>
                      <span className="chip warn">{p.what}</span>
                      {p.label !== "Answers" && <span className="muted small"> {p.label}</span>}
                    </td>
                    <td className="small">{p.who}</td>
                    <td className="small">{p.error || <span className="muted">–</span>}</td>
                    <td className="small muted" title={p.session ?? ""}>
                      {p.session ? p.session.slice(0, 8) : "–"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {report.problems.length > rows.length && (
            <button className="link-btn small" onClick={() => setAll(true)}>
              Show all {report.problems.length}
            </button>
          )}
        </>
      )}
    </section>
  );
}

function EventsSection() {
  const [events, setEvents] = useState<AuthEvent[] | null>(null);
  const [problemsOnly, setProblemsOnly] = useState(false);
  const [all, setAll] = useState(false);
  useEffect(() => {
    getAuthEvents(30)
      .then((d) => setEvents(d.events))
      .catch(() => setEvents([]));
  }, []);
  if (!events) return null;
  const shown = problemsOnly ? events.filter((e) => e.kind !== "signup") : events;
  const failed = events.filter((e) => e.kind !== "signup").length;
  const signups = events.length - failed;
  const rows = all ? shown : shown.slice(0, 15);
  return (
    <section className="admin-section">
      <h2>Sign-ups and sign-in problems</h2>
      <p className="muted small">
        Last 30 days: {signups} sign-up{signups === 1 ? "" : "s"}, {failed} refused or failed attempt
        {failed === 1 ? "" : "s"}. An address is blocked for a while after repeated failures.
      </p>
      {events.length === 0 ? (
        <p className="muted small">Nothing yet.</p>
      ) : (
        <>
          <label className="small admin-filter">
            <input type="checkbox" checked={problemsOnly} onChange={(e) => setProblemsOnly(e.target.checked)} /> Problems only
          </label>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>When</th>
                  <th>What</th>
                  <th>Who</th>
                  <th>Why</th>
                  <th>From</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((e, i) => (
                  <tr key={i}>
                    <td className="small" title={e.at}>
                      {ago(e.at)}
                    </td>
                    <td>
                      <span className={`chip ${e.kind === "signup" ? "" : "warn"}`}>{e.label}</span>
                    </td>
                    <td className="small">{e.who || <span className="muted">–</span>}</td>
                    <td className="small">{e.detail || <span className="muted">–</span>}</td>
                    <td className="small muted">{e.address}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {shown.length > rows.length && (
            <button className="link-btn small" onClick={() => setAll(true)}>
              Show all {shown.length}
            </button>
          )}
        </>
      )}
    </section>
  );
}

/** Limits and the site's address: everything about Theo the owner may change while it runs
 *  (kept in app.db, never in environment variables). */
function SettingsSection({ onSaved }: { onSaved: () => void }) {
  const [s, setS] = useState<AdminSettings | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [site, setSite] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const show = (d: AdminSettings) => {
    setS(d);
    setValues(Object.fromEntries(d.limits.map((l) => [l.key, String(l.value)])));
    setSite(d.site_url);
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
  if (!s) return error ? <p className="error">{error}</p> : null;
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
      show(await putAdminSettings({ limits, site_url: site }));
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
      onSaved(); // the people table shows the default daily limit
    } catch (err) {
      setError(errorText(err));
    }
  };
  return (
    <section className="admin-section">
      <h2>Settings</h2>
      <p className="muted small">Limits for everyone, and Theo's address. Changes take effect straight away.</p>
      <form className="admin-settings" onSubmit={save}>
        {s.limits.map((l) => (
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
        ))}
        <label className="admin-setting">
          <span className="admin-setting-name">Site address</span>
          <input className="admin-site" value={site} onChange={(e) => setSite(e.target.value)} placeholder="https://…" />
          <span className="muted small admin-setting-help">
            For invitation links made with <code>theo invite</code>; filled in from your browser.
          </span>
        </label>
        <div className="admin-actions">
          <button className="btn primary">{saved ? "Saved" : "Save settings"}</button>
        </div>
        {error && <p className="error">{error}</p>}
      </form>
    </section>
  );
}

/** The sign-up question and its answer; sign-up is closed while the answer is blank. */
function SignupSection() {
  const [s, setS] = useState<SignupSettings | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    getSignupSettings()
      .then((d) => {
        setS(d);
        setQuestion(d.question);
        setAnswer(d.answer);
      })
      .catch((e) => setError(errorText(e)));
  }, []);
  const save = async (a: string) => {
    setError(null);
    try {
      const d = await setSignupSettings(question, a);
      setS(d);
      setAnswer(d.answer);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      setError(errorText(e));
    }
  };
  if (!s) return error ? <p className="error">{error}</p> : null;
  return (
    <section className="admin-section">
      <h2>Sign-up</h2>
      <p className="muted small">
        {s.open
          ? "Sign-up is open: anyone who answers the question can create an account with a few free questions."
          : "Sign-up is closed: people can join only by invitation. Give the question an answer to open it."}{" "}
        The answer is checked in any case, with or without "Street", "St." and the like.
      </p>
      <form
        className="admin-signup"
        onSubmit={(e) => {
          e.preventDefault();
          save(answer);
        }}
      >
        <label>
          Question
          <input value={question} onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <label>
          Answer
          <input value={answer} onChange={(e) => setAnswer(e.target.value)} autoComplete="off" />
        </label>
        <div className="admin-actions">
          <button className="btn primary">{saved ? "Saved" : "Save"}</button>
          {s.open && (
            <button type="button" className="btn" onClick={() => save("")}>
              Close sign-up
            </button>
          )}
        </div>
        {error && <p className="error">{error}</p>}
      </form>
    </section>
  );
}
