import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { DiffRuns, parseHarmony, SectionView } from "../components/HarmonyView";
import { passageId } from "../components/Markdown";

const noop = () => {};

describe("the confession harmony", () => {
  it("draws a diff as struck, underlined and plain runs", () => {
    const html = renderToStaticMarkup(
      <DiffRuns
        runs={[
          { op: "same", text: "Baptism is" },
          { op: "del", text: " a sacrament" },
          { op: "ins", text: " an ordinance" },
          { op: "same", text: " of the new testament" },
        ]}
      />,
    );
    expect(html).toBe(
      '<p class="harmony-diff"><span>Baptism is</span><del class="hd-del" title="Only in this text"> a sacrament</del>' +
        '<ins class="hd-ins" title="Only in the other"> an ordinance</ins><span> of the new testament</span></p>',
    );
  });

  it("labels each comparison, says when a section has no counterpart, and marks the note", () => {
    const html = renderToStaticMarkup(
      <SectionView
        onOpen={noop}
        c={{
          id: "wcf.28.5",
          cite: "WCF 28.5",
          options: [],
          note: "The 1689 drops it.",
          comparisons: [
            { work: "savoy", label: "Savoy (1658)", id: "savoy.29.5", cite: "Savoy 29.5", kind: "same", kind_label: "Identical", similarity: 1, runs: [{ op: "same", text: "Although…" }] },
            { work: "lbcf", label: "1689 Baptist", id: null, cite: null, kind: "missing", kind_label: "Not in the 1689", similarity: 0, runs: [] },
          ],
        }}
      />,
    );
    expect(html).toContain('<p class="harmony-note"><em>Note</em> The 1689 drops it.</p>');
    expect(html).toContain("Savoy 29.5");
    expect(html).toContain('<span class="harmony-kind missing">Not in the 1689</span>');
    expect(html.match(/harmony-diff/g)).toHaveLength(1);
  });

  it("reads its links and targets", () => {
    expect(passageId("#harmony:wcf.28.1")).toBe("harmony:wcf.28.1");
    expect(parseHarmony("harmony:wcf.28.1?with=lbcf")).toEqual({ id: "wcf.28.1", with: "lbcf" });
    expect(parseHarmony("harmony:overview")).toEqual({ id: "overview", with: "" });
  });
});
