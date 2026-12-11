// The full-page Bible reader's pure parts: book groups for the picker, writing a selection of
// verses as a reference, and the reader's remembered place.
import type { Bible } from "./settings";

/** A book as /api/bible/outline gives it: verses[i] is the number of verses in chapter i + 1. */
export type OutlineBook = { name: string; ord: number; testament: "ot" | "nt"; verses: number[] };

/** The picker's groups of books, by canonical order (st.bible.BOOKS). */
export const BOOK_GROUPS: { testament: "ot" | "nt"; label: string; from: number; to: number }[] = [
  { testament: "ot", label: "Law", from: 1, to: 5 },
  { testament: "ot", label: "History", from: 6, to: 17 },
  { testament: "ot", label: "Wisdom and poetry", from: 18, to: 22 },
  { testament: "ot", label: "Major prophets", from: 23, to: 27 },
  { testament: "ot", label: "Minor prophets", from: 28, to: 39 },
  { testament: "nt", label: "Gospels and Acts", from: 40, to: 44 },
  { testament: "nt", label: "Paul's letters", from: 45, to: 57 },
  { testament: "nt", label: "Other letters and Revelation", from: 58, to: 66 },
];

/** A selected verse: where it is, and its text (for copying). */
export type Picked = { ord: number; book: string; ch: number; v: number; text: string };

export const verseKey = (book: string, ch: number, v: number) => `${book}|${ch}|${v}`;

/** The verses as one reference: runs of verses joined with dashes, chapters of a book after a
 *  semicolon, other books named again ("Romans 8:28–30, 32; 9:1; 1 Corinthians 1:1"). */
export function formatPicked(picked: Picked[]): string {
  const sorted = [...picked].sort((a, b) => a.ord - b.ord || a.ch - b.ch || a.v - b.v);
  const parts: string[] = [];
  let i = 0;
  let lastBook = "";
  while (i < sorted.length) {
    const { book, ch } = sorted[i];
    const runs: string[] = [];
    while (i < sorted.length && sorted[i].book === book && sorted[i].ch === ch) {
      const start = sorted[i].v;
      let end = start;
      while (i + 1 < sorted.length && sorted[i + 1].book === book && sorted[i + 1].ch === ch && sorted[i + 1].v === end + 1) {
        i++;
        end++;
      }
      runs.push(start === end ? `${start}` : `${start}–${end}`);
      i++;
    }
    parts.push(`${book === lastBook ? "" : `${book} `}${ch}:${runs.join(", ")}`);
    lastBook = book;
  }
  return parts.join("; ");
}

/** The question sent to Theo about the selected verses. */
export function questionAbout(reference: string, question: string): string {
  const q = question.trim();
  return q ? `${reference}: ${q}` : `What does ${reference} mean?`;
}

/** Where the reader was, kept in the browser for each account, so it reopens there after a
 *  reload. (The Bible it was in is kept too, but a visit opens in the one chosen in Settings.) */
export type Place = { ref: string; version: Bible };
const place = (user: string) => `theo.reader:${user}`;

export function loadPlace(user: string): Place | null {
  try {
    const p = JSON.parse(localStorage.getItem(place(user)) ?? "null");
    return p && typeof p.ref === "string" && (p.version === "kjv" || p.version === "bsb") ? p : null;
  } catch {
    return null;
  }
}

export function savePlace(user: string, p: Place) {
  try {
    localStorage.setItem(place(user), JSON.stringify(p));
  } catch {
    /* private window: the place just isn't remembered */
  }
}

/** Whether a book's introduction is open in the reader, per account and book: open on the first
 *  visit to the book, then closed unless the reader opened it again. */
const introKey = (user: string) => `theo.reader.intros:${user}`;

function introStates(user: string): Record<string, boolean> {
  try {
    const v = JSON.parse(localStorage.getItem(introKey(user)) ?? "{}");
    return v && typeof v === "object" ? v : {};
  } catch {
    return {};
  }
}

/** Open or not this time; a first visit is remembered as closed for next time. */
export function introOpen(user: string, book: string): boolean {
  const all = introStates(user);
  if (book in all) return all[book] === true;
  saveIntroOpen(user, book, false);
  return true;
}

export function saveIntroOpen(user: string, book: string, open: boolean) {
  try {
    localStorage.setItem(introKey(user), JSON.stringify({ ...introStates(user), [book]: open }));
  } catch {
    /* private window: not remembered */
  }
}
