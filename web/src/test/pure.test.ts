import { beforeAll, describe, expect, it } from "vitest";
import { linkScripture, setBooks } from "../scripture";
import { countItems, splitAnswer } from "../sections";
import { readable } from "../passage";
import { DEFAULTS, fromStored, withAccount } from "../settings";
import { formatPicked, questionAbout } from "../reading";
import { CHAT_MIN, PANEL_MIN, clampPanel, panelColumn } from "../layout";

describe("linkScripture", () => {
  beforeAll(() =>
    setBooks({
      aliases: ["rom", "romans", "1 cor", "1 corinthians", "john", "heb", "hebrews", "is", "isa", "isaiah",
        "ps", "psalm", "psalms", "1 pet", "1 peter"],
      full: ["romans", "1 corinthians", "john", "hebrews", "isaiah", "psalm", "psalms", "1 peter"],
    }),
  );
  const target = (s: string) => `#bible:${encodeURIComponent(s)}`;

  it("links a reference", () => {
    expect(linkScripture("See Rom. 8:28.")).toBe(`See [Rom. 8:28](${target("Rom. 8:28")}).`);
  });
  it("links full names with a chapter alone, abbreviations only with a verse", () => {
    expect(linkScripture("Romans 8")).toContain("](#bible:");
    expect(linkScripture("Rom 8")).toBe("Rom 8");
    expect(linkScripture("Is. 53:5")).toContain("](#bible:");
  });
  it("needs a capital letter", () => {
    expect(linkScripture("it is 5:30 now")).toBe("it is 5:30 now");
  });
  it("links follow-on references with the same book", () => {
    const out = linkScripture("Heb. 2:17–18; 4:15–16 and John 3:16, 18");
    expect(out).toContain(`[4:15–16](${target("Heb 4:15–16")})`);
    expect(out).toContain(`[18](${target("John 3:18")})`);
  });
  it("handles numbered books in any form", () => {
    expect(linkScripture("I Peter 1:3")).toContain("](#bible:");
    expect(linkScripture("1 Cor 13:4–7")).toContain("](#bible:");
  });
  it("leaves code, links and tags alone", () => {
    for (const s of ["`Rom 8:28`", "[Rom 8:28](#node:x)", "<a title='Rom 8:28'>"]) expect(linkScripture(s)).toBe(s);
  });
});

describe("splitAnswer", () => {
  it("separates the answer, Beyond your library and Sources", () => {
    const s = splitAnswer("Main text.\n\n**Sources**\n- a\n- b\n\n**Beyond your library.** Other views.");
    expect(s.main).toBe("Main text.");
    expect(s.sources).toBe("- a\n- b");
    expect(s.beyond).toBe("Other views.");
    expect(countItems(s.sources)).toBe(2);
  });
  it("keeps a saved turn's heading and details", () => {
    const s = splitAnswer("## Question\n\n> What?\n\nAnswer.\n\n<details>read</details>");
    expect(s.head).toBe("## Question\n\n> What?\n");
    expect(s.main).toBe("Answer.");
    expect(s.tail).toBe("<details>read</details>");
  });
});

describe("readable", () => {
  it("turns outline lines into links and hides heading IDs", () => {
    expect(readable("- `hc.ld1` Lord’s Day 1 (228w)")).toBe("- [Lord’s Day 1](#node:hc.ld1) (228 words)");
    expect(readable("## Q. 1 (`hc.ld1.q1`)")).toBe("## Q. 1");
  });
});

describe("fromStored", () => {
  it("fills defaults and migrates the old length setting", () => {
    expect(fromStored(null).theme).toBe("system");
    const s = fromStored(JSON.stringify({ theme: "dark", answer: { length: "terse", notes: "short" } }));
    expect([s.theme, s.length, s.answer.shelves]).toEqual(["dark", "terse", []]);
    expect(s.answer).not.toHaveProperty("notes"); // the old free-text instructions are dropped
    expect(fromStored("not json").theme).toBe("system");
  });
  it("gives settings saved before About you a default profile, and keeps a saved one", () => {
    expect(fromStored(JSON.stringify({ theme: "dark" })).profile).toEqual({
      audience: "christian",
      tradition: "",
      lens: "reformed",
    });
    const s = fromStored(JSON.stringify({ profile: { audience: "student", tradition: "catholic" } }));
    expect([s.profile.audience, s.profile.tradition, s.profile.lens]).toEqual(["student", "catholic", "reformed"]);
    expect(fromStored(JSON.stringify({ profile: { audience: "" } })).profile.audience).toBe("christian");
  });
  it("defaults the Bible to the KJV, keeps the BSB, and ignores anything else", () => {
    expect(fromStored(JSON.stringify({ answer: { shelves: ["history"] } })).answer).toEqual({ shelves: ["history"], bible: "kjv" });
    expect(fromStored(JSON.stringify({ answer: { bible: "bsb" } })).answer.bible).toBe("bsb");
    expect(fromStored(JSON.stringify({ answer: { bible: "niv" } })).answer.bible).toBe("kjv");
  });
});

import { duration } from "../components/Chat";

describe("duration", () => {
  it("reads as people say it", () => {
    expect([duration(0.4), duration(38.2), duration(60), duration(84), duration(125.6)]).toEqual([
      "0 s", "38 s", "1 min", "1 min 24 s", "2 min 6 s",
    ]);
  });
});

import { errorText } from "../api";

describe("errorText", () => {
  it("explains a dropped connection in any browser's wording", () => {
    for (const m of ["Load failed", "Failed to fetch", "NetworkError when attempting to fetch resource."])
      expect(errorText(new TypeError(m))).toMatch(/connection to Theo was lost/);
    expect(errorText(new Error("Still answering the last question"))).toBe("Still answering the last question");
  });
});

import { about, clock, upTo } from "../typical";

describe("typical-time wording", () => {
  it("rounds to what people say", () => {
    expect([about(38), about(75), about(150)]).toEqual(["about 40 s", "about 1 min", "about 3 min"]);
    expect([upTo(45), upTo(180), upTo(181)]).toEqual(["up to 50 s", "up to 3 min", "up to 4 min"]);
    expect([clock(5), clock(65), clock(600)]).toEqual(["0:05", "1:05", "10:00"]);
  });
});

import { unseen } from "../components/WhatsNew";

describe("What's new: what a browser hasn't seen", () => {
  const entries = [
    { date: "2026-12-03", items: ["c"] },
    { date: "2026-12-01", items: ["b2", "b1", "a"] }, // newest line first
  ];
  it("shows everything to a new reader, and nothing once seen", () => {
    expect(unseen(entries, "").length).toBe(2);
    expect(unseen(entries, "2026-12-03#1")).toEqual([]);
  });
  it("shows newer entries, and lines added to the entry last seen", () => {
    expect(unseen(entries, "2026-12-01#2")).toEqual([{ date: "2026-12-03", items: ["c"] }, { date: "2026-12-01", items: ["b2"] }]);
  });
});

describe("formatPicked", () => {
  const p = (book: string, ord: number, ch: number, v: number) => ({ book, ord, ch, v, text: "" });
  it("joins runs of verses and lists the rest", () => {
    expect(formatPicked([p("Romans", 45, 8, 30), p("Romans", 45, 8, 28), p("Romans", 45, 8, 29), p("Romans", 45, 8, 32)])).toBe(
      "Romans 8:28–30, 32",
    );
  });
  it("names a book once across chapters, and again for another book", () => {
    expect(formatPicked([p("Romans", 45, 9, 1), p("Romans", 45, 8, 39), p("1 Corinthians", 46, 1, 1)])).toBe(
      "Romans 8:39; 9:1; 1 Corinthians 1:1",
    );
  });
  it("writes the question", () => {
    expect(questionAbout("John 3:16", "")).toBe("What does John 3:16 mean?");
    expect(questionAbout("John 3:16", " Who is 'the world'? ")).toBe("John 3:16: Who is 'the world'?");
  });
});

describe("text size", () => {
  it("remembers Extra large", () => {
    expect(fromStored(JSON.stringify({ fontSize: "xlarge" })).fontSize).toBe("xlarge");
  });
});

describe("withAccount", () => {
  const local = fromStored(
    JSON.stringify({ fontSize: "large", answer: { bible: "bsb", shelves: ["sermons"] }, profile: { audience: "pastor" } }),
  );
  it("keeps the browser's display settings and takes the account's answer settings", () => {
    const s = withAccount(local, { answer: { shelves: [], bible: "kjv" }, profile: { audience: "student", tradition: "", lens: "own" } }, false);
    expect(s.fontSize).toBe("large");
    expect(s.answer.bible).toBe("kjv");
    expect(s.profile.audience).toBe("student");
  });
  it("gives a new account the defaults, not the last reader's", () => {
    const s = withAccount(local, null, false);
    expect(s.fontSize).toBe("large");
    expect(s.answer).toEqual(DEFAULTS.answer);
    expect(s.profile).toEqual(DEFAULTS.profile);
  });
  it("lets an older account adopt what this browser had", () => {
    expect(withAccount(local, null, true).profile.audience).toBe("pastor");
  });
});

describe("layout", () => {
  it("keeps a dragged panel width between the limits", () => {
    expect(clampPanel(500, 1400, 260)).toBe(500);
    expect(clampPanel(100, 1400, 260)).toBe(PANEL_MIN);
    expect(clampPanel(2000, 1400, 260)).toBe(1400 - 260 - CHAT_MIN);
    expect(clampPanel(500, 800, 260)).toBe(PANEL_MIN); // too small a window: the minimum wins
  });
  it("uses the default column until a width is chosen", () => {
    expect(panelColumn(null)).toBeUndefined();
    expect(panelColumn(480)).toContain("480px");
  });
});

describe("book introductions", () => {
  it("leaves an introduction's reader links alone", () => {
    const md = "- [1:18–3:20](#read:Romans%201%3A18%E2%80%933%3A20) · All under sin";
    expect(linkScripture(md)).toBe(md);
  });
  it("reads read: and intro: links", async () => {
    const { passageId } = await import("../components/Markdown");
    expect(passageId("#read:Romans%201%3A18%E2%80%933%3A20")).toBe("read:Romans 1:18–3:20");
    expect(passageId("#user-content-intro:Romans")).toBe("intro:Romans");
    expect(passageId("#node:calvin_romans.x4")).toBe("calvin_romans.x4");
  });
  it("opens an introduction in the commentary section", async () => {
    const { EMPTY_PANEL, openInPanel } = await import("../components/SidePanel");
    const p = openInPanel(EMPTY_PANEL, "intro:Romans");
    expect(p.commentary).toBe("intro:Romans");
    expect(p.open.commentary).toBe(true);
  });
});
