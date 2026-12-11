import { describe, expect, it } from "vitest";
import { footnoteLabel, labelKey, markUnmarked, parseTarget, proofTarget } from "../proofs";

describe("proof texts", () => {
  it("reads the label a footnote marker links to", () => {
    expect(footnoteLabel("#user-content-fn-1.1a")).toBe("1.1a");
    expect(footnoteLabel("#user-content-user-content-fn-q1b")).toBe("q1b");
    expect(footnoteLabel("#node:wcf.1.1")).toBeNull();
    expect(labelKey("Q1A")).toBe("q1a");
  });

  it("gives the 1689's unmarked footnotes a marker at the end of their paragraph", () => {
    const md = "The Holy Scripture is the only rule.\n\n[^1.1]: 2 Tim. 3:15–17\n\n## 1.2\n\nUnder the name.\n\n[^1.2]: 2 Tim. 3:16";
    const out = markUnmarked(md);
    expect(out).toContain("the only rule.[^1.1]\n\n[^1.1]:");
    expect(out).toContain("Under the name.[^1.2]\n\n[^1.2]:");
    // a footnote with a marker is left alone
    const marked = "unexcusable;[^1.1a] yet.\n\n[^1.1a]: Rom. 2:14–15";
    expect(markUnmarked(marked)).toBe(marked);
  });

  it("opens a node with a footnote's clause marked", () => {
    expect(parseTarget(proofTarget("wcf.1.1", "1.1a"))).toEqual({ id: "wcf.1.1", marker: "1.1a" });
    expect(parseTarget("wcf.1.1")).toEqual({ id: "wcf.1.1", marker: null });
  });
});
