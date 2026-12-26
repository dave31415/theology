// Thin client for the Theo API (src/theo/api.py). The UI only renders what comes back.
import type { AnswerPrefs, Audience, ChatPrefs, Profile } from "./settings";

export type ReadPassage = { id: string; line: string };

export type Cached = "all" | "some" | "none";

export type AgentEvent =
  | { type: "session"; id: string }
  | { type: "text"; text: string }
  | { type: "reset" }
  | { type: "activity"; tool: string; label: string; detail: string }
  | { type: "result"; detail: string }
  | {
      type: "done";
      agent?: boolean; // false: the guide answered, or the message was refused; the chat itself doesn't hold it
      answer: string;
      read: ReadPassage[];
      cost_usd: number | null;
      error: string | null;
      cached?: Cached;
      conversation?: string | null;
      timing?: Timing;
      settings?: [string, string][]; // the reader's settings for this chat, in words
      saved?: boolean | null; // false: the conversation should have been saved to Past conversations and wasn't
    };

/** Seconds an answer took: in total, starting the agent, in the model, in tools; and its turns. */
export type Timing = { total: number; start: number; model: number | null; tools: number; turns: number | null; tool_calls: number };

export type Passage = {
  id: string;
  heading: string;
  path: { id: string; heading: string }[];
  cite: string;
  source: string;
  words: number;
  markdown: string;
  children: { id: string; heading: string; words: number }[];
  /** What the Compare button offers (a section of the WCF, WLC, WSC, Savoy, the 1689 or the 1647 text). */
  compare?: HarmonyOption[];
  prev?: { id: string; heading: string } | null; // the passages before and after it, at its level
  next?: { id: string; heading: string } | null;
};

/** session: the ID to continue it with, or null if it can't be continued. */
export type ConversationSummary = { name: string; title: string; date: string; session: string | null };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = r.statusText;
    try {
      msg = (await r.json()).detail ?? msg;
    } catch {
      /* not JSON */
    }
    // Signed out (the login expired, or the account was disabled): the app shows the sign-in page.
    if (r.status === 401) window.dispatchEvent(new Event(SIGNED_OUT));
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

/** Dispatched on window whenever the server says nobody is signed in. */
export const SIGNED_OUT = "theo:signed-out";

const post = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

/** What a reader may still ask: on the trial, free questions in all; once approved, a day's. */
export type Quota = { kind: "none" | "trial" | "daily"; used: number; limit: number | null };

/** The signed-in user. auth is false when Theo runs without sign-in (`theo serve --no-auth`).
 *  waiting (the owner's only): people waiting for approval. */
export type Me = {
  username: string;
  name: string;
  role: "owner" | "friend";
  quota: Quota;
  auth: boolean;
  waiting?: number;
  /** The owner's only: what needs them on the admin page (src/theo/attention.py). */
  attention?: Attention;
  /** The account's answer settings; null until first saved (then adopt_browser: an account from
   *  before they moved to the server takes this browser's, once). */
  prefs?: AccountPrefs | null;
  adopt_browser?: boolean;
};

export type AccountPrefs = { answer: AnswerPrefs; profile: Profile };

export async function savePrefs(prefs: AccountPrefs): Promise<void> {
  await json(
    await fetch("/api/prefs", {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(prefs),
    }),
  );
}

export async function getMe(): Promise<Me> {
  return json(await fetch("/api/me"));
}

export async function login(username: string, password: string): Promise<Me> {
  return json(await post("/api/login", { username, password }));
}

export async function logout(): Promise<void> {
  await post("/api/logout", {});
}

export async function checkInvitation(token: string): Promise<void> {
  await json(await fetch(`/api/invitations/${encodeURIComponent(token)}`));
}

export async function acceptInvitation(token: string, username: string, name: string, password: string): Promise<Me> {
  return json(await post(`/api/invitations/${encodeURIComponent(token)}`, { username, name, password }));
}

/** Whether anyone may sign up, and the question they must answer. */
export async function getSignup(): Promise<{ open: boolean; question: string; trial: number }> {
  return json(await fetch("/api/signup"));
}

export async function signUp(email: string, name: string, password: string, answer: string): Promise<Me> {
  return json(await post("/api/signup", { email, name, password, answer }));
}

/** An account on the admin page. waiting: used up its free questions, waiting for approval;
 *  asked: the titles of its latest conversations (on the trial). */
export type Person = {
  id: number;
  username: string;
  name: string;
  role: "owner" | "friend";
  status: "trial" | "approved";
  disabled: boolean;
  abroad: boolean; // may sign in from outside the US
  created: string;
  last_seen: string | null;
  daily_limit: number | null;
  default_limit: number | null;
  today: number;
  total: number;
  cost_30d: number;
  searches_30d?: number; // library searches (Sources page)
  waiting: boolean;
  asked?: string[];
};

export async function getPeople(): Promise<{ people: Person[]; trial_questions: number }> {
  return json(await fetch("/api/admin/people"));
}

export async function changePerson(
  id: number,
  change: { approved?: boolean; disabled?: boolean; abroad?: boolean; limit?: number; default_limit?: boolean },
): Promise<void> {
  await json(await post(`/api/admin/people/${id}`, change));
}

export async function resetPassword(id: number): Promise<string> {
  return (await json<{ password: string }>(await post(`/api/admin/people/${id}/password`, {}))).password;
}

/** A reader's feedback for the admin page: a Feedback-dialog message, or a note on an answer
 *  (kind "answer": rating 1–5 and/or a comment, with the question and the start of the answer). */
export type AdminFeedback = {
  id: number;
  at: string;
  kind: string;
  rating: string | null;
  text: string;
  question: string | null;
  answer: string | null;
  conversation: string | null;
  done: boolean;
  name: string | null;
  username: string | null;
};

export async function getAllFeedback(): Promise<{ items: AdminFeedback[]; open: number }> {
  return json(await fetch("/api/admin/feedback"));
}

export async function setFeedbackDone(id: number, done: boolean): Promise<void> {
  await json(await post(`/api/admin/feedback/${id}`, { done }));
}

/** A sign-up or sign-in event for the admin page (never a password). */
export type AuthEvent = { at: string; kind: string; label: string; address: string; country: string; who: string; detail: string };

/** How answers ended lately, and those that went wrong (src/theo/costs.py problems). */
export type AnswerProblem = {
  at: string;
  who: string;
  label: string; // what the answer was for: Answers, Go deeper…
  what: string; // Error, No answer written, Not saved
  error: string | null;
  session: string | null; // the Claude Code session: its transcript's name on the server
  total: number | null;
};
export type AnswerReport = { days: number; counts: Record<string, number>; unsaved: number; problems: AnswerProblem[] };

export async function getAnswerReport(days = 7): Promise<AnswerReport> {
  return json(await fetch(`/api/admin/answers?days=${days}`));
}

/** What needs the owner: people waiting for approval, feedback not yet handled, and answers that
 *  went wrong, sign-in problems and sign-ups since they last looked (src/theo/attention.py). */
export type Attention = { waiting: number; feedback: number; answers: number; signins: number; signups: number; locked: number; flagged: number; total: number };
export type Seen = "answers" | "signins" | "signups" | "locked" | "flagged";
export type AttentionReport = Attention & { seen: Record<Seen, string> };

export async function getAttention(): Promise<AttentionReport> {
  return json(await fetch("/api/admin/attention"));
}

/** The owner has looked at these: only newer ones count from now on. */
export async function markSeen(what: Seen): Promise<AttentionReport> {
  return json(await post("/api/admin/seen", { what }));
}

export async function getAuthEvents(days = 30): Promise<{ days: number; countries: string | null; events: AuthEvent[] }> {
  return json(await fetch(`/api/admin/events?days=${days}`));
}

/** A limit the owner sets on the admin page (src/theo/accounts.py LIMITS). */
export type Limit = { key: string; label: string; help: string; value: number; default: number; min: number; max: number };
export type AdminSettings = { limits: Limit[]; site_url: string; second_check: string; second_checks: Record<string, string>; own_words: boolean };

export async function getAdminSettings(): Promise<AdminSettings> {
  return json(await fetch("/api/admin/settings"));
}

export async function putAdminSettings(change: { limits?: Record<string, number>; site_url?: string; second_check?: string }): Promise<AdminSettings> {
  return json(
    await fetch("/api/admin/settings", {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(change),
    }),
  );
}

export type SignupSettings = { question: string; answer: string; open: boolean };

export async function getSignupSettings(): Promise<SignupSettings> {
  return json(await fetch("/api/admin/signup"));
}

export async function setSignupSettings(question: string, answer: string): Promise<SignupSettings> {
  return json(
    await fetch("/api/admin/signup", {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question, answer }),
    }),
  );
}

/** Owner only: a one-time invitation link. */
export async function createInvitation(
  note: string,
  abroad: boolean, // they may join and sign in from outside the US
): Promise<{ link: string; path: string; days: number; daily_questions: number | null }> {
  return json(await post("/api/invitations", { note, abroad }));
}

/** A new chat; with resume (a saved conversation's session ID) it continues that conversation. */
export async function newSession(resume?: string | null, prefs?: ChatPrefs): Promise<string> {
  const r = await fetch("/api/sessions", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...(resume ? { resume } : {}), ...(prefs ? { prefs } : {}) }),
  });
  return (await json<{ id: string }>(r)).id;
}

/** Told true when an answer's connection is lost (Theo carries on with it on the server), and
 *  false once it is back. */
export type OnConnection = (lost: boolean) => void;

/** Sends a message and calls onEvent for each streamed event until the reply is done. If the
 *  connection drops (a phone moving from Wi-Fi to mobile data), it fetches the rest. */
export async function sendMessage(sid: string, text: string, onEvent: (e: AgentEvent) => void, onConnection?: OnConnection) {
  return streamEvents(`/api/sessions/${sid}/messages`, { text }, onEvent, { sid, onConnection });
}

/** The thorough answer to `question`, as a follow-up in the same chat. */
export async function goDeeper(sid: string, question: string, onEvent: (e: AgentEvent) => void, onConnection?: OnConnection) {
  return streamEvents(`/api/sessions/${sid}/deeper`, { question }, onEvent, { sid, onConnection });
}

/** A terse version of an answer's main text; `unverified` lists citations not in the original.
 *  answerOf: the answer's conversation and question, so the server keeps the summary with it. */
export async function summarize(
  text: string,
  audience: Audience = "",
  answerOf?: { conversation: string; question: string },
): Promise<{ text: string; unverified: string[] }> {
  return json(
    await fetch("/api/summarize", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text, audience, ...answerOf }),
    }),
  );
}

export type PublicLinkMade = { key: string; url: string };

/** The questions a public link to this answer would hold (the conversation's earlier ones first). */
export async function previewPublicLink(conversation: string, question: string) {
  const q = new URLSearchParams({ conversation, question });
  return json<{ questions: string[] }>(await fetch(`/api/public/preview?${q}`));
}

/** A public link to the conversation up to this answer (or just it), as the server's transcript has it. */
export async function createPublicLink(conversation: string, question: string, earlier: boolean, extended: boolean) {
  return json<PublicLinkMade & { path: string }>(await post("/api/public", { conversation, question, earlier, extended }));
}

export type MyPublicPage = PublicPage & { url: string; conversation: string | null };

/** The reader's own public links (from one conversation, if given), newest first. */
export async function getMyPublicPages(conversation?: string): Promise<{ pages: MyPublicPage[] }> {
  const q = conversation ? `?${new URLSearchParams({ conversation })}` : "";
  return json(await fetch(`/api/public/mine${q}`));
}

// One request per conversation, shared by its answers; forgotten when a link is made or removed.
const byConversation = new Map<string, Promise<MyPublicPage[]>>();

/** The link made under this answer (the newest, if more than one), or null. */
export async function existingPublicLink(conversation: string, question: string): Promise<PublicLinkMade | null> {
  let pages = byConversation.get(conversation);
  if (!pages) {
    pages = getMyPublicPages(conversation).then((d) => d.pages);
    pages.catch(() => byConversation.delete(conversation));
    byConversation.set(conversation, pages);
  }
  const p = (await pages).find((x) => x.last === question.trim());
  return p ? { key: p.key, url: p.url } : null;
}

export function forgetPublicLinks(conversation?: string) {
  if (conversation) byConversation.delete(conversation);
  else byConversation.clear();
}

export async function unpublish(key: string) {
  await json(await fetch(`/api/public/${key}`, { method: "DELETE" }));
  forgetPublicLinks();
}

export type PublicPage = {
  key: string;
  question: string; // the first question: the page's title
  questions: number; // how many questions it holds
  last: string; // the last of them: the answer it was made under
  created: string;
  views: number;
  name: string | null;
  featured: number | null; // its place among the front page's examples, if it's one
  deleted: string | null; // when its conversation was deleted: the link stays, saying so
};

/** What a public link is called in lists: its first question, or that its conversation is gone. */
export const publicTitle = (p: PublicPage) => (p.deleted ? "Deleted conversation" : p.question);

export async function getPublicPages(): Promise<{ pages: PublicPage[] }> {
  return json(await fetch("/api/admin/public"));
}

/** Show a public page among the front page's examples, or stop showing it (owner only). */
export async function setFeatured(key: string, on: boolean) {
  await json(await fetch(`/api/admin/public/${key}/featured`, {
    method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify({ on }),
  }));
}

/** A front-page example: a public page the owner chose. questions > 1: a conversation. */
export type Featured = { key: string; question: string; questions: number };

/** The front page's examples, in the owner's order (no sign-in needed). */
export async function getFeatured(): Promise<Featured[]> {
  return (await json<{ pages: Featured[] }>(await fetch("/api/public/featured"))).pages;
}

/** Answers turn `turn` again without the cache, in a new chat (its id arrives as a "session" event). */
export async function refreshTurn(
  sid: string,
  turn: number,
  question: string,
  onEvent: (e: AgentEvent) => void,
  onConnection?: OnConnection,
) {
  return streamEvents(`/api/sessions/${sid}/refresh`, { turn, question }, onEvent, { sid, onConnection });
}

/** One source of a chapter summary: a commentary section, and whose it is ("Calvin"). */
export type SummarySource = { id: string; author: string; name: string; work: string; span: string };
export type SummaryEvent =
  | { type: "text"; text: string }
  | { type: "done"; error: string | null; sources: SummarySource[] };

/** The AI summary of the commentaries on a chapter: the saved one at once, or written as it
 *  streams in (and saved for everyone). */
export async function streamSummary(ref: string, onEvent: (e: SummaryEvent) => void): Promise<void> {
  return streamEvents(`/api/summary`, { ref }, onEvent);
}

/** A quick explanation of verses chosen in the reader (or an answer to a question about them),
 *  from the commentaries on them: streamed like a summary. */
export async function streamExplanation(
  ref: string,
  question: string,
  prefs: ChatPrefs,
  onEvent: (e: SummaryEvent) => void,
): Promise<void> {
  return streamEvents(`/api/explain`, { ref, question, prefs }, onEvent);
}

/** One source of a book's introduction: a commentator's introduction, a dictionary entry, or JFB's
 *  sections of the book ("outline"), each a node to open. */
export type IntroSource = {
  id: string;
  author: string;
  name: string;
  work: string;
  heading: string;
  kind: "intro" | "dictionary" | "outline";
};
export type BookIntroduction = {
  book: string;
  title: string;
  text: string; // Markdown; its ranges are #read: links
  sources: IntroSource[];
  model: string;
  created: string;
};

/** A book's introduction ("Romans", "1 Corinthians", "Psalm"), or null if none is written yet. */
export async function getIntro(book: string): Promise<BookIntroduction | null> {
  const r = await fetch(`/api/intro?book=${encodeURIComponent(book)}`);
  if (r.status === 404) return null;
  return json(r);
}

/** How long an answer's stream may be silent before it counts as a dead connection: the server
 *  sends a blank line every 15 seconds while it works (theo.routes.chat.HEARTBEAT). */
export const SILENT_MS = 45_000;
/** Reconnecting to an answer: the first wait (doubling to 10 seconds) and how long to keep trying. */
export const reconnect = { firstWaitMs: 1000, giveUpMs: 10 * 60_000 };

/** An answer's chat, for picking its stream up again (GET /api/sessions/{sid}/events?after=N).
 *  A "session" event (Refresh starts a new chat) moves it to that chat. */
type Resume = { sid: string; onConnection?: OnConnection };

/** Wait `ms`, or until the browser says it is back online if it is offline now. */
function pause(ms: number): Promise<void> {
  return new Promise((done) => {
    const back = () => {
      clearTimeout(timer);
      if (typeof window !== "undefined") window.removeEventListener("online", back);
      done();
    };
    const timer = setTimeout(back, ms);
    if (typeof window !== "undefined" && navigator.onLine === false) window.addEventListener("online", back);
  });
}

async function streamEvents<E extends { type: string } = AgentEvent>(
  url: string,
  payload: unknown,
  onEvent: (e: E) => void,
  resume?: Resume,
): Promise<void> {
  let received = 0; // complete events so far: where a reconnection picks up
  let finished = false;

  /** Read one response's events; a stream silent for SILENT_MS is cut off (when it can be resumed). */
  const read = async (r: Response, abort: AbortController) => {
    const reader = r.body!.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    let timer: ReturnType<typeof setTimeout> | undefined;
    const watch = () => {
      clearTimeout(timer);
      if (resume) timer = setTimeout(() => abort.abort(), SILENT_MS);
    };
    watch();
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        watch();
        buf += decoder.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl).trim();
          buf = buf.slice(nl + 1);
          if (!line) continue; // the server's "still here"
          const e = JSON.parse(line) as E;
          received++;
          if (e.type === "done") finished = true;
          if (resume && e.type === "session") resume.sid = (e as unknown as { id: string }).id;
          onEvent(e);
        }
      }
    } finally {
      clearTimeout(timer);
    }
  };

  const first = new AbortController();
  const r = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
    signal: first.signal,
  });
  if (!r.ok || !r.body) await json(r); // throws ApiError
  try {
    await read(r, first);
  } catch (err) {
    if (!resume) throw err;
  }
  if (finished || !resume) return;

  // The connection was lost before the answer finished; the server is still writing it.
  const until = Date.now() + reconnect.giveUpMs;
  let wait = reconnect.firstWaitMs;
  resume.onConnection?.(true);
  try {
    while (!finished) {
      await pause(wait);
      const abort = new AbortController();
      try {
        const again = await fetch(`/api/sessions/${resume.sid}/events?after=${received}`, { signal: abort.signal });
        if (!again.ok || !again.body) {
          if (again.status < 500) await json(again); // the chat is gone (404) or signed out (401): give up
          throw new Error(again.statusText);
        }
        resume.onConnection?.(false);
        wait = reconnect.firstWaitMs;
        await read(again, abort);
        if (!finished) resume.onConnection?.(true);
      } catch (err) {
        if (err instanceof ApiError) throw err;
        if (Date.now() > until)
          throw new Error(
            "Lost the connection to Theo. The answer is still being written on the server: " +
              "it will be in your past conversations when it's done.",
          );
        resume.onConnection?.(true);
        wait = Math.min(wait * 2, 10_000);
      }
    }
  } finally {
    resume.onConnection?.(false);
  }
}

export async function interrupt(sid: string): Promise<void> {
  await fetch(`/api/sessions/${sid}/interrupt`, { method: "POST" });
}

/** chunk: a search hit's, to show a long passage from where it was found. */
export async function getPassage(id: string, chunk?: number | null): Promise<Passage> {
  return json(await fetch(`/api/node/${encodeURIComponent(id)}${chunk ? `?chunk=${chunk}` : ""}`));
}

export async function listConversations(): Promise<ConversationSummary[]> {
  return json(await fetch("/api/conversations"));
}

/** One question in the reader's saved conversations that matches a search (src/theo/chat/search.py):
 *  turn is its place in the conversation; the snippet has \u0002 and \u0003 around each matched
 *  word; marks are the words matched. */
export type ConversationHit = {
  name: string;
  title: string;
  date: string;
  turn: number;
  question: string;
  snippet: string;
  marks: string[];
};

export type ConversationFilters = { questionsOnly: boolean; from: string; to: string };

export async function searchConversations(q: string, f: ConversationFilters, signal?: AbortSignal): Promise<ConversationHit[]> {
  const p = new URLSearchParams({ q });
  if (f.questionsOnly) p.set("questions_only", "true");
  if (f.from) p.set("from", f.from);
  if (f.to) p.set("to", f.to);
  return json(await fetch(`/api/conversations/search?${p}`, { signal }));
}

/** Delete one of the reader's saved conversations, everywhere it is kept. Its public links stay,
 *  saying it was deleted. */
export async function deleteConversation(name: string): Promise<void> {
  await json(await fetch(`/api/conversations/${encodeURIComponent(name)}`, { method: "DELETE" }));
}

/** One question of a saved conversation, as the chat showed it (src/theo/saved.py). */
export type SavedTurn = {
  question: string;
  answer: string;
  extended: string | null; // Go deeper's answer
  terse: { text: string; unverified: string[] } | null; // the summary made of it, if one was
  read: ReadPassage[];
  steps: { label: string; detail: string }[]; // the lookups
  settings: [string, string][] | null;
  timing: Timing | null;
  cost: number | null;
  cached: Cached | null;
  error: string | null;
};

/** A saved conversation: its Markdown, and each question as the chat showed it (turns), unless
 *  its transcript is gone (null: show the Markdown). */
export async function getConversation(
  name: string,
): Promise<{ name: string; markdown: string; session: string | null; turns: SavedTurn[] | null }> {
  return json(await fetch(`/api/conversations/${encodeURIComponent(name)}`));
}

export type Shelf = { id: string; name: string };

export async function listShelves(): Promise<Shelf[]> {
  return json(await fetch("/api/shelves"));
}

export type SpeedRow = { kind: string; label: string; answers: number; total: number; slowest: number; start: number; model: number; tools: number; other: number; turns: number; tool_calls: number };

type CostSums = { calls: number; cost: number; input: number; cache_write: number; cache_read: number; output: number; cached: number; unpriced: number };
export type CostReport = {
  days: number;
  total: CostSums;
  users: (CostSums & { name: string; username: string | null; questions: number; per_question: number | null })[];
  kinds: (CostSums & { kind: string; label: string })[];
  daily: (CostSums & { day: string })[];
  models: (CostSums & { model: string })[];
  speed: SpeedRow[];
};

/** Owner only: API cost by user, purpose, model and day (theo.costs). */
export async function getCosts(days: number): Promise<CostReport> {
  return json(await fetch(`/api/admin/costs?days=${days}`));
}

export type MyUsage = {
  days: number;
  cost: number;
  questions: number;
  kinds: { label: string; cost: number }[];
  daily: { day: string; cost: number }[];
  quota: Quota;
};

/** The signed-in reader's own usage (the owner pays for it). */
export async function getMyUsage(days: number): Promise<MyUsage> {
  return json(await fetch(`/api/costs?days=${days}`));
}


/** An error as the reader should see it. A dropped connection (Safari: "Load failed", Chrome:
 *  "Failed to fetch", Firefox: "NetworkError…") usually means Theo restarted for an update, or the
 *  reader's network went away; say that rather than the browser's terse wording. */
export function errorText(err: unknown): string {
  const msg = String((err as Error)?.message ?? err);
  if (err instanceof TypeError && /load failed|failed to fetch|networkerror|network connection was lost/i.test(msg))
    return "The connection to Theo was lost before the answer finished (it may have been updating, or your network dropped). Please ask again.";
  return msg;
}

/** Something a reader sent: kind "answer" for a note on one answer (rating up/down and/or text). */
export type FeedbackItem = { id: number; at: string; kind: string; rating: string | null; text: string; question: string | null };

export async function sendAnswerFeedback(f: {
  question: string;
  answer: string;
  conversation: string | null;
  rating?: string; // "1" to "5"
  text?: string;
}): Promise<FeedbackItem> {
  return json(await post("/api/answer-feedback", f));
}

export async function listAnswerFeedback(question: string, conversation: string | null): Promise<FeedbackItem[]> {
  const q = new URLSearchParams({ question, ...(conversation ? { conversation } : {}) });
  return json(await fetch(`/api/answer-feedback?${q}`));
}

export async function listMyFeedback(): Promise<FeedbackItem[]> {
  return json(await fetch("/api/my-feedback"));
}


export type RightNow = {
  answering: { name: string; question: string; seconds: number }[];
  open: { name: string; idle_seconds: number; questions: number; asleep: boolean }[];
  recent: { id: number; username: string; name: string; last_seen: string; questions: number }[];
};

/** Owner only: who is using Theo right now. */
export async function getRightNow(): Promise<RightNow> {
  return json(await fetch("/api/admin/now"));
}

// ---- Places in the Bible, for maps (st.index.places; OpenBible.info) ----

export type Certainty = "certain" | "probable" | "possible" | "uncertain" | "not located";

export interface MapPlace {
  id: string;
  name: string;
  kind: string; // settlement, region, mountain, river, …
  lon: number | null;
  lat: number | null;
  site: string | null; // the modern site it's identified with
  score: number | null;
  certainty: Certainty;
  alternatives: { site: string; lon: number; lat: number; score: number; certainty?: Certainty }[];
  verses: number;
  here: [number, number][]; // [chapter, verse] where the passage names it
}

export interface PlaceDetail extends Omit<MapPlace, "here"> {
  precision_m: number | null;
  refs: string[]; // every verse naming it: "Acts 16:12"
  dictionary: { id: string; work_id: string; name: string }[]; // name: "Easton"
  credit: string;
}

/** The places for a map: those with these IDs, in order, then those a passage names. */
export async function getPlaces(
  ids: string[],
  ref = "",
): Promise<{ places: MapPlace[]; missing: string[]; credit: string }> {
  const q = new URLSearchParams();
  if (ids.length) q.set("ids", ids.join(","));
  if (ref) q.set("ref", ref);
  return json(await fetch(`/api/places?${q}`));
}

export async function getPlace(id: string): Promise<PlaceDetail> {
  return json(await fetch(`/api/place/${encodeURIComponent(id)}`));
}

// ---- People in the Bible and their families, for family trees (st.index.people; Theographic) ----

export interface BiblePerson {
  id: string; // "abraham_58"
  name: string;
  title: string; // told apart from others of the name: "Joseph (Mary's Husband)"
  aka: string; // other names, comma-separated
  gender: string;
  verses: number;
}

/** The evidence for a link: passages that state it (`given`), or else where both are named. */
export interface LinkEvidence {
  refs: string[];
  given: boolean;
  note: string | null; // an inference, an ambiguity or a competing reading
}

/** How many of a person's ancestors and descendants are known, in every generation. */
export interface Lineage {
  ancestors: number;
  descendants: number;
}

export interface Relative extends BiblePerson, Lineage {
  link: LinkEvidence;
  with?: string | null; // a child's other parent
  half?: boolean | null; // a sibling: half, full, or not known
  via?: string[]; // a sibling: the parents they share
}

export interface Family extends BiblePerson, Lineage {
  parents: Relative[];
  spouses: Relative[];
  children: Relative[];
  siblings: Relative[];
  names: Record<string, string>; // titles of the other parents and shared parents named above
  credit: string;
}

/** One person (by ID or name) and their immediate family. */
export async function getFamily(who: string): Promise<Family> {
  return json(await fetch(`/api/person/${encodeURIComponent(who)}`));
}

export async function searchPeople(q: string): Promise<BiblePerson[]> {
  return (await json<{ people: BiblePerson[] }>(await fetch(`/api/people?${new URLSearchParams({ q })}`))).people;
}

/** What to export (theo.chat.export): the answer to `question` (the version shown: Go deeper's if
 *  `extended`), or the whole conversation it is in. */
export type ExportChoice = { conversation: string; question?: string; extended?: boolean; whole?: boolean };

function exportQuery(c: ExportChoice, format: "md" | "print"): string {
  const q = new URLSearchParams({ format });
  if (c.question) q.set("question", c.question);
  if (c.extended) q.set("extended", "true");
  if (c.whole) q.set("whole", "true");
  return q.toString();
}

/** The Markdown file to download. */
export const exportUrl = (c: ExportChoice) =>
  `/api/export/${encodeURIComponent(c.conversation)}?${exportQuery(c, "md")}`;

/** The print page (PrintView), which opens the browser's print dialog to save it as a PDF. */
export const printUrl = (c: ExportChoice) => `/export/${encodeURIComponent(c.conversation)}?${exportQuery(c, "print")}`;

/** The print page's document: Markdown with its maps and family trees kept, and a file name. */
export async function getPrintable(c: ExportChoice) {
  return json<{ filename: string; markdown: string }>(
    await fetch(`/api/export/${encodeURIComponent(c.conversation)}?${exportQuery(c, "print")}`),
  );
}

/** The print page's choice, from its own address (printUrl). */
export function printChoice(location: { pathname: string; search: string }): ExportChoice | null {
  const m = location.pathname.match(/^\/export\/([^/]+)$/);
  if (!m) return null;
  const q = new URLSearchParams(location.search);
  return {
    conversation: decodeURIComponent(m[1]),
    question: q.get("question") ?? undefined,
    extended: q.get("extended") === "true",
    whole: q.get("whole") === "true",
  };
}

// ---- Events, for timelines (st.index.events: Theographic's, and Theo's church history) ----

/** A date where scholars differ: one proposal and who holds it. */
export interface Proposal {
  year: number; // negative for BC, no year 0
  label: string; // "early date"
  basis: string; // "1 Kings 6:1 (…)"
  about: boolean;
}

export interface TimelineEvent {
  id: string; // "exodus-from-egypt"
  title: string;
  kind: "bible" | "church" | "period";
  year: number | null; // negative for BC; null: undated
  end_year: number | null; // null for a point
  about: boolean; // "c."
  lo: number | null; // the range of the proposals (= year, end_year when none)
  hi: number | null;
  proposals: Proposal[];
  weight: number; // 1 minor … 3 major
  seq: number; // order
  date: string; // "c. 1491 BC"
  period_of?: string; // a period: "bible" or "church"
}

export interface TimelineData {
  events: TimelineEvent[];
  periods: TimelineEvent[];
  missing: string[];
  chronology: string; // which chronology the biblical dates follow
  credits: string[];
}

/** The events for a timeline: by ID, by passage, by years or by a search; and the periods. */
export async function getEvents(want: { ids?: string[]; periods?: string[]; ref?: string; q?: string; from?: number; to?: number }): Promise<TimelineData> {
  const q = new URLSearchParams();
  if (want.ids?.length) q.set("ids", want.ids.join(","));
  if (want.periods?.length) q.set("periods", want.periods.join(","));
  if (want.ref) q.set("ref", want.ref);
  if (want.q) q.set("q", want.q);
  if (want.from !== undefined && want.to !== undefined) {
    q.set("from", String(want.from));
    q.set("to", String(want.to));
  }
  return json(await fetch(`/api/events?${q}`));
}

export interface EventDetail extends TimelineEvent {
  note: string | null;
  verses: { book: string; refs: string[]; count: number }[];
  verse_count: number;
  passage: string; // the first run of verses, to open
  people: { id: string; title: string }[];
  places: { id: string; name: string; kind: string; lon: number | null; lat: number | null; certainty: string }[];
  sources: { id: string; cite: string }[] | null; // church history: null when not cited at all
  credit: string;
  chronology: string | null;
}

export async function getEvent(id: string): Promise<EventDetail> {
  return json(await fetch(`/api/event/${encodeURIComponent(id)}`));
}

// ---- Person and place pages (st.index.people.page, st.index.places.page) ----

/** A page's Verses: every verse grouped by book ("13:1–3"), and the first few in full. Not
 *  `listed` for God, Jesus and the Holy Spirit: only the count and span. */
export interface VerseList {
  count: number;
  span: string; // "Acts 4 – Colossians 4"
  listed: boolean;
  groups: { book: string; refs: string[]; count: number }[];
  shown: { ref: string; book: string; text: string }[];
}

export interface DictionaryEntry {
  id: string; // a node ID, opened in the side panel
  work_id: string;
  name: string; // "Easton"
  title: string;
}

/** Hitchcock's meaning of the name (1869). */
export interface NameMeaning {
  id: string;
  title: string;
  text: string;
}

export interface PersonPage {
  id: string;
  name: string;
  title: string;
  aka: string[];
  gender: string;
  verses: number;
  divine: boolean;
  namesakes: number; // others who go by the name: a dictionary entry may be about one of them
  dictionary: DictionaryEntry[];
  meanings: NameMeaning[];
  family: boolean;
  places: (Omit<MapPlace, "here"> & { together: number })[];
  verse_list: VerseList;
  events: TimelineEvent[];
  credit: string;
  places_credit: string;
  events_credit: string;
}

export interface PlacePage extends Omit<PlaceDetail, "refs" | "dictionary"> {
  dictionary: DictionaryEntry[];
  meanings: NameMeaning[];
  people: { id: string; title: string; verses: number; together: number }[];
  verse_list: VerseList;
  events: TimelineEvent[];
  people_credit: string;
  events_credit: string;
}

export async function getPersonPage(id: string, version: string): Promise<PersonPage> {
  return json(await fetch(`/api/person/${encodeURIComponent(id)}/page?${new URLSearchParams({ version })}`));
}

export async function getPlacePage(id: string, version: string): Promise<PlacePage> {
  return json(await fetch(`/api/place/${encodeURIComponent(id)}/page?${new URLSearchParams({ version })}`));
}

/** Everyone and everywhere a chapter names, for the reader's People and places. */
export interface ChapterNames {
  people: { id: string; title: string; verses: number; here: number }[];
  places: { id: string; name: string; kind: string; located: boolean; here: number }[];
  credits: string[];
}

export async function getChapterNames(ref: string): Promise<ChapterNames> {
  return json(await fetch(`/api/chapter-names?${new URLSearchParams({ ref })}`));
}

/** A person or a place found by name, for the side panel's search. */
export interface FoundName {
  kind: "person" | "place";
  id: string;
  name: string;
  verses: number;
  what?: string; // a place's kind
}

export async function searchNames(q: string): Promise<FoundName[]> {
  return (await json<{ names: FoundName[] }>(await fetch(`/api/names?${new URLSearchParams({ q })}`))).names;
}

/** A section of the confessions or catechisms that gives a verse of a passage as a proof text
 *  (GET /api/standards): the Bible reader's "In the standards". */
export type StandardCiting = {
  id: string;
  work_id: string;
  group: string; // "Westminster Standards", "Three Forms of Unity", …
  cite: string;
  marker: string;
  clause: string; // the words the footnote is attached to
  span: string;
};

export async function getStandards(ref: string): Promise<StandardCiting[]> {
  return json(await fetch(`/api/standards?${new URLSearchParams({ ref })}`));
}

/** One footnote of a section of the standards with its proof texts' verses (GET /api/proofs). */
export type ProofFootnote = {
  node_id: string;
  marker: string;
  clause: string;
  refs: {
    ref: string;
    verses: { chapter: number; verse: number; text: string; omitted: boolean }[];
    more: number;
  }[];
};

export async function getProofs(id: string, version: string): Promise<ProofFootnote[]> {
  return json(await fetch(`/api/proofs/${encodeURIComponent(id)}?${new URLSearchParams({ version })}`));
}

/** The confession harmony (src/st/index/harmony.py): a section of the Westminster Standards word by
 *  word against Savoy, the 1689 or the 1647 text, or a chapter as a table, or the overview. */
export type HarmonyOption = { work: string; label: string };
export type HarmonyRun = { op: "same" | "del" | "ins"; text: string };
export type HarmonyComparison = {
  work: string;
  label: string;
  id: string | null; // the other section; null: there is none
  cite: string | null;
  kind: "same" | "wording" | "changed" | "missing";
  kind_label: string;
  similarity: number;
  runs: HarmonyRun[];
};
export type HarmonySection = {
  id: string;
  cite: string;
  options: HarmonyOption[];
  note: string | null;
  added?: string; // "Added in Savoy": no Westminster section corresponds
  comparisons: HarmonyComparison[];
};
export type HarmonyChapter = {
  id: string;
  cite: string;
  options: HarmonyOption[];
  sections: { id: string; cite: string; added: string | null; kinds: Record<string, string>; kind_ids: Record<string, string> }[];
};
export type HarmonyOverview = {
  base: string;
  works: Record<string, string>;
  chapters: {
    id: string;
    heading: string;
    sections: number;
    counts: Record<string, { changed: number; missing: number }>;
    notes: { id: string; cite: string; note: string }[];
  }[];
  added: { work: string; label: string; chapter: string; heading: string; ids: string[] }[];
};

export async function getHarmony(id: string, withWorks: string, spelling: boolean): Promise<HarmonySection | HarmonyChapter> {
  const qs = new URLSearchParams({ with: withWorks || "all", spelling: String(spelling) });
  return json(await fetch(`/api/harmony/${encodeURIComponent(id)}?${qs}`));
}

export async function getHarmonyOverview(): Promise<HarmonyOverview> {
  return json(await fetch("/api/harmony/overview"));
}
