// Thin client for the Theo API (src/theo/api.py). The UI only renders what comes back.
import type { AnswerPrefs } from "./settings";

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
      answer: string;
      read: ReadPassage[];
      cost_usd: number | null;
      error: string | null;
      cached?: Cached;
      conversation?: string | null;
    };

export type Passage = {
  id: string;
  heading: string;
  path: { id: string; heading: string }[];
  cite: string;
  source: string;
  words: number;
  markdown: string;
  children: { id: string; heading: string; words: number }[];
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
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

/** A new chat; with resume (a saved conversation's session ID) it continues that conversation. */
export async function newSession(resume?: string | null, prefs?: AnswerPrefs): Promise<string> {
  const r = await fetch("/api/sessions", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...(resume ? { resume } : {}), ...(prefs ? { prefs } : {}) }),
  });
  return (await json<{ id: string }>(r)).id;
}

/** Sends a message and calls onEvent for each streamed event until the reply is done. */
export async function sendMessage(sid: string, text: string, onEvent: (e: AgentEvent) => void) {
  return streamEvents(`/api/sessions/${sid}/messages`, { text }, onEvent);
}

/** The thorough answer to `question`, as a follow-up in the same chat. */
export async function goDeeper(sid: string, question: string, onEvent: (e: AgentEvent) => void) {
  return streamEvents(`/api/sessions/${sid}/deeper`, { question }, onEvent);
}

/** A terse version of an answer's main text; `unverified` lists citations not in the original. */
export async function summarize(text: string): Promise<{ text: string; unverified: string[] }> {
  return json(
    await fetch("/api/summarize", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text }),
    }),
  );
}

/** Answers turn `turn` again without the cache, in a new chat (its id arrives as a "session" event). */
export async function refreshTurn(sid: string, turn: number, question: string, onEvent: (e: AgentEvent) => void) {
  return streamEvents(`/api/sessions/${sid}/refresh`, { turn, question }, onEvent);
}

async function streamEvents(url: string, payload: unknown, onEvent: (e: AgentEvent) => void): Promise<void> {
  const r = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok || !r.body) await json(r); // throws ApiError
  const reader = r.body!.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (line) onEvent(JSON.parse(line) as AgentEvent);
    }
  }
}

export async function interrupt(sid: string): Promise<void> {
  await fetch(`/api/sessions/${sid}/interrupt`, { method: "POST" });
}

export async function getPassage(id: string): Promise<Passage> {
  return json(await fetch(`/api/node/${encodeURIComponent(id)}`));
}

export async function listConversations(): Promise<ConversationSummary[]> {
  return json(await fetch("/api/conversations"));
}

export async function getConversation(name: string): Promise<{ name: string; markdown: string }> {
  return json(await fetch(`/api/conversations/${encodeURIComponent(name)}`));
}

export type Shelf = { id: string; name: string };

export async function listShelves(): Promise<Shelf[]> {
  return json(await fetch("/api/shelves"));
}
