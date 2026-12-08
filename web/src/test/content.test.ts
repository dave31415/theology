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

import { tourItems } from "../components/Landing";
import tourText from "../text/landing-tour.md?raw";

describe("the front page's screenshots (text/landing-tour.md)", () => {
  it("reads each heading, its image and the text beside it", () => {
    const items = tourItems(
      "### Ask\n\n![An answer](/landing/ask.webp)\n![Its first pane](/landing/ask-phone.webp)\n\nAsk a question,\nand read.\n\n### Read\n\nNo picture.\n",
    );
    expect(items).toEqual([
      { title: "Ask", alt: "An answer", src: "/landing/ask.webp", phone: { alt: "Its first pane", src: "/landing/ask-phone.webp" },
        text: "Ask a question,\nand read." },
      { title: "Read", alt: "", src: "", text: "No picture." },
    ]);
  });
  it("gives every screenshot in the file a description", () => {
    const items = tourItems(tourText);
    expect(items.length).toBeGreaterThan(0);
    for (const t of items) expect(t.src && t.alt && t.text).toBeTruthy();
  });
});
