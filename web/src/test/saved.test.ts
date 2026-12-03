import { describe, expect, it } from "vitest";
import { savedQuestion } from "../components/AnswerView";

describe("savedQuestion", () => {
  it("reads a turn's question as asked", () => {
    expect(savedQuestion("## Tell me more about the Hagarenes\n\nThe Hagarenes were…")).toBe(
      "Tell me more about the Hagarenes",
    );
    // a long or many-line question is quoted under "## Question"
    expect(savedQuestion("## Question\n\n> First line,\n> second line.\n\nThe answer.")).toBe("First line,\nsecond line.");
    expect(savedQuestion("No heading")).toBe("");
  });
});
