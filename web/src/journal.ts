// The reader's private journal (src/theo/journal.py): their entries, kept in memory while they are
// signed in and never in the browser's storage. Searching, sorting and the marks beside the verses
// are worked out here, from the entries. An entry is saved a moment after the typing stops, and
// tried again until it is; one changed on another device meanwhile is kept beside this one.
import { useEffect, useSyncExternalStore } from "react";
import { ApiError, SIGNED_OUT } from "./api";
import type { Piece } from "./conversationSearch";
import { verseKey, type Picked } from "./reading";

/** Verses of one chapter that are together, or a whole chapter (first and last null). */
export type Passage = { book: string; chapter: number; first: number | null; last: number | null };
export type Entry = { id: string; passages: Passage[]; text: string; created: string; updated: string; revision: number };

// ---- Passages

/** The chosen verses as passages: each run of verses together is one. */
export function passagesOf(picked: Picked[]): Passage[] {
  const out: Passage[] = [];
  for (const p of [...picked].sort((a, b) => a.ord - b.ord || a.ch - b.ch || a.v - b.v)) {
    const run = out[out.length - 1];
    if (run && run.book === p.book && run.chapter === p.ch && run.last === p.v - 1) run.last = p.v;
    else out.push({ book: p.book, chapter: p.ch, first: p.v, last: p.v });
  }
  return out;
}

/** "Romans 8:28–30, 32; 9:1; 1 Corinthians 13". */
export function passageLabel(passages: Passage[]): string {
  let out = "";
  passages.forEach((p, i) => {
    const before = passages[i - 1];
    const verses = p.first === null ? "" : p.first === p.last ? `${p.first}` : `${p.first}–${p.last}`;
    const sameBook = before?.book === p.book;
    if (sameBook && before.chapter === p.chapter && before.first !== null && verses) out += `, ${verses}`;
    else out += `${i ? "; " : ""}${sameBook ? "" : `${p.book} `}${p.chapter}${verses && `:${verses}`}`;
  });
  return out;
}

export const chapterKey = (book: string, chapter: number) => `${book}|${chapter}`;

/** Where marks go: at a key (verseKey, or chapterKey for a whole chapter), the entries that begin
 *  there; and every verse an entry covers. */
export type Marks = { at: Map<string, string[]>; covered: Set<string> };

export function marksOf(entries: Entry[]): Marks {
  const marks: Marks = { at: new Map(), covered: new Set() };
  for (const e of entries)
    for (const p of e.passages) {
      const key = p.first === null ? chapterKey(p.book, p.chapter) : verseKey(p.book, p.chapter, p.first);
      const here = marks.at.get(key) ?? [];
      if (!here.includes(e.id)) marks.at.set(key, [...here, e.id]);
      if (p.first !== null) for (let v = p.first; v <= p.last!; v++) marks.covered.add(verseKey(p.book, p.chapter, v));
    }
  return marks;
}

// ---- Finding entries

const byDate = (a: Entry, b: Entry) => b.created.localeCompare(a.created) || a.id.localeCompare(b.id);

/** Newest first, or in the Bible's order (entries on no passage last). */
export function sorted(entries: Entry[], order: "date" | "bible", books: string[]): Entry[] {
  if (order === "date") return [...entries].sort(byDate);
  const place = (e: Entry) => {
    const p = e.passages[0];
    return p ? books.indexOf(p.book) * 1e6 + p.chapter * 1e3 + (p.first ?? 0) : Infinity;
  };
  return [...entries].sort((a, b) => {
    const [x, y] = [place(a), place(b)];
    return x === y ? byDate(a, b) : x - y;
  });
}

/** "romans 8", "Rom. 8:28", "1 cor 13:4-7", "psalms" as a passage; null if it isn't one. Books go
 *  by the start of their names (three letters or more, or "ps"). */
export function asPassage(query: string, books: string[]): { books: string[]; chapter: number | null; first: number | null; last: number | null } | null {
  const m = /^\s*((?:[123]\s*)?[a-z][a-z ]*?)\.?\s*(?:(\d{1,3})(?:\s*:\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?)?)?\s*$/i.exec(query);
  if (!m) return null;
  let name = m[1].toLowerCase().replace(/^([123])\s*/, "$1 ").replace(/\s+/g, " ");
  if (name === "psalms" || name === "ps") name = "psalm";
  if (name.replace(/^[123] /, "").length < 3) return null;
  const exact = books.filter((b) => b.toLowerCase() === name);
  const found = exact.length ? exact : books.filter((b) => b.toLowerCase().startsWith(name));
  if (!found.length) return null;
  const first = m[3] ? +m[3] : null;
  return { books: found, chapter: m[2] ? +m[2] : null, first, last: m[4] ? +m[4] : first };
}

const on = (p: Passage, q: NonNullable<ReturnType<typeof asPassage>>) =>
  q.books.includes(p.book) &&
  (q.chapter === null || q.chapter === p.chapter) &&
  (q.first === null || p.first === null || (p.first <= q.last! && p.last! >= q.first));

/** Text without accents or case, the same length as before, so places in it still match. */
const plain = (s: string) =>
  [...s].map((c) => {
    const d = c.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
    return d.length === c.length ? d : c;
  }).join("").replace(/[’‘]/g, "'");

const wordsOf = (query: string) => plain(query).split(/\s+/).filter(Boolean);

export type Filters = { book: string; from: string; to: string }; // dates: YYYY-MM-DD, "" for any

/** The day an entry was begun, where the reader is: YYYY-MM-DD. */
export function dayOf(e: Entry): string {
  const d = new Date(e.created);
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

/** The entries with every word of the query (the start or middle of a word will do), or on the
 *  passage it names; within the filters. */
export function search(entries: Entry[], query: string, filters: Filters, books: string[]): Entry[] {
  const words = wordsOf(query);
  const passage = asPassage(query, books);
  return entries.filter((e) => {
    if (filters.book && !e.passages.some((p) => p.book === filters.book)) return false;
    const day = dayOf(e);
    if ((filters.from && day < filters.from) || (filters.to && day > filters.to)) return false;
    if (!words.length) return true;
    if (passage && e.passages.some((p) => on(p, passage))) return true;
    const text = plain(e.text);
    return words.every((w) => text.includes(w));
  });
}

/** An entry's first lines, or the part around the first word found, with the words found marked. */
export function excerpt(text: string, query: string, most = 220): Piece[] {
  const flat = text.replace(/\s+/g, " ").trim();
  const low = plain(flat);
  const words = wordsOf(query);
  const places = words.map((w) => low.indexOf(w)).filter((i) => i >= 0);
  const first = places.length ? Math.min(...places) : 0;
  let start = first > most / 2 ? flat.lastIndexOf(" ", first - most / 4) + 1 : 0;
  if (start < 0) start = 0;
  const part = flat.slice(start, start + most);
  const lowPart = low.slice(start, start + most);
  const hits: [number, number][] = [];
  for (const w of places.length ? words : [])
    for (let i = lowPart.indexOf(w); i >= 0; i = lowPart.indexOf(w, i + w.length)) hits.push([i, i + w.length]);
  hits.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  const out: Piece[] = start ? [{ text: "… ", mark: false }] : [];
  let at = 0;
  for (const [s, e] of hits) {
    if (s < at) continue;
    if (s > at) out.push({ text: part.slice(at, s), mark: false });
    out.push({ text: part.slice(s, e), mark: true });
    at = e;
  }
  if (at < part.length) out.push({ text: part.slice(at), mark: false });
  if (start + most < flat.length) out.push({ text: " …", mark: false });
  return out;
}

/** "19 December 2026". */
export const longDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

/** The whole journal as one Markdown document, oldest first. */
export function asMarkdown(entries: Entry[]): string {
  const parts = [...entries].sort(byDate).reverse().map((e) => {
    const passage = passageLabel(e.passages);
    return `## ${longDate(e.created)}${passage && ` · ${passage}`}\n\n${e.text.trim()}\n`;
  });
  return `# My Bible journal\n\n${parts.join("\n")}`;
}

/** The template until the reader writes their own (My journal): questions after the pattern of
 *  Luther's "A Simple Way to Pray": instruction, thanksgiving, confession, prayer. */
export const STANDARD_TEMPLATE = "What does it say?\n\n\nWhat does it teach?\n\n\nWhat should I thank God for, confess, ask?";

/** An entry with the template added after what is already written. */
export const withTemplate = (text: string, template: string) =>
  `${text.trim() ? `${text.trimEnd()}\n\n` : ""}${template.trim()}\n\n`;

// ---- Keeping them

export type Api = {
  list(): Promise<{ entries: Entry[]; books: string[]; template: string | null }>;
  /** current: how the entry stands on the server, when it had changed (null: deleted). */
  save(e: Entry): Promise<{ saved: Entry } | { current: Entry | null }>;
  remove(id: string): Promise<void>;
  removeAll(): Promise<void>;
  setTemplate(text: string | null): Promise<void>;
};

async function call(url: string, init?: RequestInit): Promise<Response> {
  const r = await fetch(url, init);
  if (r.ok || r.status === 409) return r;
  if (r.status === 401) window.dispatchEvent(new Event(SIGNED_OUT));
  const detail = (await r.json().catch(() => ({}))).detail;
  throw new ApiError(r.status, typeof detail === "string" ? detail : r.statusText || "That didn't work.");
}

const server: Api = {
  list: async () => (await call("/api/journal")).json(),
  save: async (e) => {
    const body = JSON.stringify({ passages: e.passages, text: e.text, revision: e.revision });
    const r = await call(`/api/journal/${e.id}`, { method: "PUT", headers: { "content-type": "application/json" }, body });
    const d = await r.json();
    return r.status === 409 ? { current: d.current } : { saved: d };
  },
  remove: async (id) => {
    await call(`/api/journal/${id}`, { method: "DELETE" }).catch((e) => {
      if (!(e instanceof ApiError && e.status === 404)) throw e; // already gone
    });
  },
  removeAll: async () => void (await call("/api/journal", { method: "DELETE" })),
  setTemplate: async (text) =>
    void (await call("/api/journal/template", {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text }),
    })),
};

/** saved; waiting (for the typing to stop) or saving; failed (tried again by itself); refused (the
 *  server won't take it as it is: too long, or the journal is full); blank (nothing to save). */
export type Status = "saved" | "waiting" | "failed" | "refused" | "blank";

export type State = {
  entries: Entry[];
  books: string[];
  template: string | null; // the reader's own; null: STANDARD_TEMPLATE
  ready: boolean;
  error: string | null;
  status: Record<string, Status>;
  why: Record<string, string>; // why an entry was refused
  /** An entry kept under a new ID, because the one it was had changed somewhere else. */
  moved: Record<string, string>;
};

const EMPTY: State = { entries: [], books: [], template: null, ready: false, error: null, status: {}, why: {}, moved: {} };

export const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");

export class Journal {
  state: State = EMPTY;
  private user: string | null = null;
  private listeners = new Set<() => void>();
  private timers = new Map<string, ReturnType<typeof setTimeout>>();
  private saving = new Map<string, Promise<void>>();
  private sent = new Map<string, string>(); // the text last sent, in case its answer was lost
  private kept = new Map<string, string>(); // the text last known saved

  constructor(private api: Api, private pause = 800, private retry = 5000) {}

  subscribe = (f: () => void) => {
    this.listeners.add(f);
    return () => void this.listeners.delete(f);
  };
  snapshot = () => this.state;
  private set(change: Partial<State>) {
    this.state = { ...this.state, ...change };
    this.listeners.forEach((f) => f());
  }
  private mark(id: string, status: Status, why = "") {
    this.set({ status: { ...this.state.status, [id]: status }, why: { ...this.state.why, [id]: why } });
  }
  find = (id: string): Entry | undefined => {
    while (this.state.moved[id]) id = this.state.moved[id];
    return this.state.entries.find((e) => e.id === id);
  };
  private unsavedIds = () =>
    this.state.entries.filter((e) => ["waiting", "failed", "refused"].includes(this.state.status[e.id])).map((e) => e.id);
  /** Whether some words aren't saved yet. */
  unsaved = () => this.unsavedIds().length > 0;

  /** Fetch this reader's entries. Words typed and not yet saved stay, if they are the same reader's. */
  async open(user: string) {
    if (this.user !== user) this.forget();
    this.user = user;
    try {
      const { entries, books, template } = await this.api.list();
      if (this.user !== user) return;
      const mine = this.unsavedIds().map((id) => this.find(id)!);
      const ids = new Set(mine.map((e) => e.id));
      for (const e of entries) if (!ids.has(e.id)) this.kept.set(e.id, e.text);
      this.set({ entries: [...mine, ...entries.filter((e) => !ids.has(e.id))], books, template, ready: true, error: null });
      for (const id of ids) this.later(id, 0);
    } catch (e) {
      if (this.user === user) this.set({ error: e instanceof Error ? e.message : String(e) });
    }
  }

  /** Signed out: keep only words not yet saved, until the same reader is back. */
  close() {
    this.timers.forEach(clearTimeout);
    this.timers.clear();
    const ids = new Set(this.unsavedIds());
    this.set({ entries: this.state.entries.filter((e) => ids.has(e.id)), template: null, ready: false });
  }

  private forget() {
    this.timers.forEach(clearTimeout);
    for (const m of [this.timers, this.saving, this.sent, this.kept]) m.clear();
    this.set(EMPTY);
  }

  /** A new, empty entry. It is saved once it has words. */
  begin(passages: Passage[]): string {
    const id = newId();
    const now = new Date().toISOString();
    this.set({ entries: [{ id, passages, text: "", created: now, updated: now, revision: 0 }, ...this.state.entries] });
    this.mark(id, "blank");
    return id;
  }

  write(id: string, text: string) {
    const e = this.find(id);
    if (!e || e.text === text) return;
    this.change(e.id, { text });
    if (!text.trim()) {
      clearTimeout(this.timers.get(e.id));
      this.mark(e.id, "blank");
    } else {
      this.mark(e.id, "waiting");
      this.later(e.id, this.pause);
    }
  }

  /** The editor was closed on an entry emptied but not deleted: its last saved words come back. */
  leave(id: string) {
    const e = this.find(id);
    const kept = e && this.kept.get(e.id);
    if (e && kept !== undefined && this.state.status[e.id] === "blank") this.write(e.id, kept);
  }

  private change(id: string, c: Partial<Entry>) {
    this.set({ entries: this.state.entries.map((e) => (e.id === id ? { ...e, ...c } : e)) });
  }

  private later(id: string, ms: number) {
    clearTimeout(this.timers.get(id));
    this.timers.set(id, setTimeout(() => void this.save(id), ms));
  }

  /** Save now whatever isn't saved yet. */
  async flush() {
    await Promise.all(this.unsavedIds().map((id) => this.save(id)));
  }

  private async save(id: string): Promise<void> {
    clearTimeout(this.timers.get(id));
    const before = this.saving.get(id);
    if (before) await before; // one save of an entry at a time; then whatever was typed meanwhile
    const e = this.state.entries.find((x) => x.id === id);
    if (!e || !e.text.trim() || !["waiting", "failed", "refused"].includes(this.state.status[id])) return;
    if (this.saving.has(id)) return this.saving.get(id);
    const run = this.send(e).finally(() => this.saving.get(id) === run && this.saving.delete(id));
    this.saving.set(id, run);
    return run;
  }

  private async send(e: Entry) {
    const { user } = this;
    const lastSent = this.sent.get(e.id);
    this.sent.set(e.id, e.text);
    let r: Awaited<ReturnType<Api["save"]>>;
    try {
      r = await this.api.save(e);
    } catch (err) {
      if (this.user !== user || !this.find(e.id)) return;
      if (lastSent !== undefined && err instanceof ApiError) this.sent.set(e.id, lastSent); // this one never arrived
      if (err instanceof ApiError && (err.status === 400 || err.status === 422))
        return this.mark(e.id, "refused", err.status === 422 ? "This entry is too long to save (50,000 characters at most)." : err.message);
      this.mark(e.id, "failed");
      if (!(err instanceof ApiError && err.status === 401)) this.later(e.id, this.retry);
      return;
    }
    if (this.user !== user) return;
    const now = this.state.entries.find((x) => x.id === e.id);
    if (!now) return; // deleted meanwhile
    if ("saved" in r) {
      this.kept.set(e.id, r.saved.text);
      this.change(e.id, { revision: r.saved.revision, created: r.saved.created, updated: r.saved.updated });
      if (now.text === e.text) this.mark(e.id, "saved");
      return;
    }
    const { current } = r;
    if (current && current.text === lastSent) {
      // our own earlier save, whose answer was lost: carry on from it
      this.change(e.id, { revision: current.revision, created: current.created });
      return this.later(e.id, 0);
    }
    // Changed or deleted somewhere else: keep both, this one under a new ID.
    const id = newId();
    const mine = { ...now, id, revision: 0 };
    this.sent.delete(e.id);
    if (current) this.kept.set(e.id, current.text);
    this.set({
      entries: [mine, ...this.state.entries.flatMap((x) => (x.id !== e.id ? [x] : current ? [current] : []))],
      moved: { ...this.state.moved, [e.id]: id },
      status: { ...this.state.status, [e.id]: "saved" },
    });
    this.mark(id, now.text.trim() ? "waiting" : "blank");
    this.later(id, 0);
  }

  async remove(id: string) {
    const e = this.find(id);
    if (!e) return;
    clearTimeout(this.timers.get(e.id));
    await this.saving.get(e.id);
    // after a save in flight: it may have been the first
    const now = this.find(e.id);
    if (now && (now.revision > 0 || this.sent.has(now.id)))
      try {
        await this.api.remove(now.id);
      } catch (err) {
        if (this.unsavedIds().includes(now.id)) this.later(now.id, this.retry); // still here: still to be saved
        throw err;
      }
    if (now) {
      clearTimeout(this.timers.get(now.id));
      this.set({ entries: this.state.entries.filter((x) => x.id !== now.id) });
    }
  }

  /** Keep the reader's own template for entries; null goes back to the standard one. */
  async setTemplate(text: string | null) {
    const { user } = this;
    await this.api.setTemplate(text);
    if (this.user === user) this.set({ template: text });
  }

  async removeAll() {
    this.timers.forEach(clearTimeout);
    await Promise.all(this.saving.values());
    this.timers.forEach(clearTimeout);
    await this.api.removeAll();
    this.sent.clear();
    this.kept.clear();
    this.set({ entries: [], status: {}, why: {} });
  }
}

export const journal = new Journal(server);

/** The journal as it is now. Entries still without a word are left out of `entries`. */
export function useJournal(): State & { written: Entry[] } {
  const s = useSyncExternalStore(journal.subscribe, journal.snapshot, journal.snapshot);
  return { ...s, written: writtenOf(s) };
}
const written = new WeakMap<Entry[], Entry[]>(); // the same list while nothing changes, for useMemo
export function writtenOf(s: State): Entry[] {
  let w = written.get(s.entries);
  if (!w) written.set(s.entries, (w = s.entries.filter((e) => e.revision > 0 || e.text.trim())));
  return w;
}

/** Fetch the journal while the app is shown, save before the page goes, and warn if it can't be. */
export function useJournalFor(user: string) {
  useEffect(() => {
    void journal.open(user);
    const out = () => journal.close();
    const hidden = () => {
      if (document.visibilityState === "hidden") void journal.flush();
    };
    const online = () => void journal.flush();
    const leaving = (e: BeforeUnloadEvent) => {
      if (!journal.unsaved()) return;
      void journal.flush();
      e.preventDefault();
    };
    window.addEventListener(SIGNED_OUT, out);
    window.addEventListener("online", online);
    window.addEventListener("beforeunload", leaving);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      window.removeEventListener(SIGNED_OUT, out);
      window.removeEventListener("online", online);
      window.removeEventListener("beforeunload", leaving);
      document.removeEventListener("visibilitychange", hidden);
    };
  }, [user]);
}
