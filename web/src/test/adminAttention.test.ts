import { describe, expect, it } from "vitest";
import { needs, needsSentence, signature } from "../components/admin/attention";

const none = { waiting: 0, feedback: 0, answers: 0, signins: 0, signups: 0, locked: 0, flagged: 0, total: 0 };

describe("what needs the owner", () => {
  it("is nothing when nothing is waiting", () => {
    expect(needs(none)).toEqual([]);
    expect(needsSentence(none)).toBe("");
  });

  it("says each thing and where it is dealt with", () => {
    const a = { ...none, waiting: 1, feedback: 2, signins: 3, total: 6 };
    expect(needs(a).map((n) => [n.text, n.tab])).toEqual([
      ["1 person waiting for approval", "people"],
      ["2 new feedback", "activity"],
      ["3 sign-in problems", "people"],
    ]);
    expect(needsSentence(a)).toBe("1 person waiting for approval, 2 new feedback and 3 sign-in problems");
    expect(needsSentence({ ...none, answers: 1, total: 1 })).toBe("1 answer went wrong");
  });

  it("changes its signature only when something changes", () => {
    const a = { ...none, waiting: 1, total: 1 };
    expect(signature(a)).toBe(signature({ ...a }));
    expect(signature(a)).not.toBe(signature({ ...a, feedback: 1, total: 2 }));
  });
});
