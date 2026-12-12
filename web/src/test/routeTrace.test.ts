import { describe, expect, it } from "vitest";
import { along, distanceAt, distances, heading, positionAt, stopsOf, traceAt, traceText, type Spot } from "../routeTrace";

const spot = (id: string, lat: number, lon: number): Spot => ({ id, name: id.toUpperCase(), lat, lon });
const a = spot("a", 30, 30);
const b = spot("b", 30, 34);
const c = spot("c", 34, 34);
const d = spot("d", 40, 20);

describe("stopsOf", () => {
  it("puts every route's stops on one line, marking where another route starts elsewhere", () => {
    expect(stopsOf([[a, b], [d, c]]).map((s) => [s.id, s.fresh])).toEqual([["a", true], ["b", false], ["d", true], ["c", false]]);
  });
  it("carries on when a route starts where the last ended, and keeps a return to a place", () => {
    expect(stopsOf([[a, b], [b, c, a]]).map((s) => [s.id, s.fresh])).toEqual([["a", true], ["b", false], ["c", false], ["a", false]]);
  });
  it("leaves out a route with one place, and a place given twice running", () => {
    expect(stopsOf([[a], [b, b, c]]).map((s) => s.id)).toEqual(["b", "c"]);
    expect(stopsOf([[a, a]])).toEqual([]);
  });
});

describe("traceAt", () => {
  const stops = stopsOf([[a, b], [d, c]]);
  it("is at a stop, or on the way to the next", () => {
    expect(traceAt(stops, 0)).toEqual({ lines: [[[30, 30]]], at: [30, 30], stop: 0, next: null });
    const t = traceAt(stops, 0.5);
    expect([t.stop, t.next]).toEqual([0, 1]);
    expect(t.at[0]).toBeCloseTo(30);
    expect(t.at[1]).toBeCloseTo(32);
    expect(t.lines[0]).toHaveLength(2);
  });
  it("draws no line from one route to another", () => {
    expect(traceAt(stops, 1.5)).toEqual(traceAt(stops, 1));
    expect(traceAt(stops, 3).lines).toEqual([[[30, 30], [30, 34]], [[40, 20], [34, 34]]]);
  });
  it("keeps to the route's ends", () => {
    expect(traceAt(stops, 99).stop).toBe(3);
    expect(traceAt(stops, -1).stop).toBe(0);
  });
  it("says where it is", () => {
    expect(traceText(stops, 1)).toBe("Stop 2 of 4: B");
    expect(traceText(stops, 2.3)).toBe("D → C");
  });
});

describe("distance", () => {
  const far = spot("far", 30, 44); // b is 4 degrees from a, far 10 from b
  const dist = distances(stopsOf([[a, b, far]]));
  it("gives long legs more of the way than short ones", () => {
    expect(dist[1] / dist[2]).toBeCloseTo(4 / 14);
    expect(positionAt(dist, dist[2] / 2)).toBeCloseTo(1.3); // 7 degrees on: 3 of b's 10
  });
  it("goes back and forth between position and distance", () => {
    for (const p of [0, 0.25, 1, 1.9, 2]) expect(positionAt(dist, distanceAt(dist, p))).toBeCloseTo(p);
    expect(positionAt(dist, 99)).toBe(2);
  });
  it("takes no distance between one route's end and another's start", () => {
    const two = distances(stopsOf([[a, b], [d, c]]));
    expect(two[2]).toBe(two[1]);
    expect(positionAt(two, two[1])).toBe(2);
  });
});

describe("arrows", () => {
  it("point the way the leg runs", () => {
    expect(heading(a, b)).toBeCloseTo(0);
    expect(heading(b, c)).toBeCloseTo(-90); // north is up
    expect(Math.abs(heading(b, a))).toBeCloseTo(180);
  });
  it("sit on the line as the map draws it", () => {
    expect(along(b, c, 0)[0]).toBeCloseTo(30);
    expect(along(b, c, 1)[0]).toBeCloseTo(34);
    expect(along(b, c, 0.5)[0]).toBeGreaterThan(32); // Mercator stretches northwards
  });
});
