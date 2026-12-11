import { describe, expect, it } from "vitest";
import { groupByWork, hitTarget, parseTarget, plainWords, segments, shelvesOf, withMore, type Hit } from "../librarySearch";

const hit = (work_id: string, node_id: string): Hit => ({
  work_id,
  author: work_id.toUpperCase(),
  title: `Title of ${work_id}`,
  year: 1700,
  node_id,
  path: ["Chapter 1"],
  page: null,
  cite: node_id,
  snippet: { text: "", marks: [] },
  anchor: "",
  chunk_id: null,
});

describe("groupByWork", () => {
  it("groups the hits by work, the works in the order of their best hit", () => {
    const g = groupByWork([hit("owen", "owen.1"), hit("watson", "watson.1"), hit("owen", "owen.2")]);
    expect(g.map((w) => w.work_id)).toEqual(["owen", "watson"]);
    expect(g[0].hits.map((h) => h.node_id)).toEqual(["owen.1", "owen.2"]);
    expect(g[0].author).toBe("OWEN");
  });
});

describe("withMore", () => {
  it("puts more from a work in place of its hits, keeping the order of the works", () => {
    const hits = [hit("owen", "owen.1"), hit("watson", "watson.1"), hit("calvin", "calvin.1"), hit("watson", "watson.2")];
    const more = [hit("watson", "watson.1"), hit("watson", "watson.2"), hit("watson", "watson.3"), hit("x", "x.1")];
    const next = withMore(hits, "watson", more);
    expect(next.map((h) => h.node_id)).toEqual(["owen.1", "watson.1", "watson.2", "watson.3", "calvin.1"]);
    expect(groupByWork(next).map((g) => g.work_id)).toEqual(["owen", "watson", "calvin"]);
    expect(withMore(hits, "nobody", more)).toBe(hits);
  });
});

describe("segments", () => {
  it("splits a snippet into plain and marked runs", () => {
    expect(segments({ text: "do you make it your daily work", marks: [[20, 30]] })).toEqual([
      { text: "do you make it your ", mark: false },
      { text: "daily work", mark: true },
    ]);
  });
  it("counts characters as code points", () => {
    expect(segments({ text: "𝔊 grace", marks: [[2, 7]] })).toEqual([
      { text: "𝔊 ", mark: false },
      { text: "grace", mark: true },
    ]);
  });
});

describe("hit targets", () => {
  it("open a passage where it was found", () => {
    const t = hitTarget({ node_id: "owen_mort.ch2", chunk_id: 155565, anchor: "be killing sin & more" });
    expect(t.startsWith("owen_mort.ch2?")).toBe(true);
    expect(parseTarget(t)).toEqual({ id: "owen_mort.ch2", chunk: 155565, at: "be killing sin & more" });
    expect(parseTarget("hc.ld1.q1")).toEqual({ id: "hc.ld1.q1", chunk: null, at: "" });
    expect(hitTarget({ node_id: "hc", chunk_id: null, anchor: "" })).toBe("hc");
  });
  it("are found on the page whatever the punctuation and footnotes", () => {
    expect(plainWords("Do you *mortify*;5 do you make it — Lord’s")).toBe("do you mortify do you make it lords");
  });
});

describe("shelvesOf", () => {
  it("names each top-level shelf once", () => {
    expect(shelvesOf(["standards/confessions", "standards/catechisms", "theology/systematic", "sermons"])).toEqual([
      { id: "standards", name: "Standards" },
      { id: "theology", name: "Theology" },
      { id: "sermons", name: "Sermons" },
    ]);
  });
});
