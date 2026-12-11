// Search past conversations: the box at the top of Past conversations, results by question with
// snippets, opening a result at that question with the words highlighted, and the Filters.
import { pause } from "../lib.mjs";


export default async function (demo) {
  const { page } = demo;
  const box = page.getByPlaceholder("Search your conversations…");
  const results = page.getByRole("list", { name: "Search results" });
  const hit = (text) => page.locator(".conv-hit", { hasText: text }).first();
  const search = async (q) => {
    await box.fill("");
    await demo.type(box, q, { ms: 600 });
    await results.locator(".conv-hit").first().waitFor();
    await pause(1500);
  };

  await demo.say("As the list of past conversations grows, finding that answer you remember gets hard. "
    + "Now there is a search box at the top of Past conversations.");
  await demo.point(box, 1500);

  // 1. baptism: a question asked deep inside another conversation
  await demo.say("Let's look for everything said about baptism.");
  await search("baptism");
  await demo.say("Each result is one question: the conversation's title and date, the question, "
    + "and a few words around the match, with the word marked.");
  await demo.scroll(500, results, { ms: 1500 });
  await demo.say("This one was a follow-up question in a conversation about being born again. "
    + "The title alone would never have told us baptism came up there.");
  await demo.click(hit("faithful as long as they can remember"), { ms: 1200 });
  await demo.say("The conversation opens right at that question, and the word is highlighted for a moment.", { ms: 4500 });

  // 2. Lydia: a passing mention in a long answer
  await demo.say("It finds passing mentions too. Who talked about Lydia, the seller of purple?");
  await search("Lydia");
  await demo.say("Two places: a Spurgeon sermon list, and the answer about Paul's second missionary journey.");
  await demo.click(hit("Paul's second missionary journey"), { ms: 1200 });
  await demo.say("There she is, in the story of Philippi.", { ms: 3500 });

  // 3. Filters: questions only, then dates
  await demo.say("The Filters narrow a search. Say we want only the times we asked about the Sabbath, "
    + "not every answer that mentions it.");
  await search("sabbath");
  const count = async () => results.locator(".conv-hit").count();
  const before = await count();
  await demo.say(`"Sabbath" turns up ${before} times, some in answers about quite other things.`, { ms: 3500 });
  await demo.click(page.getByRole("button", { name: /^Filters/ }), { ms: 800 });
  await demo.click(page.getByLabel("Questions only"), { ms: 1500 });
  await demo.say(`With "Questions only", just the ${await count()} questions that asked about it are left.`, { ms: 3500 });

  await demo.click(page.getByLabel("Questions only"), { ms: 600 });
  await demo.say("And dates: here, only what was said about baptism since the first of December.");
  await search("baptism");
  const from = page.locator(".conv-filters input[type=date]").first();
  await demo.point(from, 800);
  await from.fill("2026-12-01");
  await pause(1500);
  await demo.say(`The list shrinks to ${await count()}: the newer conversations only.`, { ms: 3500 });

  // clear the search: the list of conversations returns
  await from.fill("");
  await demo.click(page.getByRole("button", { name: /^Filters/ }), { ms: 400 });
  await box.fill("");
  await pause(800);
  await demo.say("Search past conversations: type a word, see every question where it came up, "
    + "and jump straight to the place.", { ms: 5000 });
}
