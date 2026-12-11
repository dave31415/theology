// Play the feature demos in a visible Chrome window, with captions, and record each as a video.
//
//   node run.mjs all                  every feature, one after another
//   node run.mjs glossary timelines   just these
//   node run.mjs --list               the features and whether each is ready
//
// Options (environment): DEMO_SPEED=2 (faster) or 0.5 (slower); DEMO_HEADLESS=1 (no window: for
// checking a scenario); DEMO_NO_BUILD=1 (skip `npm run build` when web/dist is already current).
//
// For each feature it: builds that worktree's web app, starts `theo serve --no-auth` there on the
// feature's port, opens Chrome on it, runs scenarios/<id>.mjs, saves the video to
// videos/<id>.webm, and stops the server. Nothing is asked of Theo's model: the demos use the
// library, the reader and saved conversations, and show "sample answers" where an answer is needed.

import { spawn, execSync } from "node:child_process";
import { existsSync, mkdirSync, renameSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { Demo, pause } from "./lib.mjs";
import { FEATURES } from "./features.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const VIDEOS = join(HERE, "videos");
const headless = process.env.DEMO_HEADLESS === "1";

function ready(f) {
  return existsSync(join(f.worktree, "web")) && existsSync(join(HERE, "scenarios", `${f.id}.mjs`));
}

async function waitFor(url, seconds = 90) {
  for (let i = 0; i < seconds * 2; i++) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`Theo didn't start at ${url}`);
}

async function runOne(f, browser) {
  console.log(`\n▶ ${f.title}  (${f.worktree}, port ${f.port})`);
  if (process.env.DEMO_NO_BUILD !== "1") {
    console.log("  building the web app…");
    execSync("npm run build --silent", { cwd: join(f.worktree, "web"), stdio: "ignore" });
  }
  const server = spawn("uv", ["run", "theo", "serve", "--no-auth", "--port", String(f.port)], {
    cwd: f.worktree, stdio: "ignore", detached: true,
  });
  try {
    await waitFor(`${f.url}api/me`);
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: join(VIDEOS, "tmp"), size: { width: 1440, height: 900 } },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    await page.goto(f.url);
    await page.waitForLoadState("networkidle");
    const demo = new Demo(page, f);
    const scenario = (await import(join(HERE, "scenarios", `${f.id}.mjs`))).default;
    try {
      await scenario(demo);
    } catch (e) {
      console.log(`  ✗ the demo stopped early: ${e.message.split("\n")[0]}`);
      await demo.say(`(The demo stopped early here: ${e.message.split("\n")[0]})`, { ms: 4000 }).catch(() => {});
    }
    await pause(1000);
    const video = page.video();
    await context.close();
    if (video) {
      const out = join(VIDEOS, `${f.id}.webm`);
      rmSync(out, { force: true });
      renameSync(await video.path(), out);
      console.log(`  video: ${out}`);
    }
  } finally {
    try { process.kill(-server.pid); } catch {}
  }
}

const args = process.argv.slice(2);
if (args.includes("--list") || args.length === 0) {
  for (const f of FEATURES) console.log(`${ready(f) ? "✓" : "·"} ${f.id.padEnd(22)} ${f.title}`);
  if (args.length === 0) console.log("\nnode run.mjs all  |  node run.mjs <id> …");
  process.exit(0);
}
const chosen = args.includes("all") ? FEATURES.filter(ready) : FEATURES.filter((f) => args.includes(f.id));
mkdirSync(VIDEOS, { recursive: true });
const browser = await chromium.launch({
  channel: "chrome", headless, args: ["--window-size=1460,1000", "--window-position=40,20"],
});
try {
  for (const f of chosen) await runOne(f, browser);
} finally {
  await browser.close();
}
console.log("\nDone.");
