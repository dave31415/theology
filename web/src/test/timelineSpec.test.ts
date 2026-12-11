import { describe, expect, it } from "vitest";
import { packLanes, parseRange, parseTimelineSpec, ticks, timelineTitle, toAxis, fromAxis, yearText } from "../timelineSpec";

describe("parseTimelineSpec", () => {
  it("reads a title, events, periods and a range", () => {
    const s = parseTimelineSpec(`title: The kings of Judah and Israel
events: kingdom-divided, fall-of-samaria, fall-of-jerusalem
periods: united-monarchy, divided-kingdom
range: -1050..-580`);
    expect(s.title).toBe("The kings of Judah and Israel");
    expect(s.events).toEqual(["kingdom-divided", "fall-of-samaria", "fall-of-jerusalem"]);
    expect(s.periods).toEqual(["united-monarchy", "divided-kingdom"]);
    expect(s.range).toEqual([-1050, -580]);
  });
  it("takes a block with no keys as a passage", () => {
    const s = parseTimelineSpec("1 Kings 12");
    expect(s.passage).toBe("1 Kings 12");
    expect(s.events).toEqual([]);
    expect(timelineTitle(s)).toBe("1 Kings 12");
  });
  it("joins repeated event lines and drops repeats", () => {
    const s = parseTimelineSpec("event: a, b\nevents: b, c\npassage: Acts 15");
    expect(s.events).toEqual(["a", "b", "c"]);
    expect(s.passage).toBe("Acts 15");
  });
});

describe("parseRange", () => {
  it("reads both eras", () => {
    expect(parseRange("1050 BC..580 BC")).toEqual([-1050, -580]);
    expect(parseRange("1050..580 BC")).toEqual([-1050, -580]);
    expect(parseRange("4 BC..AD 70")).toEqual([-4, 70]);
    expect(parseRange("1650–1500")).toEqual([1500, 1650]);
    expect(parseRange("soon")).toBeNull();
    expect(parseRange("0..10")).toBeNull();
  });
});

describe("the scale", () => {
  it("has no year 0", () => {
    expect(toAxis(-1)).toBe(0);
    expect(toAxis(1)).toBe(1);
    expect(fromAxis(0.5)).toBe(-1);
    expect(fromAxis(toAxis(-1491))).toBe(-1491);
    expect(yearText(-1491, true)).toBe("c. 1491 BC");
    expect(yearText(30)).toBe("AD 30");
    expect(yearText(1643)).toBe("1643");
  });
  it("puts ticks at round years", () => {
    const t = ticks(toAxis(-1050), toAxis(-580), 600);
    expect(t.map(([, l]) => l)).toEqual(["1000 BC", "900 BC", "800 BC", "700 BC", "600 BC"]);
    expect(t[0][0]).toBe(-999);
    expect(ticks(toAxis(-30), 40, 300).map(([, l]) => l)).toContain("AD 1");
  });
});

describe("packLanes", () => {
  const item = (id: string, x0: number, width: number, weight = 2, seq = 0) => ({ id, x0, x1: x0, width, weight, seq });
  it("puts labels that would overlap in different lanes", () => {
    const lanes = packLanes([item("a", 0, 50, 2, 1), item("b", 20, 50, 2, 2), item("c", 100, 50, 2, 3)], 3);
    expect(lanes.get("a")).toBe(0);
    expect(lanes.get("b")).toBe(1);
    expect(lanes.get("c")).toBe(0);
  });
  it("places the more important first and leaves out what doesn't fit", () => {
    const lanes = packLanes([item("minor", 0, 50, 1, 1), item("major", 10, 50, 3, 2)], 1);
    expect(lanes.get("major")).toBe(0);
    expect(lanes.get("minor")).toBe(-1);
  });
  it("keeps a span's whole bar clear", () => {
    const lanes = packLanes([{ id: "span", x0: 0, x1: 300, width: 40, weight: 2, seq: 1 }, item("inside", 150, 20, 2, 2)], 2);
    expect(lanes.get("inside")).toBe(1);
  });
});
