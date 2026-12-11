// Library search: the search box on Sources (by meaning, "exact phrase", shelf chips including
// the Bible, the author list), results grouped by work opening at the match, a bare reference
// going to the reader, and "Search within this book". No model calls: the search runs locally.
// Never press "Ask Theo …" under the results.
import { pause } from "../lib.mjs";

export default async function (demo) {
  const { page } = demo;
  const box = page.getByRole("searchbox", { name: "Search the library" });
  const results = page.locator(".lib-search-results");
  const chip = (name) => page.getByRole("group", { name: "Shelf" }).getByRole("button", { name, exact: true });

  /** Wait until no search is running (Enter does nothing meanwhile: the button is disabled). */
  const idle = () =>
    page.waitForFunction(() => !document.querySelector(".lib-search-form button[type=submit]")?.disabled, null, { timeout: 60000 });

  /** Clear the box, type a search and press Enter; wait for the results. */
  const search = async (text, ms = 2500) => {
    await box.fill("");
    await demo.type(box, text, { ms: 400 });
    await idle();
    const done = page.waitForResponse((r) => r.url().includes("/api/search?") && new URL(r.url()).searchParams.get("q") === text);
    await box.press("Enter");
    await done;
    await pause(ms);
  };

  await demo.say(
    "You can now search the whole library yourself: every confession, theology, commentary, sermon and Church Father, by meaning or by exact words. It's immediate and doesn't use any of your questions.",
  );
  await demo.click(page.getByRole("button", { name: "Sources in the library" }), { ms: 1500 });
  await demo.point(box, 1500);

  // 1. By meaning
  await demo.say("First, a question in plain words. The search looks for passages that mean the same, not just the same words.");
  await search("can a true believer fall away and be lost");
  await demo.say(
    "The results are grouped by book: Watson on perseverance, Arminius on the other side, Owen, the Larger Catechism's question 79, Edwards, Calvin on Romans 11.",
  );
  await demo.scroll(500, results, { ms: 2500 });

  await demo.say("Choosing a result opens the book at that very place, with the passage marked.");
  const wlc = results.locator(".lib-work", { hasText: "Larger Catechism" }).locator(".lib-hit-btn").first();
  await demo.click(wlc, { ms: 3000 });
  await page.keyboard.press("Escape"); // close the side panel
  await pause(800);

  // 2. Exact words
  await demo.say('Remember a sentence but not where it comes from? Put it in quotes to find those exact words.');
  await search('"our heart is restless"');
  await demo.say(
    "Augustine's Confessions, of course, but also Aquinas and Strong quoting him: the matching words are highlighted.",
  );
  await demo.point(results.locator(".lib-work").first(), 2500);

  // 3. A shelf, and an author
  await demo.say("The shelves narrow the search. Let's ask the Church Fathers why God became man.");
  await demo.click(chip("Fathers"), { ms: 1500 }); // (this searches the last words again, on that shelf)
  await search("why did God become man");
  await demo.point(results.locator(".lib-work").first(), 2000);
  await demo.say("Or choose one author. Anselm wrote a whole book on that question: Cur Deus Homo.");
  await demo.click(chip("All"), { ms: 1200 });
  const author = page.getByRole("combobox", { name: "Author" });
  await demo.point(author, 900);
  await idle();
  await author.selectOption("Anselm of Canterbury");
  await pause(1200);
  const anselm = page.waitForResponse((r) => r.url().includes("/api/search?") && new URL(r.url()).searchParams.get("author") === "Anselm of Canterbury");
  await box.press("Enter");
  await anselm;
  await pause(2500);
  await demo.point(results.locator(".lib-work").first(), 2500);
  await author.selectOption("");

  // 4. The Bible
  await demo.say('The "Bible" chip searches the verses of your Bible instead.');
  await demo.click(chip("Bible"), { ms: 1500 });
  await search("the just shall live by faith");
  await demo.say("Romans 1, Habakkuk 2, Hebrews 10, Galatians 3: each opens in the Bible reader.");
  await demo.point(results.locator(".lib-hits").first(), 2500);

  // 5. A bare reference
  await demo.say("And a Bible reference on its own simply opens the reader there.");
  await demo.click(chip("All"), { ms: 1500 });
  await search("Rom 8:28", 3000);
  await demo.say("Romans 8:28, ready to read.");

  // 6. Search within this book
  await demo.say('Each book has its own search too. Let\'s open Calvin\'s Institutes and use "Search within this book".');
  await demo.click(page.getByRole("button", { name: "Sources in the library" }), { ms: 1500 });
  await demo.click(page.getByRole("button", { name: "Institutes of the Christian Religion" }), { ms: 2500 });
  const within = page.getByRole("searchbox", { name: "Search within this book" });
  await demo.type(within, "whether infants should be baptized", { ms: 400 });
  await within.press("Enter");
  await pause(3000);
  await demo.say("Calvin's chapters on baptism, with the one on infant baptism near the top. Let's open it.");
  const hit = page.locator(".work-search .lib-hit-btn", { hasText: "Pædobaptism" }).first();
  await demo.click(hit, { ms: 3500 });

  await demo.say(
    "Library search: by meaning or exact words, by shelf, author or the Bible, opening every book at the place, and free to use.",
  );
  await pause(500);
}
