// Find Scripture references in Markdown and turn them into links the Bible reader opens.
//
// The book names and abbreviations come from the server (st.bible), so the client links any
// form the server can parse: "Rom. 8:28", "1 Cor 13:4–7", "I Peter 1:3", "Psalm 23". To keep
// false links rare:
//   - a book name must start with a capital letter (or a numeral prefix);
//   - an abbreviation needs chapter AND verse ("Is. 53:5"); only full names may stand with a
//     chapter alone ("Romans 8");
//   - follow-on references keep the book: "Heb. 2:17–18; 4:15–16" and "John 3:16, 18".
// Code, existing links and HTML tags are left alone.
import { useSyncExternalStore } from "react";

type Books = { aliases: string[]; full: string[] };

let pattern: RegExp | null = null;
let fullNames = new Set<string>();
const listeners = new Set<() => void>();

const NUMERAL: Record<string, string> = { "1": "(?:1|I|First)", "2": "(?:2|II|Second)", "3": "(?:3|III|Third)" };
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function aliasPattern(alias: string): string {
  const words = alias.split(" ");
  const head = NUMERAL[words[0]] ? `${NUMERAL[words.shift()!]}\\.?\\s*` : "";
  return head + words.map(esc).join("\\.?\\s+");
}

/** Normalize a matched book name the way st.bible does ("I Cor." -> "1 cor"). */
function normalize(book: string): string {
  return book
    .toLowerCase()
    .replace(/\./g, " ")
    .replace(/^(iii|ii|i|first|second|third)\s+/, (_m, n: string) =>
      ({ i: "1", ii: "2", iii: "3", first: "1", second: "2", third: "3" })[n] + " ")
    .replace(/^([123])(?=[a-z])/, "$1 ")
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
}

export function setBooks(b: Books) {
  const alts = [...b.aliases].sort((x, y) => y.length - x.length).map(aliasPattern);
  // book, chapter, then optionally :verse with an optional range (–verse or –chapter:verse)
  pattern = new RegExp(
    `(?<![\\w.])(${alts.join("|")})\\.?\\s*(\\d{1,3})(?::(\\d{1,3})(?:\\s*[–-]\\s*\\d{1,3}(?::\\d{1,3})?)?)?(?![\\w:])`,
    "gi",
  );
  fullNames = new Set(b.full);
  listeners.forEach((f) => f());
}

export async function loadBooks() {
  try {
    const r = await fetch("/api/bible/books");
    if (r.ok) setBooks(await r.json());
  } catch {
    /* no links until the server answers */
  }
}

/** Re-render when the book list arrives. */
export function useScriptureReady(): boolean {
  return useSyncExternalStore(
    (f) => (listeners.add(f), () => listeners.delete(f)),
    () => pattern !== null,
    () => pattern !== null, // rendered outside a browser (the web tests)
  );
}

const link = (text: string, target: string) => `[${text}](#bible:${encodeURIComponent(target)})`;
const CONT_CHAPTER = /^(\s*;\s*)(\d{1,3}:\d{1,3}(?:\s*[–-]\s*\d{1,3}(?::\d{1,3})?)?)(?![\w:])/;
const CONT_VERSE = /^(\s*,\s*)(\d{1,3}(?:\s*[–-]\s*\d{1,3})?)(?![\w:])/;

function linkPlain(text: string): string {
  if (!pattern) return text;
  let out = "";
  let last = 0;
  pattern.lastIndex = 0;
  for (let m; (m = pattern.exec(text)); ) {
    const [whole, book, ch, verse] = m;
    const key = normalize(book);
    // the book's own first letter, after any numeral ("I Cor." -> "C"; but "Is." -> "I")
    const firstLetter = book.replace(/^(?:(?:I{1,3}|First|Second|Third)\.?\s+|[123]\.?\s*)/, "")[0] ?? "";
    const ok = firstLetter === firstLetter.toUpperCase() && (verse || fullNames.has(key));
    if (!ok) continue;
    out += text.slice(last, m.index) + link(whole, whole);
    let end = m.index + whole.length;
    // follow-on references with the same book
    let chapter = ch;
    let hasVerse = Boolean(verse);
    for (;;) {
      const rest = text.slice(end);
      const c = CONT_CHAPTER.exec(rest);
      const v = !c && hasVerse ? CONT_VERSE.exec(rest) : null;
      const hit = c ?? v;
      if (!hit) break;
      const ref = c ? `${book} ${hit[2]}` : `${book} ${chapter}:${hit[2]}`;
      if (c) chapter = hit[2].split(":")[0];
      hasVerse = true;
      out += hit[1] + link(hit[2], ref);
      end += hit[0].length;
    }
    last = end;
    pattern.lastIndex = end;
  }
  return out + text.slice(last);
}

// Code spans, Markdown links/images, HTML tags and URLs pass through untouched.
const PROTECTED = /(```[\s\S]*?```|`[^`\n]*`|!?\[[^\]\n]*\]\([^)\n]*\)|<[^>\n]+>|https?:\/\/\S+)/;

export function linkScripture(md: string): string {
  if (!pattern) return md;
  return md
    .split(PROTECTED)
    .map((part, i) => (i % 2 ? part : linkPlain(part)))
    .join("");
}
