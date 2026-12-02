import { describe, expect, it } from "vitest";
import { content, listItems, paragraphs } from "../content";

describe("text files", () => {
  it("splits paragraphs and joins wrapped lines", () => {
    expect(paragraphs("One\ntwo.\n\n  \nThree.\n")).toEqual(["One two.", "Three."]);
  });
  it("reads only list items", () => {
    expect(listItems("# Title\n\nIntro line.\n\n- First?\n* Second?\n-not one\n")).toEqual(["First?", "Second?"]);
  });
  it("loads the app's texts", () => {
    expect(content.welcome[0]).toBe("Ask a question in theology.");
    expect(content.examples).toHaveLength(18);
    expect(content.examples).toContain("What is justification?");
    expect(content.inviteMessage).toContain("{link}");
    expect(content.inviteMessage.startsWith("I've been building")).toBe(true);
  });
});
