import { describe, expect, it } from "vitest";
import { savedQuestion } from "../components/AnswerView";
import type { SavedTurn } from "../api";
import { fromSaved } from "../saved";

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

describe("fromSaved", () => {
  const saved: SavedTurn = {
    question: "What is our only comfort?",
    answer: "That we belong to Christ.\n\n**Sources**\n- [HC Q. 1](#node:hc.ld1.q1)",
    extended: "The thorough version.",
    terse: { text: "Belonging to Christ.", unverified: [] },
    read: [{ id: "hc.ld1.q1", line: "HC Q. 1" }],
    steps: [{ label: "Reading HC Q. 1", detail: "uv run st read hc.ld1.q1" }],
    settings: [["Bible", "KJV"]],
    timing: { total: 41, start: 2, model: 30, tools: 5, turns: 3, tool_calls: 2 },
    cost: 0.7,
    cached: "none",
    error: null,
  };

  it("shows a saved question as the chat did, with all its versions", () => {
    const t = fromSaved(saved, "sid-1");
    expect(t.view).toBe("regular");
    expect(t.text).toBe(saved.answer);
    expect(t.versions?.extended).toBe("The thorough version.");
    // the terse version keeps the Regular answer's Sources, as when it was made
    expect(t.versions?.terse).toBe("Belonging to Christ.\n\n**Sources**\n- [HC Q. 1](#node:hc.ld1.q1)");
    expect(t.steps).toEqual([{ kind: "activity", label: "Reading HC Q. 1", detail: "uv run st read hc.ld1.q1" }]);
    expect(t.conversation).toBe("sid-1");
    expect(t.timing?.total).toBe(41);
  });

  it("offers no versions for a question that wasn't answered", () => {
    const t = fromSaved({ ...saved, answer: "", terse: null, extended: null, error: "The answer was stopped." }, null);
    expect(t.versions).toBeUndefined();
    expect(t.error).toBe("The answer was stopped.");
  });
});
