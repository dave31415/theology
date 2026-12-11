// Through the centuries: in the Bible reader's "On this passage", how the library's writers read a
// verse era by era (commentaries, sermons, and the sections that cite it with the citing sentence),
// and "How has this been read over time?", the note on it. Opens John 6:44 and James 2:24 from two
// real saved conversations; their notes are already written (kept in data/app.db), so showing them
// asks nothing of the model. A guard refuses any other note, which would have to be written.
import { pause } from "../lib.mjs";


const KEPT = new Set(["John 6:44", "Romans 9:13", "James 2:24"]); // notes already written

export default async function (demo) {
  const { page } = demo;
  const panel = page.getByRole("complementary", { name: "Sources" });

  // Never write a new note: only the kept ones may be asked for.
  await page.route("**/api/history-note", (route) => {
    const req = route.request();
    if (req.method() !== "POST") return route.continue();
    let ref = "";
    try { ref = JSON.parse(req.postData() || "{}").ref; } catch {}
    return KEPT.has(ref) ? route.continue() : route.abort();
  });

  /** Open the saved conversation `name` (its file name) from Past conversations. */
  async function openConversation(name) {
    const list = await page.evaluate(() => fetch("/api/conversations").then((r) => r.json()));
    const i = list.findIndex((c) => c.name === name);
    if (i < 0) throw new Error(`no saved conversation ${name}`);
    const item = page.locator("nav.sidebar ul.history li").nth(i).getByRole("button");
    await item.scrollIntoViewIfNeeded();
    await demo.click(item, { ms: 2000 });
  }

  /** Click a Scripture reference in the answer: the Bible opens beside it at that verse. */
  async function openVerse(ref, withStandards) {
    const link = page.locator("a.bible-link", { hasText: ref }).first();
    await link.evaluate((e) => e.scrollIntoView({ block: "center" }));
    await pause(800);
    await demo.click(link, { ms: 1500 });
    await page.waitForLoadState("networkidle");
    await panel.locator(".on-passage .length-tabs").waitFor();
    if (withStandards) await panel.locator(".on-passage .in-standards").waitFor();
    await pause(800);
    await bringUp(panel.locator(".on-passage"), 1500);
  }

  /** Scroll the side panel so `locator` sits near its top, below the caption. */
  async function bringUp(locator, ms = 1200) {
    // a touch of the wheel first: the Bible keeps its verse centred until the reader scrolls
    const box = await locator.boundingBox();
    if (box) {
      await page.mouse.move(box.x + box.width / 2, Math.max(box.y, 0) + 5);
      await page.mouse.wheel(0, 1);
    }
    await locator.evaluate((e) => {
      let box = e.parentElement;
      while (box && !(box.scrollHeight > box.clientHeight && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
      if (!box) return e.scrollIntoView({ block: "start", behavior: "smooth" });
      const top = e.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - 110;
      box.scrollTo({ top, behavior: Math.abs(top - box.scrollTop) > 1500 ? "auto" : "smooth" });
    });
    await pause(ms);
  }

  /** Fold the Bible away, so the note below it has the whole panel. */
  async function foldBible() {
    const toggle = panel.locator('section[aria-label="Bible"] button.psection-toggle');
    if ((await toggle.getAttribute("aria-expanded")) === "true") await demo.click(toggle, { ms: 1200 });
  }

  const era = (name) =>
    panel.locator(".history-era").filter({ has: page.locator(".on-passage-kind", { hasText: name }) });

  await demo.say(
    "How has the church read this verse down the ages? In the Bible reader, “Through the centuries” gathers what the library's writers said about a passage, from the early church fathers to the twentieth century.",
  );

  // 1. John 6:44, from a saved conversation on regeneration
  await demo.say("Here is a past conversation about whether new birth comes before faith. It cites John 6:44: “No man can come to me, except the Father which hath sent me draw him.”", { ms: 6000 });
  await openConversation("2026-11-29-is-regeneration-prior-to-faith-compare-the.md");
  await demo.say("Click the reference, and the Bible opens beside the answer at that verse.", { ms: 3000 });
  await openVerse("John 6:44", true);
  await demo.say("Above the chapter is what the library has on John 6:44. First, “In the standards”: the confessions and catechisms that cite it as a proof text.", { ms: 5500 });
  const tabs = panel.getByRole("tablist", { name: "What the library has on this passage" });
  await demo.point(tabs, 1200);
  await demo.say("Below them are two tabs. “Commentaries” lists the commentaries and sermons, as before. The new one is “Through the centuries”.", { ms: 5000 });
  await demo.click(panel.getByRole("tab", { name: "Through the centuries" }), { ms: 1500 });

  const about = panel.getByRole("button", { name: "About these eras" });
  await demo.say("The writers are grouped by when they wrote. The ⓘ explains the eras.", { ms: 3000 });
  await demo.click(about, { ms: 1200 });
  await demo.point(panel.locator(".history-info"), 600);
  await demo.say("Six eras: the early church, the Middle Ages, the Reformation, the Puritans and Reformed orthodox, the 18th and 19th centuries, and the 20th century.", { ms: 6500 });
  await about.click();
  await pause(600);

  const early = era("Early church");
  await bringUp(early);
  await demo.say("In the early church, Augustine quotes this verse again and again against Pelagius: coming to Christ is itself God's gift. Each entry gives the sentence that cites the verse, and opens the work itself.", { ms: 7000 });

  const medieval = era("Medieval");
  await bringUp(medieval, 600);
  await demo.say("In the Middle Ages, Thomas Aquinas cites it in his treatise on grace.", { ms: 3000 });

  const reformation = era("Reformation");
  await bringUp(reformation);
  await demo.say("At the Reformation: Calvin's commentary on the verse, then the places that cite it, those that say most about it first. “4 more” shows the rest.", { ms: 5500 });
  await demo.click(reformation.getByRole("button", { name: /^\d+ more$/ }), { ms: 2500 });

  const puritan = era("Puritan");
  await bringUp(puritan);
  await demo.say("The Puritans and Reformed orthodox: Matthew Henry, John Owen and Jonathan Edwards, and Arminius too, for a fair comparison.", { ms: 4500 });

  const later = era("Eighteenth");
  await bringUp(later);
  await demo.say("The 18th and 19th centuries bring Wesley, Barnes, and Spurgeon's sermons on the verse, “Human Inability” and “The Drawings of Divine Love”.", { ms: 4500 });
  await demo.point(later.getByRole("button", { name: "Spurgeon" }).first(), 1000);

  const modern = era("Twentieth");
  await bringUp(modern);
  await demo.say("And in the 20th century, Berkhof, Strong and Grudem.", { ms: 3000 });

  // the note
  const note = panel.getByRole("button", { name: "How has this been read over time?" });
  await bringUp(note, 1000);
  await demo.say("At the end: “How has this been read over time?” This gives a short note drawn only from these writers. It is written once, then kept for everyone.", { ms: 6000 });
  await demo.click(note, { ms: 1500 });
  const body = panel.locator(".summary-view");
  await body.getByText("Early church.").first().waitFor();
  await foldBible();
  await demo.say("Era by era, it says whose reading each point is: Augustine on the gift of faith, Aquinas, Calvin, and the later writers.", { ms: 6500 });
  await demo.scroll(450, body, { ms: 2500 });
  await demo.say("It closes with where the readings agree across the centuries and where they part. The sources it drew on are listed below it, each one a click away.", { ms: 6000 });
  await demo.scroll(450, body, { ms: 2500 });

  // 2. James 2:24, from a saved conversation on justification
  await demo.home();
  await demo.say("A verse argued over at the Reformation: James 2:24, “by works a man is justified, and not by faith only.” This past conversation about justification cites it.", { ms: 6500 });
  await openConversation("2026-12-01-how-is-a-person-justified-before-god.md");
  await openVerse("James 2:24", false);
  await bringUp(panel.locator(".history-view"));
  await demo.say("The reader remembers the tab you chose. This time the library has nothing from the early or medieval church: the story begins with Calvin, then Matthew Henry …", { ms: 6000 });
  await bringUp(era("Eighteenth"));
  await demo.say("… then Wesley, Barnes and JFB, and an Eastern Orthodox confession of 1643 that cites the verse against faith alone …", { ms: 5500 });
  await bringUp(era("Twentieth"));
  await demo.say("… and Berkhof and Grudem explaining how James and Paul agree.", { ms: 3500 });

  await demo.say("And its note, already written:", { ms: 2500 });
  const jnote = panel.getByRole("button", { name: "How has this been read over time?" });
  await bringUp(jnote, 1000);
  await demo.click(jnote, { ms: 1500 });
  const jbody = panel.locator(".summary-view");
  await jbody.getByText("Reformation.").first().waitFor();
  await foldBible();
  await demo.say("The note says plainly which eras the library has nothing on, then follows the reading from Calvin to Grudem.", { ms: 6500 });
  await demo.scroll(400, jbody, { ms: 3500 });

  await demo.say("Through the centuries: any passage, read with the church of every age, each reading in its writer's own words.", { ms: 5000 });
}
