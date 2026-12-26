// What needs the owner, as the admin page's Needs attention, the Admin button and the reminder
// say it (src/theo/attention.py counts them).
import type { Attention } from "../../api";

export type AdminTab = "people" | "activity" | "settings";

/** One thing needing the owner: what to say, and where on the admin page it is dealt with. */
export type Need = { key: keyof Omit<Attention, "total">; n: number; text: string; tab: AdminTab; anchor: string };

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function needs(a: Attention): Need[] {
  const all: Need[] = [
    { key: "locked", n: a.locked, text: plural(a.locked, "attempt to exploit Theo", "attempts to exploit Theo"), tab: "people", anchor: "admin-signins" },
    { key: "waiting", n: a.waiting, text: `${plural(a.waiting, "person", "people")} waiting for approval`, tab: "people", anchor: "admin-waiting" },
    { key: "feedback", n: a.feedback, text: `${a.feedback} new feedback`, tab: "activity", anchor: "admin-feedback" },
    { key: "answers", n: a.answers, text: `${plural(a.answers, "answer", "answers")} went wrong`, tab: "activity", anchor: "admin-answers" },
    { key: "signins", n: a.signins, text: plural(a.signins, "sign-in problem", "sign-in problems"), tab: "people", anchor: "admin-signins" },
    { key: "flagged", n: a.flagged, text: plural(a.flagged, "note of a reader sending much that isn't for Theo", "notes of readers sending much that isn't for Theo"), tab: "people", anchor: "admin-signins" },
    { key: "signups", n: a.signups, text: plural(a.signups, "new sign-up", "new sign-ups"), tab: "people", anchor: "admin-signins" },
  ];
  return all.filter((x) => x.n > 0);
}

/** A sentence for the reminder: "1 person waiting for approval and 2 new feedback". */
export function needsSentence(a: Attention): string {
  const t = needs(a).map((x) => x.text);
  return t.length <= 1 ? (t[0] ?? "") : `${t.slice(0, -1).join(", ")} and ${t[t.length - 1]}`;
}

/** What the reminder was last dismissed for: it shows again only when something changes. */
export const signature = (a: Attention) => needs(a).map((x) => `${x.key}${x.n}`).join(" ");

/** "just now", "5 min ago", "3 h ago", "2 days ago", or the date. */
export function ago(iso: string | null): string {
  if (!iso) return "never";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 30 * 86400) return `${Math.round(s / 86400)} days ago`;
  return iso.slice(0, 10);
}

export const money = (n: number) => (n < 0.005 ? "–" : `$${n.toFixed(2)}`);
