// Proof texts and the confession harmony: the standards that cite a passage (In the standards),
// a confession's footnotes opened in the reader's Bible, and the Westminster Standards compared
// word by word with the 1647 text, the Savoy Declaration and the 1689 (WCF 25.6, 28.1, WLC Q109).
import { pause } from "../lib.mjs";

export default async function (demo) {
  const { page } = demo;
  const panel = page.getByRole("complementary", { name: "Sources" });
  const panelBody = panel.locator(".psection-body").first();
  const reader = page.locator("section.reader");
  // the reader runs on from chapter to chapter: one chapter's own article
  const chapter = (ref) =>
    reader.locator("article.reader-chapter").filter({ has: page.getByRole("heading", { name: new RegExp(`^${ref}\\b`) }) });

  async function goTo(ref) {
    await demo.click(page.locator(".reader-place"), { ms: 800 });
    await demo.type(page.getByLabel("Bible reference or description"), ref, { ms: 400 });
    await page.getByRole("button", { name: "Go", exact: true }).click();
    await chapter(ref).waitFor();
    await pause(1200);
  }

  await demo.say(
    "The Westminster Confession and Catechisms prove each statement from Scripture. Theo now links the two: from a Bible passage to the confessions that cite it, and from the Confession back to its verses.",
  );

  // 1. Romans 8 in the reader: In the standards, then WCF 3.5 with its clause marked
  await demo.say("Let's open Romans 8 in the Bible reader.", { ms: 2200 });
  await demo.click(page.getByRole("button", { name: "Read the Bible" }).first());
  await goTo("Romans 8");
  await demo.say("Under “Commentary and sermons”, the list now starts with the confessions and catechisms that use this chapter as a proof text.");
  const rom8 = chapter("Romans 8");
  await demo.click(rom8.getByRole("button", { name: "Commentary and sermons" }), { ms: 1200 });
  const standards = rom8.locator(".in-standards");
  await demo.point(standards, 1500);
  await demo.say("Each one shows the very words Romans 8 is quoted to support. Here is the Confession, chapter 3, section 5, on predestination.", { ms: 5000 });
  await demo.click(standards.getByRole("button", { name: "WCF 3.5", exact: true }), { ms: 2500 });
  await demo.say("It opens beside the Bible with that clause marked, and its proof texts written out in full, in your own Bible.", { ms: 6000 });

  // 2. One footnote, then all of them
  await demo.say("Each little letter in the text is a footnote. Tap one to read its verses …", { ms: 3500 });
  await demo.click(panel.getByRole("button", { name: "3.5b", exact: true }), { ms: 3000 });
  await demo.say("… or show every proof text at once.", { ms: 2500 });
  await demo.click(panel.getByRole("button", { name: "Show all proof texts" }), { ms: 1500 });
  await demo.scroll(700, panelBody, { ms: 2500 });
  await demo.say("Every verse the Westminster Assembly gave for this paragraph, ready to read.", { ms: 3500 });

  // 3. Compare: the whole Confession at a glance, then 25.6 and 28.1
  await demo.say("The PCA's Confession is not word for word the 1647 original, and other churches adapted it for themselves. Compare shows how.", { ms: 5000 });
  await demo.click(panel.getByRole("button", { name: /^Compare with the 1647 text, Savoy and the 1689/ }), { ms: 2000 });
  await demo.click(panel.getByRole("button", { name: /The whole Confession at a glance/ }), { ms: 1500 });
  await demo.say("The whole Confession at a glance: every section against the 1647 text, the Congregationalists' Savoy Declaration and the 1689 Baptist Confession.", { ms: 6000 });
  await demo.scroll(600, panelBody, { ms: 1500 });

  const s256 = panel.getByRole("button", { name: "WCF 25.6", exact: true });
  await s256.scrollIntoViewIfNeeded();
  await pause(800);
  await demo.say("Chapter 25, on the church: section 6 differs in all three. Let's look.", { ms: 3500 });
  await demo.click(s256, { ms: 2500 });
  await demo.say("Underlined words are only in the other text; struck-through words only in ours. The 1647 text, Savoy and the 1689 all call the Pope “that Antichrist”; the American revision took it out.", { ms: 8500 });
  await demo.scroll(500, panelBody, { ms: 1000 });
  await demo.point(panel.locator(".harmony-note").first(), 4000);

  await demo.say("Now baptism, chapter 28. Our text is the same as 1647, but see how the 1689 Baptist Confession rewrites it.", { ms: 4500 });
  await demo.click(panel.getByRole("button", { name: /The whole Confession at a glance/ }), { ms: 1200 });
  const s281 = panel.getByRole("button", { name: "WCF 28.1", exact: true });
  await s281.scrollIntoViewIfNeeded();
  await demo.click(s281, { ms: 1500 });
  await demo.quiet();
  await demo.click(panel.getByRole("button", { name: "1689", exact: true }), { ms: 2500 });
  await demo.say("“A sacrament” becomes “an ordinance”, and a seal of the covenant of grace becomes a sign of fellowship with Christ in his death and resurrection. The note says what lies behind it.", { ms: 8000 });
  await demo.point(panel.locator(".harmony-note").first(), 4000);

  // 4. The catechism: WLC Q109, reached from Exodus 20
  await demo.say("The catechisms compare too. From the Ten Commandments in Exodus 20 …", { ms: 3500 });
  await goTo("Exodus 20");
  const ex20 = chapter("Exodus 20");
  await demo.click(ex20.getByRole("button", { name: "Commentary and sermons" }), { ms: 1200 });
  await demo.click(ex20.getByRole("button", { name: /^and \d+ more$/ }), { ms: 1200 });
  await demo.click(ex20.locator(".in-standards").getByRole("button", { name: "WLC Q. 110", exact: true }), { ms: 2000 });
  await demo.click(panel.getByRole("button", { name: /^Compare with the 1647 text/ }), { ms: 1500 });
  await demo.say("… to the Larger Catechism on the second commandment, question 109.", { ms: 3000 });
  await demo.click(panel.getByRole("button", { name: "‹ Previous" }), { ms: 2500 });
  await demo.point(panel.locator("ins", { hasText: "tolerating a false religion" }), 2000);
  await demo.say("The 1647 text counted “tolerating a false religion” among the sins this commandment forbids. The American revision took it out, and the note says so.", { ms: 7000 });
  await demo.scroll(500, panelBody, { ms: 1000 });
  await demo.point(panel.locator(".harmony-note").first(), 3000);

  await demo.say("From a passage to the confessions that cite it and back, and every change between the confessions, word by word.", { ms: 5000 });
}
