import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Runs } from "../components/HarmonyView";
import { comparable, compareLabel, harmonyTarget, labelClass, parseHarmony } from "../harmony";

describe("the confession harmony", () => {
  it("draws words only in the Westminster text struck through, only in the other underlined, the rest plain", () => {
    const html = renderToStaticMarkup(
      <Runs
        runs={[
          { op: "same", text: "There is no other head of the church but" },
          { op: "del", text: " the" },
          { op: "ins", text: " our" },
          { op: "same", text: " Lord Jesus Christ." },
        ]}
      />,
    );
    expect(html).toBe(
      '<p class="harmony-text"><span>There is no other head of the church but</span>' +
        '<del title="Only in the text above"> the</del><ins title="Only in this text"> our</ins>' +
        "<span> Lord Jesus Christ.</span></p>",
    );
  });

  it("offers a comparison on the Confession's sections and the catechisms' questions only", () => {
    expect(comparable("wcf.1.1") && comparable("savoy.20.1") && comparable("wsc.q1") && comparable("wlc1647.q109")).toBe(true);
    expect(comparable("wcf.1") || comparable("hc.ld1.q1") || comparable("hodge.vol1")).toBe(false);
    expect(compareLabel("wsc.q1")).toBe("Compare with the 1647 text");
    expect(compareLabel("wcf.1.1")).toContain("Savoy and the 1689");
  });

  it("opens the harmony in the panel, with a choice of text", () => {
    expect(parseHarmony(harmonyTarget("wcf.1.1"))).toEqual({ id: "wcf.1.1", with: "all" });
    expect(parseHarmony(harmonyTarget("wcf.1.1", "lbcf"))).toEqual({ id: "wcf.1.1", with: "lbcf" });
    expect(labelClass("Wording only")).toBe("wording");
    expect(labelClass("Not in the 1689")).toBe("absent");
    expect(labelClass("Changed")).toBe("changed");
  });
});
