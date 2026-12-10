import { describe, expect, it } from "vitest";
import { familyBlock, familyTitle, parseFamilySpec } from "../familySpec";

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
