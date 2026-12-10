import { describe, expect, it } from "vitest";
import { mapTitle, parseMapSpec } from "../mapSpec";

describe("parseMapSpec", () => {
  it("reads a title, routes, separate places and a passage", () => {
    const s = parseMapSpec(`title: Paul's second journey
route: antioch-1, derbe → lystra
route: troas -> philippi
places: jerusalem, derbe
passage: Acts 16`);
    expect(s.title).toBe("Paul's second journey");
    expect(s.routes).toEqual([["antioch-1", "derbe", "lystra"], ["troas", "philippi"]]);
    expect(s.places).toEqual(["antioch-1", "derbe", "lystra", "troas", "philippi", "jerusalem"]);
    expect(s.passage).toBe("Acts 16");
  });
  it("takes a block with no keys as a passage", () => {
    const s = parseMapSpec("Acts 16:6-12");
    expect(s.passage).toBe("Acts 16:6-12");
    expect(s.places).toEqual([]);
    expect(mapTitle(s)).toBe("Acts 16:6-12");
  });
  it("reads symbols, with their meanings for the legend", () => {
    const s = parseMapSpec(`route: nazareth, cana, capernaum
star (miracles): cana, capernaum
stars: nain
square: jerusalem`);
    expect(s.symbols).toEqual({ cana: "star", capernaum: "star", nain: "star", jerusalem: "square" });
    expect(s.legend).toEqual([{ symbol: "star", label: "miracles" }]);
    expect(s.places).toEqual(["nazareth", "cana", "capernaum", "nain", "jerusalem"]);
  });
  it("ignores unknown lines once there are keys", () => {
    expect(parseMapSpec("place: bethel\nnote: hi").places).toEqual(["bethel"]);
  });
});
