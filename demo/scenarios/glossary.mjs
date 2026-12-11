// The glossary: terms underlined in a saved answer with a hover card (propitiation, mercy seat),
// More ▸ in the side panel with every definition and related terms, the Glossary page under
// Sources (the -lapsarian terms), and the Display setting that turns the underlining off.
import { pause } from "../lib.mjs";


export default async function (demo) {
  const { page } = demo;
  const panel = page.getByRole("complementary", { name: "Sources" });
  const glossary = panel.getByRole("region", { name: "Glossary" });
  const answer = page.locator(".turns");
  const term = (name) => answer.locator("a.term-link", { hasText: new RegExp(`^${name}$`, "i") }).first();

  await demo.say(
    "Theology has its own vocabulary. Theo now underlines technical words in its answers, and explains each one in the words of the library's own authors.",
  );

  // 1. A saved answer: hover cards
  await demo.say("Here is a past conversation: what it means that Christ is a propitiation, in Romans 3:25.", { ms: 4000 });
  const convo = page.getByRole("button", { name: "Christ as propitiation in Romans 3:25" }).nth(1);
  await demo.click(convo, { ms: 2500 });
  const propitiation = term("propitiation");
  await propitiation.waitFor();
  await demo.say("Words the glossary defines have a dotted underline, the first time they appear.", { ms: 3500 });
  await demo.point(propitiation, 1200);
  await demo.say("Point at one to see what it means.", { ms: 2000 });
  await demo.hover(propitiation, { ms: 1000 });
  await demo.say("A short definition, quoted from a book in the library and cited, so you know whose words they are.", { ms: 5500 });

  const mercySeat = term("mercy seat");
  await demo.hover(mercySeat, { ms: 4500 });
  await page.mouse.move(700, 850);
  await pause(600);

  // 2. More ▸: every definition in the side panel
  await demo.say("“More” opens every definition the library has, side by side.", { ms: 3000 });
  await propitiation.hover();
  await pause(800);
  await demo.click(answer.locator(".term-card").getByRole("button", { name: /More/ }), { ms: 2500 });
  await demo.say("Each definition links to its place in the book, to read it in context. Related terms are at the foot.", { ms: 5000 });
  await demo.scroll(600, glossary.locator(".psection-body"), { ms: 1500 });
  const related = glossary.locator(".term-related");
  await demo.point(related, 1500);
  const expiation = related.getByRole("button", { name: "Expiation", exact: true });
  if (await expiation.count()) {
    await demo.say("Expiation and propitiation are often confused. Let's look at expiation.", { ms: 3500 });
    await demo.click(expiation, { ms: 3500 });
  } else {
    await demo.click(related.getByRole("button").first(), { ms: 3500 });
  }

  // 3. The Glossary page
  await demo.say("Every term is listed on the new Glossary page, beside Sources in the menu.", { ms: 3500 });
  await demo.click(page.getByRole("button", { name: "Glossary", exact: true }), { ms: 2500 });
  await demo.say("Find a term by typing part of it. Say we've met the words “infralapsarian” and “supralapsarian”:", { ms: 4500 });
  await demo.type(page.getByPlaceholder("Find a term"), "lapsarian", { ms: 2000 });
  await demo.click(page.locator(".glossary").getByRole("button", { name: "Infralapsarianism" }), { ms: 3000 });
  await demo.say("Berkhof and Strong explain the difference: where each view places the fall in the order of God's decrees.", { ms: 5500 });

  // 4. Settings › Display
  await demo.say("If you'd rather not see the underlining, turn it off in Settings, under Display.", { ms: 4000 });
  await demo.click(page.getByRole("button", { name: "Settings", exact: true }).first(), { ms: 1200 });
  await demo.click(page.getByRole("tab", { name: "Display" }), { ms: 1200 });
  const box = page.getByRole("checkbox", { name: /Underline terms with a definition/ });
  await demo.point(box, 1500);
  await box.uncheck();
  await pause(1500);
  await demo.click(page.getByRole("button", { name: "Done" }), { ms: 1000 });
  await demo.click(page.getByRole("button", { name: "Christ as propitiation in Romans 3:25" }).nth(1), { ms: 2000 });
  await demo.say("The answer reads as plain text again. Turn it back on whenever you like.", { ms: 4000 });
  await demo.click(page.getByRole("button", { name: "Settings", exact: true }).first(), { ms: 800 });
  await demo.click(page.getByRole("tab", { name: "Display" }), { ms: 600 });
  await box.check();
  await pause(800);
  await demo.click(page.getByRole("button", { name: "Done" }), { ms: 1500 });

  await demo.say("Hard words explained where you meet them, in the words of Berkhof, Hodge and the Bible dictionaries.", { ms: 5000 });
}
