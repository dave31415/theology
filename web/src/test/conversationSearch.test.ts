import { describe, expect, it } from "vitest";
import { dayMonth, markWords, markedPieces, turnTarget, wordRanges } from "../conversationSearch";

describe("markedPieces", () => {
  it("turns the server's marks into emphasis, never HTML", () => {
    expect(markedPieces("…the \u0002Sabbath\u0003 is <b>kept</b>")).toEqual([
      { text: "…the ", mark: false },
      { text: "Sabbath", mark: true },
      { text: " is <b>kept</b>", mark: false },
    ]);
    expect(markedPieces("no marks")).toEqual([{ text: "no marks", mark: false }]);
    expect(markedPieces("a stray \u0002mark")).toEqual([{ text: "a stray mark", mark: false }]);
  });
});

describe("wordRanges", () => {
  it("finds whole words in any case", () => {
    expect(wordRanges("Recreation, recreations and RECREATION.", ["recreation"])).toEqual([[0, 10], [28, 38]]);
    expect(wordRanges("Lord's day", ["lord's", "day"])).toEqual([[0, 6], [7, 10]]);
    expect(wordRanges("a (b) c", ["(b)"])).toEqual([[2, 5]]);   // regex characters are plain
    expect(wordRanges("anything", [])).toEqual([]);
  });

  it("marks the words in a result's question", () => {
    expect(markWords("Which day is the Sabbath?", ["sabbath"])).toEqual([
      { text: "Which day is the ", mark: false },
      { text: "Sabbath", mark: true },
      { text: "?", mark: false },
    ]);
  });
});

describe("turnTarget", () => {
  it("opens a result at its question", () => {
    expect(turnTarget(["q0", "q1", "q2"], [], 1)).toBe("q1");
    // a conversation whose transcript is gone: the saved Markdown's turns
    expect(turnTarget([], ["m0", "m1"], 1)).toBe("m1");
    // a conversation that has since lost questions: the nearest
    expect(turnTarget(["q0", "q1"], [], 5)).toBe("q1");
    expect(turnTarget([], [], 0)).toBeNull();
  });
});

describe("dayMonth", () => {
  it("gives the day and month, and the year when it isn't this one", () => {
    const now = new Date("2026-12-10T12:00:00");
    expect(dayMonth("2026-12-03", now)).toBe("3 December");
    expect(dayMonth("2025-11-27", now)).toBe("27 November 2025");
    expect(dayMonth("nonsense", now)).toBe("nonsense");
  });
});
