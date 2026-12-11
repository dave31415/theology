import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Markdown } from "../components/Markdown";
import type { FootnoteView } from "../components/ProofTexts";
import type { Footnote } from "../proofs";

const note = (marker: string, ref: string): Footnote => ({
  node_id: "wcf1647.1.1",
  marker,
  text: ref,
  clause: "",
  marked: true,
  refs: [{ ref, verses: [{ chapter: 1, verse: 20, text: "For the invisible things of him", omitted: false }] }],
});

const md = "Although the light of nature … as to leave men inexcusable;[^1.1.1] yet are they not sufficient.[^1.1.2]\n\n[^1.1.1]: Rom. 1:19–20\n[^1.1.2]: 1 Cor. 1:21";

function view(open: string[], highlight: string | null): FootnoteView {
  return {
    open: new Set(open),
    toggle: () => {},
    byKey: new Map([["1.1.1", note("1.1.1", "Romans 1:19–20")], ["1.1.2", note("1.1.2", "1 Corinthians 1:21")]]),
    highlight,
    onOpen: () => {},
  };
}

describe("proof texts in a confession", () => {
  it("draws the markers as buttons, the open one's verses under the paragraph, and its clause marked", () => {
    const html = renderToStaticMarkup(<Markdown text={md} onPassage={() => {}} footnotes={view(["1.1.1"], "1.1.2")} />);
    expect(html.match(/class="fn-btn/g)?.length).toBe(2);
    expect(html).toContain('aria-expanded="true"');
    expect(html).toContain("For the invisible things of him");
    expect(html).toContain("Romans 1:19–20");
    expect(html).not.toContain("1 Corinthians 1:21</strong>");      // that one is closed
    expect(html).toMatch(/<mark[^>]*class="proof-clause"[^>]*> yet are they not sufficient\.<\/mark>/);
  });

  it("leaves the footnotes as they are without proof texts", () => {
    const html = renderToStaticMarkup(<Markdown text={md} onPassage={() => {}} />);
    expect(html).not.toContain("fn-btn");
    expect(html).toContain('href="#user-content-fn-1.1.1"');
  });
});
