import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { CrossRefList } from "../components/CrossRefs";
import { cut, fromShort, hasVerses, verseParts, type CrossRef, type CrossRefs } from "../crossrefs";

const link = (ref: string, votes: number, from: string[], extra: Partial<CrossRef> = {}): CrossRef => ({
  ref,
  votes,
  reverse: false,
  from,
  proof: [],
  text: `The words of ${ref}.`,
  verses: 1,
  ...extra,
});

// Romans 8:28–30 chosen: the server merges their links (votes added up) and leaves out those within them
const merged: CrossRefs = {
  ref: "Romans 8:28–30",
  credit: "Cross-references from OpenBible.info",
  total: 4,
  first: 2,
  links: [
    link("2 Timothy 1:9", 910, ["Romans 8:28", "Romans 8:29"]),
    link("Ephesians 1:11", 808, ["Romans 8:29", "Romans 8:30"], {
      proof: [{ node_id: "wcf.3.6", marker: "3.6c", cite: "WCF 3.6" }],
    }),
    link("Proverbs 8:22–31", 9, ["Romans 8:29"], { text: "[22] The LORD possessed me " + "in the beginning of his way ".repeat(8), verses: 10 }),
    link("Jeremiah 1:5", 3, ["Romans 8:29"], { verses: 0, text: "" }),
  ],
};

describe("cross-references", () => {
  it("shows the first links with the chosen verses each is from, merged, and Show more for the rest", () => {
    const html = renderToStaticMarkup(<CrossRefList data={merged} onOpen={() => {}} />);
    expect(html).toContain("Cross-references");
    expect(html).toContain("<strong>2 Timothy 1:9</strong>");
    expect(html).toContain("(from 8:28, 8:29)");
    expect(html).toContain("also proof texts together in");
    expect(html).toContain("WCF 3.6");
    expect(html).not.toContain("Proverbs 8:22–31");
    expect(html).toContain("Show more (2)");
    expect(html).toContain("Cross-references from OpenBible.info");
  });

  it("says nothing when there are none", () => {
    expect(renderToStaticMarkup(<CrossRefList data={{ ...merged, links: [], total: 0, first: 0 }} onOpen={() => {}} />)).toBe("");
  });

  it("cuts long passages at a word, and keeps verse numbers apart", () => {
    const long = merged.links[2].text;
    const short = cut(long);
    expect(short.length).toBeLessThanOrEqual(142);
    expect(short.endsWith(" …")).toBe(true);
    expect(cut("Jesus wept.")).toBe("Jesus wept.");
    expect(verseParts("[22] The LORD possessed me. [23] I was set up")).toEqual([
      ["22", "The LORD possessed me. "],
      ["23", "I was set up"],
    ]);
    expect(verseParts("In the beginning")).toEqual([[null, "In the beginning"]]);
  });

  it("knows verses from chapters", () => {
    expect(hasVerses("John 1:1")).toBe(true);
    expect(hasVerses("Romans 8:28–30")).toBe(true);
    expect(hasVerses("Romans 8")).toBe(false);
    expect(fromShort(["Romans 8:28", "Romans 9:1"])).toBe("8:28, 9:1");
    expect(fromShort(["Romans 8:28", "1 John 1:9"])).toBe("Romans 8:28, 1 John 1:9");
  });
});
