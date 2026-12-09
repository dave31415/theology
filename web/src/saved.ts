// A saved conversation's questions, as the chat showed them (GET /api/conversations/{name}, built
// by src/theo/saved.py), become turns of the chat again: the same view as a live answer, with its
// Terse, Regular and Extended versions, Passages read, lookups, time and cost.
import type { SavedTurn } from "./api";
import type { Turn } from "./components/Chat";
import { splitAnswer } from "./sections";

/** The Terse version shown: the summary, then the Regular answer's Sources. */
export function terseText(summary: string, regular: string): string {
  const sources = splitAnswer(regular).sources;
  return summary + (sources ? `\n\n**Sources**\n${sources}` : "");
}

/** The note shown when the summary cites what the Regular answer doesn't. */
export function terseNote(unverified: string[]): string | null {
  return unverified.length
    ? `Note: the summary cites ${unverified.join(", ")}, which the full answer doesn't. Check the Regular version.`
    : null;
}

export function fromSaved(t: SavedTurn, session: string | null): Turn {
  const versions: Turn["versions"] = t.answer ? { regular: t.answer } : undefined;
  if (versions && t.terse) versions.terse = terseText(t.terse.text, t.answer);
  if (versions && t.extended) versions.extended = t.extended;
  return {
    question: t.question,
    text: t.answer,
    steps: t.steps.map((s) => ({ kind: "activity", label: s.label, detail: s.detail })),
    read: t.read,
    streaming: false,
    error: t.error,
    cost: t.cost,
    timing: t.timing,
    conversation: session,
    cached: t.cached ?? undefined,
    versions,
    view: versions ? "regular" : undefined,
    working: null,
    note: null,
    settings: t.settings,
  };
}
