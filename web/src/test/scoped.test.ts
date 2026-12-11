import { describe, expect, it } from "vitest";
import { scoped } from "../scoped";

describe("a public page's picture", () => {
  it("asks the page's own endpoints", () => {
    expect(scoped("/api/places?ids=derbe", "w62e5dvt")).toBe("/api/public/w62e5dvt/places?ids=derbe");
    expect(scoped("/api/person/abraham_58", "k")).toBe("/api/public/k/person/abraham_58");
    expect(scoped("/maps/biblical-world.json", "k")).toBe("/maps/biblical-world.json");
  });
});
