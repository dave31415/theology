import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Item } from "../components/HistoryView";
import { EMPTY_PANEL, openInPanel } from "../components/SidePanel";
import { historyTarget, splitMark, visible, where, type HistoryEra, type HistoryItem } from "../history";

const cite = (n: number, focus: number): HistoryItem => ({
  kind: "cites",
  node_id: `hodge.${n}`,
  work_id: "hodge",
  author: "Charles Hodge",
  name: "Hodge",
  work: "Systematic Theology",
  year: 1871,
  cite: `Hodge, ST II ch. ${n}`,
  refs: ["John 6:44"],
  excerpt: "Christ tells the Jews (John vi. 44), “No man can come to me.”",
  mark: [23, 34],
  focus,
});

describe("through the centuries", () => {
  it("emphasises the reference in the sentence that cites it", () => {
    expect(splitMark("Christ tells the Jews (John vi. 44), “No man…”", [23, 34])).toEqual([
      "Christ tells the Jews (",
      "John vi. 44",
      "), “No man…”",
    ]);
    expect(splitMark("in a footnote", null)).toEqual(["in a footnote", "", ""]);
    expect(splitMark("short", [2, 40])).toEqual(["short", "", ""]);
    const html = renderToStaticMarkup(<Item item={cite(8, 0.2)} onOpen={() => {}} />);
    expect(html).toContain("<q class=\"history-excerpt\">Christ tells the Jews (<strong>John vi. 44</strong>)");
    expect(html).toContain("ST II ch. 8");
    expect(html).not.toContain(">Hodge, ST");
  });

  it("names where an item is without repeating whose it is", () => {
    expect(where({ name: "Calvin", cite: "Calvin, Inst. Bk 3 ch. 22, p. 2211" })).toBe("Inst. Bk 3 ch. 22, p. 2211");
    expect(where({ name: "Calvin", cite: "Calvin on Haggai 1:13" })).toBe("on Haggai 1:13");
    expect(where({ name: "Dort", cite: "Dort I.10" })).toBe("I.10");
    expect(where({ name: "Irenæus", cite: "Roberts and Donaldson, ANF 1 \"Irenæus\" ch. XXI" })).toBe(
      "ANF 1 \"Irenæus\" ch. XXI",
    );
  });

  it("shows every commentary and sermon, and the first few citing sections until asked for more", () => {
    const on: HistoryItem = { ...cite(0, 0), kind: "on", span: "John 6:44", node_id: "calvin_john1.ch6" };
    const era: HistoryEra = { id: "eighteenth", name: "18th", years: "1750–1900", more: 0, items: [on, ...[1, 2, 3, 4, 5, 6, 7].map((n) => cite(n, 1 / n))] };
    const first = visible(era, 5, false);
    expect(first.items.map((i) => i.node_id)).toEqual(["calvin_john1.ch6", "hodge.1", "hodge.2", "hodge.3", "hodge.4", "hodge.5"]);
    expect(first.hidden).toBe(2);
    expect(visible(era, 5, true)).toEqual({ items: era.items, hidden: 0 });
  });

  it("opens the note on how it was read in the commentary section", () => {
    const p = openInPanel(EMPTY_PANEL, historyTarget("John 6:44"));
    expect(p.commentary).toBe("history:John 6:44");
    expect(p.open.commentary).toBe(true);
  });
});
