import { useEffect, useMemo, useRef, useState } from "react";
import { content } from "../content";
import { pickExamples } from "../examples";
import { WhatsNewCard } from "./WhatsNew";
import { AnswerFeedback } from "./AnswerFeedback";
import { about, clock, upTo, useTypicalTimes } from "../typical";
import type { Cached, ReadPassage, Timing } from "../api";
import { AnswerView, SavedConversation } from "./AnswerView";
import { PublicLink } from "./PublicLink";
import { ExportMenu } from "./ExportMenu";
import { Markdown } from "./Markdown";
import { turnTarget, wordRanges } from "../conversationSearch";

/** Open at this question (a search result's turn), with these words highlighted for a moment.
 *  n: a new number each time, so opening the same result again scrolls again. */
export type ChatFocus = { turn: number; marks: string[]; n: number };

const HIGHLIGHT = "search-hit";
const HIGHLIGHT_MS = 4000;

/** Highlight the words in an element for a moment (the CSS Custom Highlight API, which leaves the
 *  page's elements alone; browsers without it get only the question's flash). */
function highlightWords(el: Element, words: string[]): () => void {
  const css = (globalThis as { CSS?: { highlights?: Map<string, unknown> } }).CSS;
  const Highlight = (globalThis as { Highlight?: new (...r: Range[]) => unknown }).Highlight;
  if (!css?.highlights || !Highlight || !words.length) return () => {};
  const ranges: Range[] = [];
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    for (const [s, e] of wordRanges(node.textContent ?? "", words)) {
      const r = document.createRange();
      r.setStart(node, s);
      r.setEnd(node, e);
      ranges.push(r);
    }
  }
  css.highlights.set(HIGHLIGHT, new Highlight(...ranges));
  return () => css.highlights?.delete(HIGHLIGHT);
}

export type Step =
  | { kind: "activity"; label: string; detail: string }
  | { kind: "note"; text: string }
  | { kind: "result"; detail: string };

export type Turn = {
  question: string;
  text: string; // the answer: streamed, then replaced by the linked final version
  steps: Step[];
  read: ReadPassage[];
  streaming: boolean;
  error?: string | null;
  cost?: number | null;
  timing?: Timing | null;
  started?: number; // when the current answer (or Go deeper) was asked for, Date.now()
  conversation?: string | null; // the saved conversation this answer belongs to (for feedback)
  cached?: Cached;
  server?: { sid: string; idx: number }; // the server chat that answered it, and its index there
  // Lengths: the agent writes the regular answer; terse is summarized from it; extended is a
  // thorough follow-up ("Go deeper"). `text` is whichever is shown.
  versions?: Partial<Record<Version, string>>;
  view?: Version;
  working?: Version | null; // a version being made
  note?: string | null; // e.g. a summary citation that couldn't be checked
  settings?: [string, string][] | null; // the reader's settings it was answered with, in words
  saved?: boolean | null; // false: it should have been saved to Past conversations and wasn't
};

export type Version = "terse" | "regular" | "extended";

function LengthTabs({
  turn,
  busy,
  canDeeper,
  onLength,
}: {
  turn: Turn;
  busy: boolean;
  canDeeper: boolean;
  onLength: (v: Version) => void;
}) {
  const tabs: { v: Version; label: string; title: string }[] = [
    { v: "terse", label: "Terse", title: "A one-paragraph summary of this answer" },
    { v: "regular", label: "Regular", title: "The answer as written" },
    {
      v: "extended",
      label: turn.versions?.extended ? "Extended" : "Go deeper",
      title: "A thorough look across the library: slower (a minute or two) and several times the cost",
    },
  ];
  return (
    <div className="length-tabs" role="tablist" aria-label="Answer length">
      {tabs.map(({ v, label, title }) => {
        const disabled =
          busy || (v === "extended" && !turn.versions?.extended && !canDeeper);
        return (
          <button
            key={v}
            role="tab"
            aria-selected={turn.view === v}
            className={`length-tab ${turn.view === v ? "active" : ""} ${v === "extended" && !turn.versions?.extended ? "deeper" : ""}`}
            title={v === "extended" && !turn.versions?.extended && !canDeeper ? "Only for the latest answer" : title}
            disabled={disabled}
            onClick={() => onLength(v)}
          >
            {turn.working === v ? <span className="spinner small" aria-hidden="true" /> : null}
            {label}
          </button>
        );
      })}
    </div>
  );
}

/** The lookups behind an answer: a technical detail, shown only with Settings › Show technical details. */
function Steps({ steps, details }: { steps: Step[]; details: boolean }) {
  if (!details || !steps.length) return null;
  const n = steps.filter((s) => s.kind === "activity").length;
  return (
    <details className="steps">
      <summary>
        {n} lookup{n === 1 ? "" : "s"}
      </summary>
      <ol>
        {steps.map((s, i) => (
          <li key={i} className={`step step-${s.kind}`}>
            {s.kind === "activity" && (
              <>
                {s.label}
                <code className="detail">{s.detail}</code>
              </>
            )}
            {s.kind === "note" && <em>{s.text}</em>}
            {s.kind === "result" && <pre className="detail">{s.detail}</pre>}
          </li>
        ))}
      </ol>
    </details>
  );
}

/** The time since the question, and what to expect: "0:42 · usually about 1 min, sometimes up to 3". */
function Waiting({ since, deeper }: { since: number; deeper: boolean }) {
  const typical = useTypicalTimes()[deeper ? "deeper" : "answer"];
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const elapsed = (now - since) / 1000;
  return (
    <span className="waiting">
      {" "}
      <span className="clock">{clock(elapsed)}</span>
      <span className="muted">
        {" · "}
        {elapsed > typical.long
          ? "longer than usual: questions comparing many authors can take a few minutes"
          : `usually ${about(typical.usual)}, sometimes ${upTo(typical.long)}`}
      </span>
    </span>
  );
}

export function TurnView({
  turn,
  details,
  busy,
  onPassage,
  onRefresh,
  onLength,
  canDeeper,
}: {
  turn: Turn;
  details: boolean;
  busy: boolean;
  onPassage: (id: string) => void;
  onRefresh: (() => void) | null;
  onLength: (v: Version) => void;
  canDeeper: boolean;
}) {
  const last = [...turn.steps].reverse().find((s) => s.kind === "activity");
  return (
    <article className="turn">
      <div className="question">{turn.question}</div>
      <div className="answer">
        {turn.streaming && (
          <div className="status" role="status">
            <span className="spinner" aria-hidden="true" />
            {last && last.kind === "activity" ? last.label : "Thinking"}…
            {turn.started && <Waiting since={turn.started} deeper={turn.working === "extended"} />}
          </div>
        )}
        {!turn.streaming && (turn.cached === "all" || turn.cached === "some") && (
          <div className="cache-bar">
            <span
              className="tag"
              title={
                turn.cached === "all"
                  ? "This answer was replayed from the local cache: the same question, with the same library and instructions, was answered before."
                  : "Part of this answer was replayed from the local cache."
              }
            >
              {turn.cached === "all" ? "Cached" : "Partly cached"}
            </span>
            {onRefresh && (
              <button className="link-btn" onClick={onRefresh} disabled={busy}>
                Refresh
              </button>
            )}
          </div>
        )}
        {!turn.streaming && turn.versions?.regular && (
          <LengthTabs turn={turn} busy={busy} canDeeper={canDeeper} onLength={onLength} />
        )}
        {turn.note && <p className="muted small">{turn.note}</p>}
        {turn.text && <AnswerView text={turn.text} onPassage={onPassage} />}
        {!turn.streaming && turn.timing && !turn.error && (
          <p className="answer-time">
            Answered in {duration(turn.timing.total)}
            {turn.cached === "all" ? " (from the cache)" : ""}
          </p>
        )}
        {!turn.streaming && turn.saved === false && (
          <p className="notice-limit">
            This conversation couldn't be saved to Past conversations. Copy anything you want to keep before
            leaving this page. The problem has been recorded.
          </p>
        )}
        {turn.error &&
          // A quota reached (free questions used, or today's limit) or a message refused, isn't a fault: say it plainly.
          (/^(You've (used|reached|sent)|This account has been locked|That message)/.test(turn.error) ? (
            <p className="notice-limit">{turn.error}</p>
          ) : (
            <p className="error">Something went wrong: {turn.error}</p>
          ))}
        {!turn.streaming && !turn.error && turn.text && (
          <AnswerFeedback question={turn.question} answer={turn.versions?.regular ?? turn.text}
                          conversation={turn.conversation ?? null} />
        )}
        {!turn.streaming && !turn.error && turn.text && turn.conversation && (
          <div className="answer-share">
            <PublicLink
              conversation={turn.conversation}
              question={turn.question}
              extended={turn.view === "extended"}
              terse={turn.view === "terse"}
            />
            <ExportMenu
              conversation={turn.conversation}
              question={turn.question}
              extended={turn.view === "extended"}
              terse={turn.view === "terse"}
            />
          </div>
        )}
        {!turn.streaming && turn.read.length > 0 && (
          <details className="read">
            <summary>Passages read</summary>
            <ul>
              {turn.read.map((r) => (
                <li key={r.id}>
                  <Markdown text={`[${r.line.replace(/[[\]]/g, "\\$&")}](#node:${r.id})`} onPassage={onPassage} />
                </li>
              ))}
            </ul>
          </details>
        )}
        <Steps steps={turn.steps} details={details} />
        {!turn.streaming && turn.settings && turn.settings.length > 0 && (
          <details className="settings-used">
            <summary>Settings used</summary>
            <ul>
              {turn.settings.map(([name, value]) => (
                <li key={name}>
                  {name}: {value}
                </li>
              ))}
            </ul>
          </details>
        )}
        {details && turn.cost != null && <p className="muted small">Cost: ${turn.cost.toFixed(4)}</p>}
        {details && turn.timing && (
          <p className="muted small">
            Time: {turn.timing.total}s = model {turn.timing.model ?? "?"}s + tools {turn.timing.tools}s + start{" "}
            {turn.timing.start}s + other · {turn.timing.turns ?? "?"} turns, {turn.timing.tool_calls} tool calls
          </p>
        )}
      </div>
    </article>
  );
}

/** Seconds as people say them: "38 s", "1 min 24 s", "2 min". */
export function duration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  const rest = s % 60;
  return rest ? `${m} min ${rest} s` : `${m} min`;
}

export function Chat({
  turns,
  busy,
  details,
  notice,
  onSend,
  onWhatsNew,
  onStop,
  onPassage,
  onRefresh,
  onLength,
  currentSession,
  earlier,
  savedSession,
  continuing = false,
  canContinue = true,
  focus = null,
}: {
  turns: Turn[];
  busy: boolean;
  details: boolean;
  notice: string | null;
  onSend: (text: string) => void;
  onWhatsNew: () => void;
  onStop: () => void;
  onPassage: (id: string) => void;
  onRefresh: ((turn: number) => void) | null;
  onLength: (turn: number, v: Version) => void;
  currentSession: string | null; // Refresh is offered only on turns this server chat answered
  earlier?: string; // a saved conversation's Markdown (its transcript is gone), above the new turns
  savedSession?: string | null; // its Claude Code session (to publish from it)
  continuing?: boolean; // a saved conversation is shown: new questions continue it
  canContinue?: boolean;
  focus?: ChatFocus | null; // a search result: the question to open at
}) {
  // A fresh draw of example questions each time the welcome screen shows (a new chat).
  const empty = turns.length === 0;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const examples = useMemo(() => pickExamples(), [empty]);
  const [draft, setDraft] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  // Reading while Theo writes: a new question is scrolled to the top once, and the answer then grows
  // below it without moving the page (chasing each new line makes the text impossible to read).
  // "Latest" jumps down when text is arriving below the screen.
  const scroller = useRef<HTMLDivElement>(null);
  // A saved conversation opened (many turns at once) starts at the top.
  const count = turns.length;
  const before = useRef(0);
  useEffect(() => {
    const asked = count === before.current + 1;
    const opened = before.current === 0 && count > 1;
    before.current = count;
    if (opened && scroller.current) scroller.current.scrollTop = 0;
    if (!asked) return;
    const all = scroller.current?.querySelectorAll(".turn");
    all?.[all.length - 1]?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [count]);
  // Opened from a search result: scroll to its question and highlight the words for a moment.
  useEffect(() => {
    const root = scroller.current;
    if (!focus || !root) return;
    const el = turnTarget(root.querySelectorAll(".turn"), root.querySelectorAll(".saved-turn"), focus.turn);
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    el.classList.add("search-flash");
    const clear = highlightWords(el, focus.marks);
    const t = setTimeout(() => {
      el.classList.remove("search-flash");
      clear();
    }, HIGHLIGHT_MS);
    return () => {
      clearTimeout(t);
      el.classList.remove("search-flash");
      clear();
    };
  }, [focus]);
  const [below, setBelow] = useState(false);      // is the end of the conversation off screen?
  useEffect(() => {
    const root = scroller.current;
    const target = end.current;
    if (!root || !target) return;
    const io = new IntersectionObserver(([e]) => setBelow(!e.isIntersecting), { root, threshold: 0 });
    io.observe(target);
    return () => io.disconnect();
  }, []);
  const streaming = turns.some((t) => t.streaming);

  const send = () => {
    const t = draft.trim();
    if (!t || busy) return;
    onSend(t);
    setDraft("");
  };

  return (
    <section className="chat">
      <div className={`turns ${earlier ? "saved" : ""}`} ref={scroller}>
        {earlier && <SavedConversation markdown={earlier} conversation={savedSession ?? null} onPassage={onPassage} />}
        {turns.length === 0 && !earlier && !continuing && (
          <div className="welcome">
            <h1 className="welcome-logo">
              <img className="logo-for-light" src="/logo-light.png" alt={content.logoAlt} width="200" height="200" />
              <img className="logo-for-dark" src="/logo-dark.png" alt={content.logoAlt} width="200" height="200" />
            </h1>
            {content.welcome.map((p) => (
              <p key={p}>{p}</p>
            ))}
            <div className="examples">
              {examples.map((q) => (
                <button key={q} className="example" onClick={() => onSend(q)} disabled={busy}>
                  {q}
                </button>
              ))}
            </div>
            <WhatsNewCard onOpenAll={onWhatsNew} />
          </div>
        )}
        {turns.map((t, i) => (
          <TurnView
            key={i}
            turn={t}
            details={details}
            busy={busy}
            onPassage={onPassage}
            onRefresh={onRefresh && t.server?.sid === currentSession ? () => onRefresh(i) : null}
            onLength={(v) => onLength(i, v)}
            canDeeper={i === turns.length - 1 && t.server?.sid === currentSession}
          />
        ))}
        {notice && <p className="notice">{notice}</p>}
        <div ref={end} className="turns-end" />
      </div>
      {streaming && below && (
        <button className="btn latest" onClick={() => end.current?.scrollIntoView({ block: "end", behavior: "smooth" })}>
          ↓ Latest
        </button>
      )}
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <textarea
          ref={input}
          value={draft}
          rows={1}
          placeholder={
            !canContinue
              ? "This conversation can't be continued (its transcript is missing)"
              : earlier || continuing
                ? "Continue this conversation…"
                : "Ask a question…"
          }
          disabled={!canContinue}
          aria-label="Your question"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }}
        />
        {busy ? (
          <button type="button" className="btn stop" onClick={onStop}>
            Stop
          </button>
        ) : (
          <button type="submit" className="btn primary" disabled={!draft.trim()}>
            Ask
          </button>
        )}
      </form>
    </section>
  );
}
