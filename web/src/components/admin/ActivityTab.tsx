// The admin page's Activity tab: what readers have sent, answers that went wrong, public links,
// and usage and costs.
import { useCallback, useEffect, useState } from "react";
import {
  errorText,
  getAllFeedback,
  getAnswerReport,
  getPublicPages,
  setFeedbackDone,
  type AdminFeedback,
  type AnswerReport,
  type PublicPage,
} from "../../api";
import { UsageReport } from "../UsageDialog";
import { ago } from "./attention";
import { New, Section } from "./Section";

export function ActivityTab({
  onChanged,
  onOpenLinks,
  since,
}: {
  onChanged: () => void; // feedback marked handled: what needs the owner changed
  onOpenLinks: () => void;
  since: string | undefined; // when the owner last looked at answers that went wrong
}) {
  return (
    <>
      <FeedbackSection onChanged={onChanged} />
      <AnswersSection since={since} />
      <PublicSection onOpenAll={onOpenLinks} />
      <Section title="Usage and costs" help="What the API has cost, by person, purpose, model and day, at list prices, and who is using Theo right now.">
        <UsageReport active />
      </Section>
    </>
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
function FeedbackSection({ onChanged }: { onChanged: () => void }) {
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
    setItems((xs) => xs && xs.map((x) => (x.id === f.id ? { ...x, done } : x))); // at once; the server follows
    try {
      await setFeedbackDone(f.id, done);
      onChanged();
    } catch (e) {
      setError(errorText(e));
      load();
    }
  };
  if (!items) return error ? <p className="error">{error}</p> : null;
  const open = items.filter((f) => !f.done).length;
  const shown = items.filter(
    (f) => (showDone || !f.done) && (which === "all" || (which === "answers" ? f.kind === "answer" : f.kind !== "answer")),
  );
  const rows = all ? shown : shown.slice(0, 20);
  return (
    <Section
      id="admin-feedback"
      title="Feedback"
      badge={open > 0 && <span className="badge">{open} new</span>}
      help="Messages from the Feedback button, and notes on answers (how useful, and any comment). Mark one handled once you've dealt with it."
    >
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
        <div key={f.id} className={`admin-card feedback-card ${f.done ? "done" : "attention"}`}>
          <div className="admin-card-head">
            <span className={`chip ${f.kind === "problem" || f.kind === "content" ? "warn" : ""}`}>{FEEDBACK_LABELS[f.kind] ?? f.kind}</span>{" "}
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
    </Section>
  );
}

function AnswersSection({ since }: { since: string | undefined }) {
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
  const fresh = report.problems.filter((p) => since !== undefined && p.at > since).length;
  const rows = all ? report.problems : report.problems.slice(0, 10);
  return (
    <Section
      id="admin-answers"
      title="Answers that went wrong"
      badge={fresh > 0 && <span className="badge">{fresh} new</span>}
      help="Answers that ended in an error, wrote nothing, or weren't saved to Past conversations. Session: the start of Claude Code's ID for that answer."
    >
      <p className="muted small">
        Last {report.days} days: {total} answer{total === 1 ? "" : "s"}, {n("error")} with an error, {n("empty")} with no answer
        written, {n("stopped")} stopped by the reader, {report.unsaved} not saved.
      </p>
      {report.problems.length > 0 && (
        <>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>When</th>
                  <th>What</th>
                  <th>Who</th>
                  <th>Why</th>
                  <th className="wide-only">Session</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((p, i) => (
                  <tr key={i}>
                    <td className="small" title={p.at}>
                      {ago(p.at)} <New at={p.at} since={since} />
                    </td>
                    <td>
                      <span className="chip warn">{p.what}</span>
                      {p.label !== "Answers" && <span className="muted small"> {p.label}</span>}
                    </td>
                    <td className="small">{p.who}</td>
                    <td className="small">{p.error || <span className="muted">–</span>}</td>
                    <td className="small muted wide-only" title={p.session ?? ""}>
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
    </Section>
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
    <Section
      title="Public links"
      actions={
        <button className="btn" onClick={onOpenAll}>
          See all
        </button>
      }
    >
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
    </Section>
  );
}
