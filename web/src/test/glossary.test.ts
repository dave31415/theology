import { beforeAll, describe, expect, it } from "vitest";
import { markTerms, setGlossary, termId, type GlossaryTerm } from "../glossary";

const term = (id: string, name: string, aka: string[] = [], underline = true): GlossaryTerm => ({
  id,
  term: name,
  aka,
  group: "theology",
  underline,
  related: [],
  short: { node: "x.y", quote: "…", cite: "Somebody", author: "Somebody" },
});

beforeAll(() =>
  setGlossary([
    term("infralapsarianism", "Infralapsarianism", ["infralapsarian", "sublapsarian"]),
    term("propitiation", "Propitiation"),
    term("grace", "Grace", [], false),
    term("lords-supper", "Lord’s Supper", ["Lord's Supper"]),
    term("septuagint", "Septuagint", ["LXX"]),
    term("federal-headship", "Federal headship", ["federal head"]),
  ]),
);

describe("markTerms", () => {
  it("links the first occurrence of each term only", () => {
    expect(markTerms("Propitiation is costly; propitiation again.")).toBe(
      "[Propitiation](#term:propitiation) is costly; propitiation again.",
    );
  });
  it("counts other forms of a term as the term", () => {
    expect(markTerms("An infralapsarian holds Infralapsarianism.")).toBe(
      "An [infralapsarian](#term:infralapsarianism) holds Infralapsarianism.",
    );
  });
  it("carries what was marked across parts of one answer", () => {
    const used = new Set<string>();
    markTerms("propitiation", used);
    expect(markTerms("propitiation", used)).toBe("propitiation");
  });
  it("respects underline: false", () => {
    expect(markTerms("By grace alone.")).toBe("By grace alone.");
  });
  it("matches whole words, longer names first, spaces and apostrophes loosely", () => {
    expect(markTerms("propitiations and Adam as federal  head")).toBe("propitiations and Adam as [federal  head](#term:federal-headship)");
    expect(markTerms("the Lord's Supper")).toBe("the [Lord's Supper](#term:lords-supper)");
  });
  it("matches names in capitals only in capitals", () => {
    expect(markTerms("the lxx")).toBe("the lxx");
    expect(markTerms("the LXX")).toBe("the [LXX](#term:septuagint)");
  });
  it("never marks inside links, code, headings or block quotations", () => {
    const md = [
      "## Propitiation",
      "> Propitiation in a quotation",
      "See [propitiation](#node:hodge.x) and `propitiation`.",
      "```",
      "propitiation",
      "```",
      "<span title='propitiation'>x</span> Then propitiation.",
    ].join("\n");
    const out = markTerms(md).split("\n");
    expect(out.slice(0, 6)).toEqual(md.split("\n").slice(0, 6));
    expect(out[6]).toBe("<span title='propitiation'>x</span> Then [propitiation](#term:propitiation).");
  });
});

describe("termId", () => {
  it("reads a term link, with or without the sanitizer's prefix", () => {
    expect(termId("#term:ordo-salutis")).toBe("ordo-salutis");
    expect(termId("#user-content-term:ephod")).toBe("ephod");
    expect(termId("#node:hodge.vol1")).toBeNull();
  });
});
