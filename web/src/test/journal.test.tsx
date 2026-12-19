import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api";
import { openInPanel, EMPTY_PANEL } from "../components/SidePanel";
import {
  asMarkdown,
  asPassage,
  excerpt,
  Journal,
  marksOf,
  passageLabel,
  passagesOf,
  search,
  sorted,
  STANDARD_TEMPLATE,
  withTemplate,
  writtenOf,
  type Api,
  type Entry,
  type Passage,
} from "../journal";

const BOOKS = ["Genesis", "1 Samuel", "Psalm", "John", "Romans", "1 Corinthians", "1 John", "Jude"];
const v = (book: string, chapter: number, first: number | null = null, last = first): Passage => ({ book, chapter, first, last });
const entry = (id: string, text: string, passages: Passage[] = [], created = "2026-12-10T12:00:00+00:00"): Entry => ({
  id, text, passages, created, updated: created, revision: 1,
});
const pick = (book: string, ord: number, ch: number, n: number) => ({ book, ord, ch, v: n, text: "" });
const NONE = { book: "", from: "", to: "" };

describe("passages and marks", () => {
  it("joins chosen verses into runs, and names them", () => {
    const p = passagesOf([pick("Romans", 45, 8, 32), pick("Romans", 45, 8, 29), pick("Romans", 45, 8, 28), pick("Genesis", 1, 1, 1)]);
    expect(p).toEqual([v("Genesis", 1, 1), v("Romans", 8, 28, 29), v("Romans", 8, 32)]);
    expect(passageLabel(p)).toBe("Genesis 1:1; Romans 8:28–29, 32");
    expect(passageLabel([v("Romans", 8), v("Romans", 9, 1)])).toBe("Romans 8; 9:1");
    expect(passageLabel([])).toBe("");
  });

  it("marks the first verse of each run, a chapter at its title, and lines the rest", () => {
    const m = marksOf([entry("a", "x", [v("Romans", 8, 28, 30), v("Romans", 8, 35)]), entry("b", "y", [v("Romans", 8, 28)]), entry("c", "z", [v("Romans", 8)])]);
    expect(m.at.get("Romans|8|28")).toEqual(["a", "b"]);
    expect(m.at.get("Romans|8|35")).toEqual(["a"]);
    expect(m.at.get("Romans|8")).toEqual(["c"]);
    expect(m.at.has("Romans|8|29")).toBe(false);
    expect([...m.covered].sort()).toEqual(["Romans|8|28", "Romans|8|29", "Romans|8|30", "Romans|8|35"]);
  });

  it("opens an entry in its own section of the side panel", () => {
    const p = openInPanel(EMPTY_PANEL, "journal:at:Romans|8|28");
    expect([p.journal, p.open.journal]).toEqual(["at:Romans|8|28", true]);
  });
});

describe("finding entries", () => {
  const all = [
    entry("rom", "God’s providence was a comfort today.\nPrayed for Müller.", [v("Romans", 8, 28, 30)], "2026-12-10T12:00:00+00:00"),
    entry("chapter", "On no condemnation", [v("Romans", 8)], "2026-12-11T12:00:00+00:00"),
    entry("gen", "Creation", [v("Genesis", 1, 1)], "2026-12-12T12:00:00+00:00"),
    entry("none", "A prayer with no passage", [], "2026-12-13T12:00:00+00:00"),
  ];
  const find = (q: string, f = NONE) => search(all, q, f, BOOKS).map((e) => e.id);

  it("by words: all of them, parts of words, without accents, case or curly quotes", () => {
    expect(find("comfort PROVID")).toEqual(["rom"]);
    expect(find("muller")).toEqual(["rom"]);
    expect(find("god's")).toEqual(["rom"]);
    expect(find("comfort creation")).toEqual([]);
    expect(find("")).toHaveLength(4);
    expect(find("a (b")).toEqual([]); // nothing special about punctuation
  });

  it("by passage: the verses, notes on the whole chapter, a book", () => {
    expect(find("Romans 8")).toEqual(["rom", "chapter"]);
    expect(find("rom. 8:29")).toEqual(["rom", "chapter"]);
    expect(find("Rom 8:31-39")).toEqual(["chapter"]);
    expect(find("Romans 9")).toEqual([]);
    expect(find("Genesis")).toEqual(["gen"]);
    expect(asPassage("1 cor 13", BOOKS)?.books).toEqual(["1 Corinthians"]);
    expect(asPassage("john 3", BOOKS)?.books).toEqual(["John"]); // not 1 John
    expect(asPassage("psalms 23", BOOKS)?.books).toEqual(["Psalm"]);
    expect(asPassage("to 8", BOOKS)).toBeNull();
  });

  it("within a book and dates, in either order", () => {
    expect(find("", { ...NONE, book: "Romans" })).toEqual(["rom", "chapter"]);
    expect(find("", { ...NONE, from: "2026-12-11", to: "2026-12-12" })).toEqual(["chapter", "gen"]);
    expect(sorted(all, "date", BOOKS).map((e) => e.id)).toEqual(["none", "gen", "chapter", "rom"]);
    expect(sorted(all, "bible", BOOKS).map((e) => e.id)).toEqual(["gen", "chapter", "rom", "none"]);
  });

  it("shows the part of an entry where the words are, marked", () => {
    const long = `${"filler ".repeat(60)}the Müller orphans${" more".repeat(60)}`;
    const got = excerpt(long, "muller");
    expect(got.filter((p) => p.mark).map((p) => p.text)).toEqual(["Müller"]);
    expect(got[0].text).toBe("… ");
    expect(excerpt("Short.", "")).toEqual([{ text: "Short.", mark: false }]);
  });

  it("writes it all out, oldest first", () => {
    const md = asMarkdown(all);
    expect(md).toContain("## 10 December 2026 · Romans 8:28–30\n\nGod’s providence");
    expect(md.indexOf("providence")).toBeLessThan(md.indexOf("no passage"));
    expect(withTemplate("Mine", STANDARD_TEMPLATE)).toMatch(/^Mine\n\nWhat does it say\?/);
    expect(withTemplate("", "Observe\n\nApply\n")).toBe("Observe\n\nApply\n\n");
  });
});

/** The server's rules (src/theo/journal.py), kept in memory. */
class Fake implements Api {
  stored = new Map<string, Entry>();
  saves = 0;
  fail: "before" | "after" | ApiError | null = null; // the network fails before or after a save arrives
  list = async () => ({ entries: [...this.stored.values()], books: BOOKS, template: this.template });
  template: string | null = null;
  setTemplate = async (t: string | null) => void (this.template = t);
  save = async (e: Entry) => {
    this.saves++;
    if (this.fail === "before") throw new TypeError("Failed to fetch");
    if (this.fail instanceof ApiError) throw this.fail;
    const now = this.stored.get(e.id);
    if (now && now.text === e.text) return { saved: now };
    if ((now?.revision ?? 0) !== e.revision) return { current: now ?? null };
    const saved = { ...e, revision: e.revision + 1 };
    this.stored.set(e.id, saved);
    if (this.fail === "after") throw new TypeError("Failed to fetch");
    return { saved };
  };
  remove = async (id: string) => void this.stored.delete(id);
  removeAll = async () => this.stored.clear();
  texts = () => [...this.stored.values()].map((e) => e.text).sort();
}

describe("saving", () => {
  let api: Fake;
  let j: Journal;
  beforeEach(async () => {
    vi.useFakeTimers();
    api = new Fake();
    j = new Journal(api);
    await j.open("anna");
  });
  afterEach(() => vi.useRealTimers());
  const wait = (ms = 1000) => vi.advanceTimersByTimeAsync(ms);

  it("waits for the typing to stop, and keeps nothing without words", async () => {
    const id = j.begin([v("Romans", 8, 28)]);
    expect(writtenOf(j.state)).toEqual([]);
    await wait();
    expect(api.saves).toBe(0);
    j.write(id, "T");
    j.write(id, "Two words");
    expect(j.unsaved()).toBe(true);
    await wait();
    expect([api.saves, api.texts(), j.unsaved()]).toEqual([1, ["Two words"], false]);
    j.write(id, "Three words now");
    await wait();
    expect(api.texts()).toEqual(["Three words now"]);
  });

  it("tries again until it is saved, once even if an answer was lost", async () => {
    const id = j.begin([]);
    api.fail = "before";
    j.write(id, "One");
    await wait();
    expect(j.state.status[id]).toBe("failed");
    api.fail = "after"; // it arrives, but we don't hear
    await wait(5000);
    expect(j.state.status[id]).toBe("failed");
    j.write(id, "One and more");
    api.fail = null;
    await wait(6000);
    expect(api.texts()).toEqual(["One and more"]);
    expect(j.state.status[id]).toBe("saved");
    expect(j.state.entries).toHaveLength(1);
  });

  it("keeps both when an entry was changed, or deleted, somewhere else", async () => {
    const id = j.begin([]);
    j.write(id, "First");
    await wait();
    api.stored.set(id, { ...api.stored.get(id)!, text: "From the phone", revision: 2 });
    j.write(id, "From the laptop");
    await wait();
    await wait();
    expect(api.texts()).toEqual(["From the laptop", "From the phone"]);
    expect(j.find(id)!.text).toBe("From the laptop"); // the open editor follows its own words
    expect(j.state.entries).toHaveLength(2);

    api.stored.clear();
    j.write(id, "Still writing");
    await wait();
    await wait();
    expect(api.texts()).toEqual(["Still writing"]);
  });

  it("says why an entry is refused, and doesn't keep asking", async () => {
    const id = j.begin([]);
    api.fail = new ApiError(400, "Your journal is full (5,000 entries).");
    j.write(id, "One too many");
    await wait(60_000);
    expect([api.saves, j.state.status[id], j.state.why[id]]).toEqual([1, "refused", "Your journal is full (5,000 entries)."]);
  });

  it("brings back the saved words of an entry emptied and left, and deletes only when asked", async () => {
    const id = j.begin([]);
    j.write(id, "Keep me");
    await wait();
    j.write(id, "");
    await wait();
    expect(api.texts()).toEqual(["Keep me"]);
    j.leave(id);
    expect(j.find(id)!.text).toBe("Keep me");
    await j.remove(id);
    await wait(10_000);
    expect([api.texts(), j.state.entries]).toEqual([[], []]);
  });

  it("keeps the reader's own template, and forgets it when they sign out", async () => {
    await j.setTemplate("Observe");
    expect([j.state.template, api.template]).toEqual(["Observe", "Observe"]);
    j.close();
    expect(j.state.template).toBeNull();
    await j.open("anna");
    expect(j.state.template).toBe("Observe");
    await j.setTemplate(null);
    expect(api.template).toBeNull();
  });

  it("signing out leaves nothing for the next reader; unsaved words wait for the same one", async () => {
    const id = j.begin([]);
    j.write(id, "Saved");
    await wait();
    const other = j.begin([]);
    api.fail = "before";
    j.write(other, "Not yet saved");
    await wait();
    j.close();
    expect(j.state.entries.map((e) => e.text)).toEqual(["Not yet saved"]);
    api.fail = null;
    await j.open("anna");
    await wait();
    expect(api.texts()).toEqual(["Not yet saved", "Saved"]);

    j.close();
    api.stored.clear();
    await j.open("ben");
    await wait(10_000);
    expect([j.state.entries, api.texts()]).toEqual([[], []]);
  });
});
