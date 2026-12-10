import { describe, expect, it } from "vitest";
import { passageId } from "../components/Markdown";
import { EMPTY_PANEL, openInPanel, panelHasContent } from "../components/SidePanel";

describe("person and place links", () => {
  it("are read from an answer's links, as written and after sanitizing", () => {
    expect(passageId("#person:barnabas_1722")).toBe("person:barnabas_1722");
    expect(passageId("#user-content-place:antioch-1")).toBe("place:antioch-1");
    expect(passageId("#bible:Rom.%208%3A28")).toBe("bible:Rom. 8:28");
    expect(passageId("#node:hc.ld1.q1")).toBe("hc.ld1.q1");
  });
  it("open the person's or place's page, beside an open Bible", () => {
    const withBible = openInPanel(EMPTY_PANEL, "bible:John 3");
    const p = openInPanel(withBible, "person:barnabas_1722");
    expect(p.person).toBe("barnabas_1722");
    expect(p.open).toMatchObject({ person: true, bible: true, place: false, family: false });
    const q = openInPanel(p, "place:philippi");
    expect(q.place).toBe("philippi");
    expect(q.person).toBe("barnabas_1722"); // kept, collapsed to its header
    expect(q.open).toMatchObject({ place: true, person: false });
    expect(panelHasContent(EMPTY_PANEL)).toBe(false);
    expect(panelHasContent(openInPanel(EMPTY_PANEL, "place:philippi"))).toBe(true);
  });
});
