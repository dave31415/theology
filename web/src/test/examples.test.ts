import { describe, expect, it } from "vitest";
import { pick } from "../examples";

const pool = ["a", "b", "c", "d", "e"];

describe("pick", () => {
  it("draws three different questions, preferring ones not yet asked", () => {
    for (let i = 0; i < 20; i++) {
      const got = pick(pool, new Set(["a", "b"]));
      expect(new Set(got).size).toBe(3);
      expect(got.sort()).toEqual(["c", "d", "e"]);
    }
  });
  it("tops up with asked ones when too few are left", () => {
    const got = pick(pool, new Set(["a", "b", "c", "d"]));
    expect(got[0]).toBe("e");
    expect(got).toHaveLength(3);
  });
  it("varies", () => {
    const seen = new Set(Array.from({ length: 30 }, () => pick(pool, new Set()).join()));
    expect(seen.size).toBeGreaterThan(1);
  });
});
