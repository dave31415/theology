// Timelines: a ```timeline block in an answer (small, then full in the side panel with zoom and
// pan), event details with disputed dates (the Exodus), church history, and Events on person
// pages with "Show on a timeline". No saved conversation has a timeline, so this serves a sample
// answer (page.route) and says so. No model calls.
import { pause } from "../lib.mjs";

/** Scroll to an element that may be redrawn under us (the answer redraws as the panel opens or closes). */
async function reach(locator) {
  for (let i = 0; ; i++) {
    try {
      return await locator.scrollIntoViewIfNeeded({ timeout: 5000 });
    } catch (e) {
      if (i >= 5) throw e;
      await pause(400);
    }
  }
}

/** demo.point, again if the element is redrawn meanwhile. */
async function point(demo, locator, ms) {
  for (let i = 0; ; i++) {
    try {
      return await demo.point(locator, ms);
    } catch (e) {
      if (i >= 5 || !/not attached/.test(e.message)) throw e;
      await pause(300);
    }
  }
}

const NAME = "2026-12-11-sample-timeline-demo.md";
const TITLE = "Sample: From Abraham to Sinai";
const MARKDOWN = `# ${TITLE}

*2026-12-11*

---

## When did the patriarchs and the Exodus happen? And where do our confessions fit in church history?

The story from Abraham's call to the giving of the Law at Sinai spans several centuries. Here it is on a timeline:

\`\`\`timeline
title: From Abraham to Sinai
events: abraham-enters-canaan, abrahamic-covenant, birth-of-isaac, sodom-destroyed, joseph-sold-to-egypt, joseph-promoted-in-egypt, josephs-brothers-return-to-egypt, death-of-joseph, exodus-from-egypt, ten-commandments-given, wilderness-wanderings, death-of-moses, crossing-the-jordan-into-canaan
\`\`\`

The date of the Exodus is disputed. Ussher's chronology puts it in 1491 BC; many conservative scholars, reading 1 Kings 6:1 ("in the four hundred and eightieth year after the children of Israel were come out of the land of Egypt") at face value, put it about 1446 BC; others argue for about 1260 BC from archaeology and Exodus 1:11.

Our own confessional standards come much later, out of the Reformation:

\`\`\`timeline
title: From the Reformation to Westminster
events: ninety-five-theses, augsburg-confession, calvins-institutes, council-of-trent, scots-confession, belgic-confession, heidelberg-catechism, thirty-nine-articles, synod-of-dort, westminster-assembly, westminster-confession, westminster-catechisms, savoy-declaration
\`\`\`
`;

export default async function (demo) {
  const { page } = demo;
  const panel = page.locator("aside.panel");
  const tlPanel = panel.getByRole("region", { name: "Timeline" });
  const person = panel.getByRole("region", { name: "Person" });

  // The sample answer: added to Past conversations, and served when opened.
  await page.route("**/api/conversations", async (route) => {
    const res = await route.fetch();
    const list = await res.json();
    await route.fulfill({ response: res, json: [{ name: NAME, title: TITLE, date: "2026-12-11", session: null }, ...list] });
  });
  await page.route(`**/api/conversations/${NAME}`, (route) =>
    route.fulfill({ json: { name: NAME, markdown: MARKDOWN, session: null, turns: null } }),
  );
  await page.reload();
  await page.waitForLoadState("networkidle");

  await demo.say(
    "Answers can now include a timeline: events in the Bible and in church history, drawn to scale, which you can zoom, explore and open for details.",
  );
  await demo.say(
    "No saved conversation has one yet, so this is a sample answer, made for the demo, about the patriarchs, the Exodus and our confessions.",
  );
  await demo.click(page.getByText(TITLE, { exact: true }).first(), { ms: 2000 });

  // 1. The small timeline in the answer
  const first = page.locator("main figure.tl-card").first();
  await reach(first);
  await demo.say(
    "Here it is inside the answer: from Abraham entering Canaan to the crossing of the Jordan. A hatched band is a date scholars dispute.",
  );
  await demo.point(first, 2500);

  // 2. The larger timeline
  await demo.say("\"Larger timeline and details\" opens it beside the conversation, where you can zoom and move around.");
  await demo.click(first.getByRole("button", { name: "Larger timeline and details" }), { ms: 2500 });
  const box = tlPanel.locator(".tl-box");

  await demo.say("Let's choose the Exodus from Egypt.");
  await demo.click(box.locator("g.tl-event", { hasText: "Exodus from Egypt" }).locator("text"), { ms: 2500 });
  await demo.say(
    "Where scholars disagree, the timeline says so: Ussher's 1491 BC, the early date of about 1446 BC, and the late date of about 1260 BC, each with who holds it and why.",
  );
  await demo.point(tlPanel.locator(".tl-proposals"), 3500);
  await demo.say("Below are the verses, the people and the places, with a small map.");
  await demo.scroll(450, tlPanel.locator(".tl-view"), { ms: 3000 });
  await demo.scroll(-600, tlPanel.locator(".tl-view"), { ms: 800 });

  await demo.say("Zoom in for a closer look at Joseph's years in Egypt…");
  const zoomIn = tlPanel.locator(".tl-controls").getByRole("button", { name: "Zoom in" });
  await demo.click(zoomIn, { ms: 900 });
  await zoomIn.click();
  await pause(1200);
  // drag the view a little, to show it moves
  const b = await box.boundingBox();
  await page.mouse.move(b.x + b.width * 0.4, b.y + b.height * 0.5);
  await page.mouse.down();
  for (let i = 1; i <= 15; i++) {
    await page.mouse.move(b.x + b.width * (0.4 + 0.008 * i), b.y + b.height * 0.5);
    await pause(60);
  }
  await page.mouse.up();
  await pause(2500);
  await demo.say("…and \"Fit\" brings back the whole story.");
  const fit = tlPanel.locator(".tl-controls").getByRole("button", { name: "Fit", exact: true });
  await demo.point(fit, 900).catch(() => {}); // the controls may redraw while it settles
  await fit.click();
  await pause(2000);

  // 3. Church history
  await demo.say("Church history is there too. The second timeline in the answer runs from Luther's theses to the Westminster Assembly.");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(2000); // the answer redraws once as the panel closes
  const second = page.locator("main figure.tl-card").nth(1);
  await reach(second);
  await point(demo, second, 2500);
  const larger = second.getByRole("button", { name: "Larger timeline and details" });
  await point(demo, larger, 900);
  await larger.click();
  await pause(2500);
  await demo.say("Church history events are diamonds. Let's open the Westminster Confession.");
  await demo.click(tlPanel.locator(".tl-box g.tl-event", { hasText: "Westminster Confession" }).locator("text"), { ms: 2500 });
  await demo.say("For church history, the details point to the books in the library that cover the event.");
  await demo.scroll(400, tlPanel.locator(".tl-view"), { ms: 3000 });

  // 4. Events on a person page
  await demo.say("Person and place pages list their events too. Let's look up Moses.");
  await demo.scroll(-600, tlPanel.locator(".tl-view"), { ms: 500 });
  await demo.click(page.getByRole("button", { name: "Read the Bible" }).first(), { ms: 1500 });
  await demo.click(page.locator("button.reader-place"));
  await demo.type(page.getByLabel("Bible reference or description"), "Exodus 3");
  await demo.click(page.getByRole("button", { name: "Go", exact: true }), { ms: 2000 });
  const ex3 = page
    .locator("article.reader-chapter")
    .filter({ has: page.locator("h2.reader-ch-title", { hasText: /^Exodus 3(?!\d)/ }) });
  await demo.click(ex3.getByRole("button", { name: "People and places" }), { ms: 1500 });
  await demo.click(ex3.locator(".chapter-names").getByRole("button", { name: "Moses", exact: true }), { ms: 2500 });
  const events = person.locator("section.name-section", { has: page.locator("h4", { hasText: "Events" }) });
  await reach(events);
  await demo.say("Moses's page lists the events of his life, in order…");
  await demo.point(events, 2500);
  await demo.say("…and \"Show on a timeline\" draws them.");
  await demo.click(events.getByRole("button", { name: "Show on a timeline" }), { ms: 3500 });
  await demo.say(
    "His life, from his birth to the plains of Moab, sits at the left; far off to the right is the Transfiguration, where Moses appears again, with Elijah, talking with Jesus.",
  );

  await demo.say(
    "Timelines: Bible history and church history to scale, honest about disputed dates, and linked to the verses, people, places and books behind each event.",
  );
  await pause(500);
}
