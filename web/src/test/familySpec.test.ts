import { describe, expect, it } from "vitest";
import { familyBlock, familyTitle, lineageText, parseFamilySpec } from "../familySpec";

describe("parseFamilySpec", () => {
  it("reads a title, root and focus", () => {
    const s = parseFamilySpec("title: Abraham's family\nroot: abraham_58\nfocus: isaac_616\nnote: ignored");
    expect(s).toEqual({ title: "Abraham's family", root: "abraham_58", focus: "isaac_616" });
  });
  it("takes a block with no keys as the root", () => {
    const s = parseFamilySpec("abraham_58\n");
    expect(s.root).toBe("abraham_58");
    expect(familyTitle(s)).toBe("Family tree");
  });
  it("writes the block back, opening on someone else", () => {
    const s = parseFamilySpec("title: Abraham's family\nroot: abraham_58");
    expect(parseFamilySpec(familyBlock(s, "isaac_616"))).toEqual({ ...s, focus: "isaac_616" });
    expect(familyBlock(s, "abraham_58")).toBe("title: Abraham's family\nroot: abraham_58");
  });
});

describe("lineageText", () => {
  it("counts ancestors and descendants, leaving out a side with none", () => {
    expect(lineageText({ ancestors: 21, descendants: 731 })).toEqual({
      short: "↑21 ↓731",
      words: "21 known ancestors, 731 known descendants",
    });
    expect(lineageText({ ancestors: 1, descendants: 0 })).toEqual({ short: "↑1", words: "1 known ancestor" });
    expect(lineageText({ ancestors: 0, descendants: 0 })).toEqual({ short: "", words: "" });
  });
});
