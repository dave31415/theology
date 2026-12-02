import { describe, expect, it } from "vitest";
import { content, listItems, paragraphs } from "../content";

describe("text files", () => {
  it("splits paragraphs and joins wrapped lines", () => {
    expect(paragraphs("One\ntwo.\n\n  \nThree.\n")).toEqual(["One two.", "Three."]);
    expect(paragraphs("Here it is:\\\n{link}\nend")).toEqual(["Here it is:\n{link} end"]);
  });
  it("reads only list items", () => {
    expect(listItems("# Title\n\nIntro line.\n\n- First?\n* Second\n  goes on?\n-not one\n")).toEqual([
      "First?",
      "Second goes on?",
    ]);
  });
  it("loads the app's texts", () => {
    expect(content.welcome[0]).toBe("Ask a question in theology.");
    expect(content.examples).toHaveLength(18);
    expect(content.examples).toContain("What is justification?");
    expect(content.inviteMessage).toContain("{link}");
    expect(content.inviteMessage.startsWith("I've been building")).toBe(true);
    expect(content.inviteMessage).toContain("about\ntheology".replace("\n", " "));
    expect(content.inviteMessage).toContain("{days} days):\n{link}\n\nAfter that");
    expect(content.examples).toContain(
      "How do the Heidelberg Catechism and the Westminster Shorter Catechism explain the Ten Commandments?",
    );
  });
});
