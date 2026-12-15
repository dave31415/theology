import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { StandardCiting } from "../api";
import { InTheStandards, shortClause } from "../components/BibleView";
import { footnoteLabel, Markdown } from "../components/Markdown";
import { markedLabels } from "../components/ProofTexts";

const noop = () => {};
const WCF = "Although the light of nature … unexcusable;[^1.1a] yet are they not sufficient.[^1.1b]\n\n[^1.1a]: Rom. 2:14–15\n[^1.1b]: John 17:3";

describe("proof texts", () => {
  it("reads a footnote's label from its link", () => {
    expect(footnoteLabel("#user-content-fn-1.1a")).toBe("1.1a");
    expect(footnoteLabel("#node:wcf.1.1")).toBeNull();
  });

  it("finds the labels a passage marks, not those it only defines (the 1689's)", () => {
    expect([...markedLabels(WCF)]).toEqual(["1.1a", "1.1b"]);
    expect([...markedLabels("The Holy Scripture …\n\n[^1.1]: 2 Tim. 3:15–17")]).toEqual([]);
  });

  it("makes footnote markers buttons, with the open ones' panels after their paragraph", () => {
    const html = renderToStaticMarkup(
      <Markdown
        text={WCF}
        onPassage={noop}
        footnotes={{ onClick: noop, open: (l) => l === "1.1b", after: (ls) => ls.map((l) => <div key={l}>panel {l}</div>) }}
      />,
    );
    expect(html.match(/class="footnote-btn[^"]*"/g)).toEqual(['class="footnote-btn"', 'class="footnote-btn open"']);
    expect(html).toContain("</p><div>panel 1.1a</div><div>panel 1.1b</div>");
    // without footnotes, GFM's own links
    expect(renderToStaticMarkup(<Markdown text={WCF} onPassage={noop} />)).not.toContain("footnote-btn");
  });

  it("lists the standards citing a passage, the Westminster ones when there are many", () => {
    const item = (id: string, group: string): StandardCiting => ({
      id, work_id: id.split(".")[0], group, cite: id.toUpperCase(), marker: "a", clause: "…which maketh the Holy Scripture", span: "x",
    });
    const many = [item("wcf.1.1", "Westminster Standards"), ...Array.from({ length: 8 }, (_, i) => item(`hc.q${i}`, "Three Forms of Unity"))];
    const html = renderToStaticMarkup(<InTheStandards items={many} onOpen={noop} />);
    expect(html).toContain("In the standards");
    expect(html).toContain("WCF.1.1");
    expect(html).not.toContain("HC.Q0");
    expect(html).toContain("and 8 more");
    expect(renderToStaticMarkup(<InTheStandards items={many.slice(1, 4)} onOpen={noop} />)).toContain("HC.Q0");
    expect(renderToStaticMarkup(<InTheStandards items={[]} onOpen={noop} />)).toBe("");
    expect(shortClause("…which maketh")).toBe("which maketh");
    expect(shortClause("a ".repeat(60), 10)).toBe("a a a a a…");
  });
});
