// Searching past conversations: the snippet's marked words, the words to highlight in an opened
// conversation, and which question it opens at (GET /api/conversations/search, src/theo/chat/search.py).

export const MARK_START = "\u0002";
export const MARK_END = "\u0003";

export type Piece = { text: string; mark: boolean };

/** A snippet as plain pieces and marked ones (the server marks matched words; never HTML). */
export function markedPieces(snippet: string): Piece[] {
  const out: Piece[] = [];
  const re = new RegExp(`${MARK_START}([^${MARK_END}]*)${MARK_END}`, "g");
  let at = 0;
  for (let m = re.exec(snippet); m; m = re.exec(snippet)) {
    if (m.index > at) out.push({ text: snippet.slice(at, m.index), mark: false });
    if (m[1]) out.push({ text: m[1], mark: true });
    at = m.index + m[0].length;
  }
  const rest = snippet.slice(at).replace(new RegExp(`[${MARK_START}${MARK_END}]`, "g"), "");
  if (rest) out.push({ text: rest, mark: false });
  return out;
}

/** Where the words (any case, whole words) are in a text: [start, end) pairs, in order. */
export function wordRanges(text: string, words: string[]): [number, number][] {
  const wanted = words.map((w) => w.trim()).filter(Boolean);
  if (!wanted.length) return [];
  const esc = wanted.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length);
  const re = new RegExp(`(?<![\\p{L}\\p{N}])(?:${esc.join("|")})(?![\\p{L}\\p{N}])`, "giu");
  return [...text.matchAll(re)].map((m) => [m.index!, m.index! + m[0].length]);
}

/** A text as pieces with the words marked (a result's question, with the words it matched). */
export function markWords(text: string, words: string[]): Piece[] {
  const out: Piece[] = [];
  let at = 0;
  for (const [s, e] of wordRanges(text, words)) {
    if (s > at) out.push({ text: text.slice(at, s), mark: false });
    out.push({ text: text.slice(s, e), mark: true });
    at = e;
  }
  if (at < text.length) out.push({ text: text.slice(at), mark: false });
  return out;
}

/** The question a result opens at: the chat's turns (each question as the chat showed it) or,
 *  for a conversation whose transcript is gone, the saved Markdown's turns. */
export function turnTarget<T>(turns: ArrayLike<T>, savedTurns: ArrayLike<T>, turn: number): T | null {
  const list = turns.length ? turns : savedTurns;
  if (!list.length) return null;
  return list[Math.max(0, Math.min(turn, list.length - 1))];
}

/** "3 December", with the year when it isn't this one. date: YYYY-MM-DD. */
export function dayMonth(date: string, now: Date = new Date()): string {
  const d = new Date(`${date}T12:00:00`);
  if (Number.isNaN(d.getTime())) return date;
  const opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "long" };
  if (d.getFullYear() !== now.getFullYear()) opts.year = "numeric";
  return d.toLocaleDateString("en-GB", opts);
}
