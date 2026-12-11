// Book introductions: the card at the start of a book in Read the Bible (Romans), its outline
// links jumping into the book and its sources, and the introduction beside the text in the side
// panel (Daniel), from the reader's book list.
import { pause } from "../lib.mjs";


export default async function (demo) {
  const { page } = demo;
  const panel = page.getByRole("complementary", { name: "Sources" });
  const reader = page.locator("section.reader");
  const scroller = reader.locator(".reader-scroll");

  async function goTo(ref) {
    await demo.click(page.locator(".reader-place"), { ms: 800 });
    await demo.type(page.getByLabel("Bible reference or description"), ref, { ms: 400 });
    await page.getByRole("button", { name: "Go", exact: true }).click();
    await pause(1500);
  }

  await demo.say(
    "Before reading a book of the Bible it helps to know who wrote it, to whom, and how it fits together. The reader now opens each book with a short introduction, drawn from the commentators' own introductions.",
  );

  // 1. Romans: the card at the start of the book
  await demo.say("Let's open Romans at chapter 1.", { ms: 2200 });
  await demo.click(page.getByRole("button", { name: "Read the Bible" }).first());
  await goTo("Romans 1");
  const card = reader.getByRole("region", { name: "Introduction to Romans" });
  await card.waitFor();
  await card.scrollIntoViewIfNeeded();
  await demo.point(card.locator(".book-intro-head"), 1500);
  await demo.say("The introduction opens the first time you reach the book: author and date, the first readers, and the setting. Each point names the commentator it comes from.", { ms: 7000 });
  await demo.scroll(400, scroller, { ms: 2500 });
  await demo.say("The outline follows the book's sections. Each range is a link: “Righteousness by faith” starts at 3:21.", { ms: 5000 });
  const link = card.getByRole("link", { name: "3:21–5:21" });
  await demo.click(link, { ms: 3000 });
  await demo.say("The reader jumps straight there.", { ms: 3000 });

  // 2. Back to the card: themes, Christ in Romans, the sources
  await goTo("Romans 1");
  const card2 = reader.getByRole("region", { name: "Introduction to Romans" });
  await card2.scrollIntoViewIfNeeded();
  if ((await card2.locator(".book-intro-head").getAttribute("aria-expanded")) !== "true") {
    await demo.say("Once you've seen it, the introduction stays folded away. Tap its heading to open it again.", { ms: 4500 });
    await demo.click(card2.locator(".book-intro-head"), { ms: 1500 });
  }
  await demo.scroll(700, scroller, { ms: 1500 });
  await demo.say("Its themes, key passages, how the book points to Christ, and where the commentators differ.", { ms: 5000 });
  await demo.scroll(400, scroller, { ms: 1500 });
  await demo.say("It says plainly that it is AI-written from the commentators' introductions. Sources lists them, so you can check in their own words.", { ms: 5500 });
  await demo.click(card2.getByRole("button", { name: /^Sources/ }), { ms: 2000 });
  await demo.click(card2.locator(".intro-sources").getByRole("button").first(), { ms: 3000 });
  await demo.say("The commentator's own introduction opens beside the text.", { ms: 4000 });

  // 3. Daniel: the introduction in the side panel, from the book list
  await demo.click(panel.getByRole("button", { name: "Close passage" }), { ms: 800 });
  await demo.say("You can also read a book's introduction beside the text. In the book list, choose Daniel, then “or the introduction”.", { ms: 5500 });
  await demo.click(page.locator(".reader-place"), { ms: 800 });
  await demo.click(page.locator(".picker").getByRole("button", { name: "Daniel", exact: true }), { ms: 1000 });
  await demo.click(page.getByRole("button", { name: "or the introduction" }), { ms: 2500 });
  await demo.say("The introduction to Daniel opens in the side panel: the exile in Babylon, and a book written in Hebrew and in Aramaic, the language of Babylon.", { ms: 6500 });
  const intro = panel.getByRole("region", { name: "Commentary" });
  await demo.scroll(700, intro.locator(".psection-body"), { ms: 1500 });
  await demo.say("Its key passages are links too. Here is the Ancient of Days and the Son of man, in chapter 7:", { ms: 4500 });
  await demo.click(intro.getByRole("link", { name: "7:9–14" }), { ms: 3000 });
  await demo.say("The reader turns to Daniel 7, with the introduction still beside it.", { ms: 4000 });

  await demo.say("Ten books have an introduction so far: Genesis, Exodus, Psalms, Isaiah, Daniel, Matthew, John, Romans, Hebrews and Revelation.", { ms: 5500 });
}
