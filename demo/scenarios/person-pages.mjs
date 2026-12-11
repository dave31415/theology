// Person and place pages: from the Bible reader's "People and places", the page's search box,
// a family tree's "Open page" and a map's "Open the place page". No model calls.
import { pause } from "../lib.mjs";

export default async function (demo) {
  const { page } = demo;
  const panel = page.locator("aside.panel");
  const person = panel.getByRole("region", { name: "Person" });
  const place = panel.getByRole("region", { name: "Place" });
  const search = (region) => region.getByPlaceholder("Find someone or somewhere…");

  await demo.say(
    "Everyone and everywhere the Bible names now has its own page: who they were, their family, the places named with them, and every verse that names them.",
  );

  // 1. From the Bible reader
  await demo.say("Let's start in the Bible reader, at Acts 13, where Barnabas and Saul are sent out from Antioch.");
  await demo.click(page.getByRole("button", { name: "Read the Bible" }).first());
  await demo.click(page.locator("button.reader-place"));
  await demo.type(page.getByLabel("Bible reference or description"), "Acts 13");
  await demo.click(page.getByRole("button", { name: "Go", exact: true }), { ms: 2500 });

  const acts13 = page
    .locator("article.reader-chapter")
    .filter({ has: page.locator("h2.reader-ch-title", { hasText: /^Acts 13(?!\d)/ }) });
  await demo.say('Each chapter now has a "People and places" button beside its title.');
  await demo.click(acts13.getByRole("button", { name: "People and places" }), { ms: 2000 });
  await demo.say("Here is everyone and everywhere Acts 13 names. Let's open Barnabas.");
  await demo.click(acts13.locator(".chapter-names").getByRole("button", { name: "Barnabas", exact: true }), { ms: 2500 });

  await demo.say(
    "Barnabas's page opens beside the chapter: his other names, the old meaning of his name (\"son of consolation\") and his entries in Easton's and Smith's Bible dictionaries.",
  );
  await demo.point(person.locator(".name-head"), 1500);
  await demo.say("Below: his family, a map of the places named with him, and then every verse that names him.");
  await demo.scroll(450, person.locator(".name-page"), { ms: 2500 });

  // 2. A place page, from the person page
  await demo.say("Places link to their own pages. Let's open Antioch, where the church first sent out missionaries.");
  await demo.scroll(-450, person.locator(".name-page"), { ms: 800 });
  await demo.click(person.locator(".name-list").getByRole("button", { name: "Antioch", exact: true }), { ms: 2500 });
  await demo.say(
    "Antioch's page says where it was and how sure we are, shows it on a map, and lists the people named there: Barnabas, Paul, Lucius, Manaen, Simeon and the rest.",
  );
  await demo.scroll(500, place.locator(".name-page"), { ms: 3000 });

  // 3. The search box
  await demo.say("Every page has a search box for finding anyone or anywhere in the Bible. Let's look up David.");
  await demo.scroll(-800, place.locator(".name-page"), { ms: 500 });
  await demo.type(search(place), "David", { ms: 1800 });
  await demo.click(place.locator(".fam-found li").filter({ hasText: /^person/ }).getByRole("button", { name: "David", exact: true }).first(), { ms: 2500 });
  await demo.say("David is named in nearly 900 verses. His page has his whole family to explore: parents, wives, children by each mother, brothers and sisters.");
  await demo.scroll(500, person.locator(".name-page"), { ms: 3000 });

  await demo.say("God has a page too, with the names Scripture gives him: the LORD, Father, the Almighty.");
  await demo.scroll(-800, person.locator(".name-page"), { ms: 500 });
  await demo.type(search(person), "God", { ms: 1800 });
  await demo.click(person.locator(".fam-found").getByRole("button", { name: "God", exact: true }), { ms: 3000 });
  await demo.point(person.locator(".name-head p").first(), 2500);

  // 4. From a family tree in an answer
  await demo.say("Pages also open from answers. Here is a saved answer with Abraham's family tree.");
  await page.keyboard.press("Escape"); // close the side panel
  await demo.click(page.getByText("Abraham's family tree", { exact: true }).first(), { ms: 2500 });
  const tree = page.locator("main figure.fam-card").first();
  await tree.scrollIntoViewIfNeeded();
  await demo.say('The person at the centre of a family tree now has an "Open page" link.');
  await demo.click(tree.getByRole("button", { name: "Open page" }), { ms: 2500 });

  // 5. From a map in an answer
  await demo.say("And from maps: a saved answer on Paul's second missionary journey.");
  await page.keyboard.press("Escape");
  await demo.click(page.getByText("Paul's second missionary jou", { exact: false }).first(), { ms: 2500 });
  const map = page.locator("main figure.map-card").first();
  await map.scrollIntoViewIfNeeded();
  await demo.click(map.getByRole("button", { name: "Larger map and details" }), { ms: 2500 });
  await demo.say("Choose a place on the larger map, here Philippi, where Lydia believed…");
  const mapPanel = panel.getByRole("region", { name: "Map" });
  await demo.click(mapPanel.locator(".place-list").getByRole("button", { name: "Philippi" }), { ms: 2000 });
  await demo.say('…and "Open the place page" takes you to everything on Philippi.');
  await demo.click(mapPanel.getByRole("button", { name: "Open the place page" }), { ms: 2500 });
  await demo.scroll(500, place.locator(".name-page"), { ms: 3000 });

  await demo.say(
    "Person and place pages: free and immediate, from the reader, the search box, family trees and maps, with \"Ask Theo about…\" at the foot when you want a full answer.",
  );
  await pause(500);
}
