// Through the centuries, in the Bible reader: the pure parts (HistoryView.tsx draws them).

/** One thing an era has on the passage (st.index.history): commentary on it, a sermon on it, or a
 *  section that cites it, with the sentence (`mark`: where the reference is in it). */
export type HistoryItem = {
  kind: "on" | "sermon" | "cites";
  node_id: string;
  work_id: string;
  author: string;
  name: string; // whose reading it is: "Augustine", "Calvin", "JFB"
  work: string;
  year: number | null;
  cite: string;
  span?: string; // on, sermon
  title?: string; // sermon
  refs?: string[]; // cites
  excerpt?: string;
  mark?: [number, number] | null;
  focus?: number;
  quotes?: boolean;
};
export type HistoryEra = { id: string; name: string; years: string; items: HistoryItem[]; more: number };
export type History = { ref: string; eras: HistoryEra[]; shown: number };

/** The panel target for the note on how a passage was read over time. */
export const historyTarget = (passage: string) => `history:${passage}`;

/** The excerpt in three parts: before the reference, the reference, after (no mark: all before). */
export function splitMark(text: string, mark: [number, number] | null | undefined): [string, string, string] {
  if (!mark || mark[0] < 0 || mark[1] > text.length || mark[0] >= mark[1]) return [text, "", ""];
  return [text.slice(0, mark[0]), text.slice(mark[0], mark[1]), text.slice(mark[1])];
}

/** Where in the work an item is, without whose it is (the name is shown already):
 *  "Calvin, Inst. Bk 3 ch. 22" -> "Inst. Bk 3 ch. 22"; "Dort I.10" -> "I.10". */
export function where(item: Pick<HistoryItem, "name" | "cite">): string {
  const { name, cite } = item;
  if (cite.startsWith(name + ", ")) return cite.slice(name.length + 2);
  if (cite.startsWith(name + " ")) return cite.slice(name.length + 1);
  return cite.replace(/^[^,"]*, /, "");
}

/** An era's items as shown at first: all the commentary and sermons, and the first `shown` of
 *  the sections that cite it; `hidden` is how many of those are left for "N more". */
export function visible(era: HistoryEra, shown: number, all: boolean): { items: HistoryItem[]; hidden: number } {
  const cites = era.items.filter((i) => i.kind === "cites");
  const rest = era.items.filter((i) => i.kind !== "cites");
  if (all || cites.length <= shown) return { items: era.items, hidden: 0 };
  return { items: [...rest, ...cites.slice(0, shown)], hidden: cites.length - shown };
}

// Which tab of "On this passage" the reader last chose, remembered per browser.
export type PassageTab = "commentaries" | "history";
const TAB_KEY = "theo.passageTab";

export function loadPassageTab(): PassageTab {
  try {
    return localStorage.getItem(TAB_KEY) === "history" ? "history" : "commentaries";
  } catch {
    return "commentaries";
  }
}

export function savePassageTab(tab: PassageTab): void {
  try {
    localStorage.setItem(TAB_KEY, tab);
  } catch {
    /* private mode: not remembered */
  }
}
