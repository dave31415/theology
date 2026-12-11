// Export: an answer, or a whole conversation, as a Markdown file or a print page (PDF) that
// draws the answer's maps and family trees. Uses two real saved conversations.
import { pause } from "../lib.mjs";


/** Show a downloaded file's text in a panel over the page, then take it away. */
async function showFile(demo, name, text, hold) {
  const { page } = demo;
  await page.evaluate(([name, text]) => {
    const wrap = document.createElement("div");
    wrap.id = "__demo_file";
    wrap.style.cssText = `position:fixed;inset:0;z-index:2147483640;background:rgba(20,24,33,.45);
      display:flex;align-items:center;justify-content:center;padding-top:90px`;
    const box = document.createElement("div");
    box.style.cssText = `width:900px;max-height:720px;display:flex;flex-direction:column;background:#fff;
      color:#222;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.4);overflow:hidden`;
    const head = document.createElement("div");
    head.style.cssText = "padding:12px 18px;background:#f1ede6;font:600 14px system-ui;border-bottom:1px solid #ddd";
    head.textContent = "Downloaded: " + name;
    const pre = document.createElement("pre");
    pre.id = "__demo_file_text";
    pre.style.cssText = "margin:0;padding:18px;overflow:auto;white-space:pre-wrap;font:13px/1.5 ui-monospace,Menlo,monospace";
    pre.textContent = text;
    box.append(head, pre);
    wrap.append(box);
    document.body.append(wrap);
  }, [name, text]);
  await pause(hold);
  // scroll down the file slowly, to the sources at its end
  for (let i = 0; i < 30; i++) {
    await page.evaluate(() => { const p = document.getElementById("__demo_file_text"); p.scrollTop += p.scrollHeight / 30; });
    await pause(120);
  }
}

/** Open the Export menu under the last answer on screen. */
async function openExport(demo) {
  const exp = demo.page.locator("summary", { hasText: /^Export$/ }).last();
  await exp.scrollIntoViewIfNeeded();
  await demo.click(exp, { ms: 600 });
  // the menu drops down under the last answer, partly behind the question box: bring it up
  await demo.scroll(400, demo.page.locator(".export-menu ul").last(), { ms: 800 });
}

/** Follow a PDF choice in this same window (rather than a new tab, so the video keeps it). */
async function openPrintPage(demo, label) {
  const { page } = demo;
  const item = page.getByRole("menuitem", { name: label }).last();
  await item.evaluate((a) => a.removeAttribute("target"));
  await demo.point(item, 900);
  await Promise.all([page.waitForURL(/\/export\//), item.click()]);
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(() => window.__printCalled === true, null, { timeout: 20000 });
}

export default async function (demo) {
  const { page } = demo;
  // The print page opens the browser's print dialog by itself; here it only notes that it would.
  await page.addInitScript(() => { window.print = () => { window.__printCalled = true; }; });

  await demo.say("Export lets you keep an answer, or a whole conversation, as a document of your own: "
    + "to file away in your notes, hand out in a Bible study, or print.");

  // 1. Paul's second missionary journey: Markdown, then PDF with its map
  await demo.say("Let's open a past conversation about Paul's second missionary journey. Its answer has a map.");
  await demo.click(page.getByRole("button", { name: /Paul's second missionary/ }), { ms: 2000 });
  await demo.say("Under every answer, beside “Create public link”, there is now an Export menu.");
  await openExport(demo);
  await demo.say("It offers four choices: this answer or the whole conversation, each as a plain document "
    + "(Markdown) or as a PDF ready to print.");

  await demo.say("First, this answer as a document. It downloads straight away.", { ms: 2500 });
  const item = page.getByRole("menuitem", { name: "This answer, as Markdown" }).last();
  await demo.point(item, 900);
  const [download] = await Promise.all([page.waitForEvent("download"), item.click()]);
  const fs = await import("node:fs");
  const text = fs.readFileSync(await download.path(), "utf8");
  await demo.say("Here is the downloaded file: the question as its title, the answer, and the sources it drew on, "
    + "listed at the end. It opens in any notes app or word processor.", { ms: 500 });
  await showFile(demo, download.suggestedFilename(), text, 3500);
  await pause(3000);
  await page.evaluate(() => document.getElementById("__demo_file")?.remove());

  await demo.say("Now the same answer as a PDF. This opens a page laid out for printing, with the map drawn just as in the answer.");
  await openExport(demo);
  await openPrintPage(demo, "This answer, as PDF");
  await demo.say("The print dialog opens by itself once the page is ready: choose “Save as PDF” there to keep a copy. "
    + "(In this demo we skip the dialog.)");
  await pause(1500);
  // scroll down smoothly until the map sits in the middle of the screen
  await page.evaluate(() => {
    const m = document.querySelector(".print-page .map-box");
    if (m) window.scrollTo({ top: m.getBoundingClientRect().top + window.scrollY - 250, behavior: "smooth" });
  });
  await pause(800);
  await demo.say("The map of the journey is in the document, with its credit to OpenBible.info.", { ms: 4000 });
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" }));
  await pause(1500);
  await demo.say("At the end come the sources, and a note that Theo wrote it, so readers know to check them.", { ms: 4000 });

  // 2. Abraham's family tree: the whole conversation as a PDF, tree included
  await demo.home();
  await demo.say("Family trees go into the PDF too. Here is a conversation about Abraham's family.");
  await demo.click(page.getByRole("button", { name: /^Abraham's family tree/ }), { ms: 2000 });
  await openExport(demo);
  await demo.say("This time we export the whole conversation, every question and answer, as one PDF.", { ms: 3000 });
  await openPrintPage(demo, "The whole conversation, as PDF");
  await pause(1200);
  await demo.say("Abraham's family tree is drawn in the document, ready to print for a class or a sermon file.", { ms: 4500 });
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" }));
  await pause(1500);
  await demo.say("At the end, the usual reminder to check the sources, and a credit for the family data.", { ms: 3000 });

  await demo.home();
  await demo.say("Export: any answer, or a whole conversation, kept as a document or printed as a PDF, "
    + "maps and family trees included.", { ms: 5000 });
}
