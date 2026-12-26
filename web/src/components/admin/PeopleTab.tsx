// The admin page's People tab: people waiting for approval, everyone's use and limits, inviting
// someone, the sign-up question, and sign-ups and sign-in problems.
import { useCallback, useEffect, useState } from "react";
import {
  changePerson,
  errorText,
  getAuthEvents,
  getPeople,
  getSignupSettings,
  resetPassword,
  setSignupSettings,
  type AuthEvent,
  type Person,
  type SignupSettings,
} from "../../api";
import { ago, money } from "./attention";
import { New, Section } from "./Section";

export function PeopleTab({
  onInvite,
  onChanged,
  since,
}: {
  onInvite: () => void;
  onChanged: () => void; // what needs the owner may have changed
  since: { signins?: string; signups?: string; locked?: string; flagged?: string };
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
      onChanged();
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
    <>
      {error && <p className="error">{error}</p>}
      {!people && !error && <p className="muted">Loading…</p>}

      {waiting.length > 0 && (
        <Section
          id="admin-waiting"
          title="Waiting for approval"
          badge={<span className="badge">{waiting.length}</span>}
          help={`They've used their ${trial} free questions. Approve them for the daily allowance.`}
        >
          {waiting.map((p) => (
            <div key={p.id} className="admin-card attention">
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
        </Section>
      )}

      {people && (
        <Section
          title="People"
          help="Questions asked today and in all, what they cost over 30 days, and library searches. A blank daily limit is the default (Settings)."
          actions={
            <button className="btn" onClick={onInvite}>
              Invite someone
            </button>
          }
        >
          <div className="admin-table-wrap">
            <table className="admin-table admin-people">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Status</th>
                  <th className="num">Today</th>
                  <th className="num wide-only">All</th>
                  <th className="num">30 days</th>
                  <th className="num wide-only" title="Library searches in the last 30 days">
                    Searches
                  </th>
                  <th className="wide-only">Last seen</th>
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
                    <td className="num wide-only">{p.total}</td>
                    <td className="num">{money(p.cost_30d)}</td>
                    <td className="num wide-only">{p.searches_30d ?? 0}</td>
                    <td className="small wide-only">{ago(p.last_seen)}</td>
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
                          <button
                            className="link-btn small"
                            title={p.abroad ? "May sign in from any country" : "May sign in only from the US"}
                            onClick={() => act(p, { abroad: !p.abroad })}
                          >
                            {p.abroad ? "US only" : "Allow abroad"}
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
          <p className="muted small">People you invite skip the free trial: they're approved from the start.</p>
        </Section>
      )}

      <SignupSection />
      <EventsSection since={since} />
    </>
  );
}

/** A country's name from its two-letter code. */
const countryName = (code: string) => new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code;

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

/** The sign-up question and its answer (hidden until asked for); sign-up is closed while the
 *  answer is blank. */
function SignupSection() {
  const [s, setS] = useState<SignupSettings | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [shown, setShown] = useState(false);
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
    <Section
      title="Sign-up"
      badge={<span className={`chip ${s.open ? "" : "warn"}`}>{s.open ? "Open" : "Closed"}</span>}
      help={
        <>
          {s.open
            ? "Anyone who answers the question can create an account with a few free questions."
            : "People can join only by invitation. Give the question an answer to open sign-up."}{" "}
          The answer is checked in any case, with or without "Street", "St." and the like; a full address is right too.
        </>
      }
    >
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
        <div className="admin-signup-answer">
          {shown ? (
            <label>
              Answer
              <input value={answer} onChange={(e) => setAnswer(e.target.value)} autoComplete="off" autoFocus />
            </label>
          ) : (
            <span className="small">
              Answer: <span className="muted">{answer ? "hidden" : "none (sign-up is closed)"}</span>{" "}
              <button type="button" className="link-btn small" onClick={() => setShown(true)}>
                {answer ? "Show" : "Set one"}
              </button>
            </span>
          )}
        </div>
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
    </Section>
  );
}

function EventsSection({ since }: { since: { signins?: string; signups?: string; locked?: string; flagged?: string } }) {
  const [events, setEvents] = useState<AuthEvent[] | null>(null);
  const [countries, setCountries] = useState<string | null>(null);
  const [problemsOnly, setProblemsOnly] = useState(false);
  const [all, setAll] = useState(false);
  useEffect(() => {
    getAuthEvents(30)
      .then((d) => {
        setEvents(d.events);
        setCountries(d.countries);
      })
      .catch(() => setEvents([]));
  }, []);
  if (!events) return null;
  const shown = problemsOnly ? events.filter((e) => e.kind !== "signup") : events;
  const failed = events.filter((e) => e.kind !== "signup").length;
  const signups = events.length - failed;
  const sinceFor = (e: AuthEvent) => (e.kind === "signup" ? since.signups : e.kind === "locked" || e.kind === "refused" ? since.locked : e.kind === "flagged" || e.kind === "paused" ? since.flagged : since.signins);
  const fresh = events.filter((e) => sinceFor(e) !== undefined && e.at > sinceFor(e)!).length;
  const rows = all ? shown : shown.slice(0, 15);
  return (
    <Section
      id="admin-signins"
      title="Sign-ups, sign-in problems and locked accounts"
      badge={fresh > 0 && <span className="badge">{fresh} new</span>}
      help="Failed sign-ups with the reason, failed sign-ins, refused invitation codes. An address is blocked for a while after repeated failures. An account is locked at once for a message that tried to exploit Theo, shown here in full: if it was a mistake, choose Enable beside their name. Someone who sends several messages in a day that aren't for Theo is noted here, with the messages, and after more can ask nothing for an hour (the numbers are in Settings)."
    >
      <p className="muted small">
        {countries ? (
          <>
            Signing in and signing up work only from the US. Others aren't told why. To let someone sign in while
            travelling, choose Allow abroad beside their name; to invite someone who lives abroad, tick Allow from
            outside the US when you make their invitation. Countries:{" "}
            <a href="https://db-ip.com" target="_blank" rel="noreferrer">
              IP Geolocation by DB-IP
            </a>
            , downloaded {countries}.
          </>
        ) : (
          <>Countries aren't being checked, so anyone anywhere can try to sign in or sign up. To start, run "theo countries" on the server.</>
        )}
      </p>
      <p className="muted small">
        Last 30 days: {signups} sign-up{signups === 1 ? "" : "s"}, {failed} refused or failed attempt{failed === 1 ? "" : "s"}.
      </p>
      {events.length > 0 && (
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
                  <th className="wide-only">From</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((e, i) => (
                  <tr key={i}>
                    <td className="small" title={e.at}>
                      {ago(e.at)} <New at={e.at} since={sinceFor(e)} />
                    </td>
                    <td>
                      <span className={`chip ${e.kind === "signup" ? "" : "warn"}`}>{e.label}</span>
                    </td>
                    <td className="small">{e.who || <span className="muted">–</span>}</td>
                    <td className="small">{e.detail || <span className="muted">–</span>}</td>
                    <td className="small muted wide-only">
                      {e.address}
                      {e.country && <div>{countryName(e.country)}</div>}
                    </td>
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
    </Section>
  );
}
