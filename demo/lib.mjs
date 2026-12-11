// Helpers for the feature demos: captions on screen, pointing at things, and pacing.
//
// A scenario is `export default async function (demo) { ... }`, given a Demo: demo.page is the
// Playwright page, already open at Theo's home page and signed in as the owner (--no-auth).

export const SPEED = Number(process.env.DEMO_SPEED || 1); // 2 = twice as fast, 0.5 = slower

/** Wait `ms` milliseconds, scaled by DEMO_SPEED. */
export const pause = (ms) => new Promise((r) => setTimeout(r, ms / SPEED));

const CAPTION_CSS = `
  position: fixed; left: calc(50% + 130px); top: 18px; transform: translateX(-50%);
  max-width: 900px; z-index: 2147483647; pointer-events: none;
  background: rgba(20, 24, 33, 0.92); color: #fff; border-radius: 12px;
  padding: 14px 22px; font: 17px/1.45 -apple-system, system-ui, sans-serif;
  box-shadow: 0 8px 30px rgba(0,0,0,.35); transition: opacity .3s;
`;

export class Demo {
  constructor(page, feature) {
    this.page = page;
    this.feature = feature;
  }

  /** Show a caption at the foot of the screen (a title in bold, then the text), and hold it
   *  long enough to read: about 60 ms a character, at least 2.5 s, unless `ms` is given. */
  async say(text, { title = this.feature.title, ms } = {}) {
    await this.page.evaluate(
      ([title, text, css]) => {
        let el = document.getElementById("__demo_caption");
        if (!el) {
          el = document.createElement("div");
          el.id = "__demo_caption";
          el.style.cssText = css;
          document.body.appendChild(el);
        }
        el.innerHTML = "";
        const b = document.createElement("div");
        b.style.cssText = "font-weight:600;font-size:13px;letter-spacing:.06em;text-transform:uppercase;opacity:.7;margin-bottom:4px";
        b.textContent = title;
        const t = document.createElement("div");
        t.textContent = text;
        el.append(b, t);
        el.style.opacity = "1";
      },
      [title, text, CAPTION_CSS],
    );
    await pause(ms ?? Math.max(2500, text.length * 60));
  }

  /** Hide the caption. */
  async quiet() {
    await this.page.evaluate(() => {
      const el = document.getElementById("__demo_caption");
      if (el) el.style.opacity = "0";
    });
  }

  /** Draw a ring round an element for a moment, so the viewer sees what's about to happen. */
  async point(locator, ms = 1200) {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (!box) return;
    await this.page.evaluate(
      ([b]) => {
        const r = document.createElement("div");
        r.className = "__demo_ring";
        r.style.cssText = `position:fixed;z-index:2147483646;pointer-events:none;border:3px solid #f5a623;
          border-radius:10px;box-shadow:0 0 0 6px rgba(245,166,35,.25);transition:opacity .3s;
          left:${b.x - 6}px;top:${b.y - 6}px;width:${b.width + 12}px;height:${b.height + 12}px`;
        document.body.appendChild(r);
        setTimeout(() => { r.style.opacity = "0"; setTimeout(() => r.remove(), 400); }, 1600);
      },
      [box],
    );
    await pause(ms);
  }

  /** Point at an element, then click it. */
  async click(locator, { ms = 1500 } = {}) {
    await this.point(locator, 900);
    await locator.click();
    await pause(ms);
  }

  /** Type into a field the way a person would. */
  async type(locator, text, { ms = 1200 } = {}) {
    await this.point(locator, 700);
    await locator.click();
    await locator.pressSequentially(text, { delay: 70 / SPEED });
    await pause(ms);
  }

  /** Hover over an element (for cards that appear on hover). */
  async hover(locator, { ms = 2500 } = {}) {
    await this.point(locator, 700);
    await locator.hover();
    await pause(ms);
  }

  /** Scroll an element (or the page) smoothly by `dy` pixels. */
  async scroll(dy, locator = null, { ms = 1500 } = {}) {
    if (locator) await locator.hover();
    for (let i = 0; i < 10; i++) {
      await this.page.mouse.wheel(0, dy / 10);
      await pause(60);
    }
    await pause(ms);
  }

  /** Go back to the home page (a fresh start for the next part of a scenario). */
  async home() {
    await this.page.goto(this.feature.url);
    await this.page.waitForLoadState("networkidle");
    await pause(800);
  }
}
