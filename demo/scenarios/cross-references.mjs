// Cross-references in the reader: tap verses in Read the Bible and choose Cross-references (John 1:1,
// with the WCF 8.2 proof-text marker and Show more), follow a link into the side panel's Bible,
// where On this passage ends with that verse's own cross-references (Genesis 1:1), then several
// verses at once (Romans 8:28–30), whose links merge and say which verse each comes from.
import { pause } from "../lib.mjs";

export default async function (demo) {
  const { page } = demo;
  const panel = page.getByRole("complementary", { name: "Sources" });
  const reader = page.locator("section.reader");
  const chapter = (ref) =>
    reader.locator("article.reader-chapter").filter({ has: page.getByRole("heading", { name: new RegExp(`^${ref}\\b`) }) });
  const verse = (book, ch, v) => reader.locator(`p.verse[data-v="${book}|${ch}|${v}"]`);
  const xrefsButton = reader.getByRole("button", { name: "Cross-references", exact: true });

  async function goTo(ref) {
    await demo.click(page.locator(".reader-place"), { ms: 800 });
    await demo.type(page.getByLabel("Bible reference or description"), ref, { ms: 400 });
    await page.getByRole("button", { name: "Go", exact: true }).click();
    await chapter(ref).waitFor();
    await pause(1200);
  }

  await demo.say(
    "Scripture interprets Scripture. Cross-references show the other passages that speak to the verse you're reading, so you can follow a thought through the whole Bible.",
  );

  // 1. John 1:1
  await demo.say("Let's open John 1 in Read the Bible.", { ms: 2200 });
  await demo.click(page.getByRole("button", { name: "Read the Bible" }).first());
  await goTo("John 1");
  await demo.say("Tap a verse to choose it: “In the beginning was the Word …”", { ms: 3000 });
  await demo.click(verse("John", 1, 1), { ms: 1200 });
  await demo.say("Beside Copy and Clear there is now a Cross-references button.", { ms: 2800 });
  await demo.click(xrefsButton, { ms: 2500 });
  const list = panel.locator("ul.xrefs").first();
  await list.waitFor();
  await demo.say(
    "The passages most often linked to John 1:1, ranked by how many readers found each link helpful, with their words written out in your Bible. Genesis 1:1 comes first: “In the beginning God created …”",
    { ms: 8000 },
  );
  const john114 = list.locator("li.xref").filter({ hasText: "John 1:14" }).first();
  await demo.point(john114.locator(".xref-proof"), 1500);
  await demo.say(
    "Some links carry a note: John 1:1 and John 1:14 are also proof texts together in the Westminster Confession, chapter 8, section 2, on Christ's two natures. The divines read them side by side too.",
    { ms: 8500 },
  );
  await demo.click(john114.getByRole("button", { name: "WCF 8.2" }).first(), { ms: 2500 });
  await demo.say("A tap opens that paragraph of the Confession, with the clause these verses prove marked.", { ms: 5000 });

  // back to the cross-references: Show more
  await demo.click(xrefsButton, { ms: 2000 });
  const more = panel.getByRole("button", { name: /^Show more \(\d+\)$/ }).first();
  await demo.say("Only the strongest links show at first. Show more brings in the rest.", { ms: 3500 });
  await demo.click(more, { ms: 1500 });
  await demo.scroll(900, list, { ms: 2000 });
  await demo.point(panel.locator(".xref-credit").first(), 1500);
  await demo.say("The links come from OpenBible.info, where readers vote on which cross-references help.", { ms: 4500 });

  // 2. Follow a link: Genesis 1:1, and its own cross-references at the end of On this passage
  await demo.scroll(-3000, list, { ms: 800 });
  const gen11 = list.locator("li.xref").filter({ hasText: "Genesis 1:1" }).first();
  await demo.say("The ▸ beside a reference opens it in the Bible beside the reader. Let's follow Genesis 1:1.", { ms: 4500 });
  await demo.click(gen11.getByRole("button", { name: /^Genesis 1:1 ▸/ }), { ms: 2500 });
  await demo.say("Genesis 1 opens beside the reader. Under “On this passage”, after the commentaries and sermons, come the verse's own cross-references.", { ms: 6000 });
  const genList = panel.locator("ul.xrefs").first();
  await genList.waitFor();
  await demo.point(genList, 2500);
  await demo.say("So you can keep following the thread from one passage to the next: here back to John 1, on to Hebrews 11 and Isaiah 45.", { ms: 5500 });

  // 3. Several verses: Romans 8:28–30
  await demo.say("Now several verses at once: the golden chain of Romans 8:28 to 30.", { ms: 3500 });
  await reader.getByRole("button", { name: "Clear", exact: true }).click();
  for (const name of ["Close passage", "Close bible"]) {
    const close = panel.getByRole("button", { name, exact: true });
    if (await close.count()) await close.click();
  }
  await goTo("Romans 8");
  for (const v of [28, 29, 30]) await demo.click(verse("Romans", 8, v), { ms: 600 });
  await demo.click(xrefsButton, { ms: 2500 });
  await panel.locator("ul.xrefs").first().waitFor();
  await demo.say(
    "The links of all three verses are merged into one list, best first, and each says which verse it comes from. Ephesians 1, “he hath chosen us in him”, belongs with verse 29, on predestination.",
    { ms: 9000 },
  );
  await demo.point(panel.locator("li.xref").first(), 2000);
  const tim = panel.locator("li.xref").filter({ hasText: "2 Timothy 1:9" }).first();
  await demo.point(tim, 2000);
  await demo.say("2 Timothy 1:9 speaks to all three verses, and the Confession cites it with them on God's eternal decree.", { ms: 6000 });

  await demo.say("Cross-references: from any verse to the passages that explain it, ranked by readers, quoted in your Bible, and linked to the confessions.", { ms: 6000 });
}
