// The confession harmony (HarmonyView.tsx): a section of the Westminster Confession or a catechism
// question beside its 1647 text, the Savoy Declaration and the 1689 (/api/harmony, st.index.harmony).

export type Run = { op: "same" | "del" | "ins"; text: string };
export type Counterpart = {
  work: string;
  name: string;
  node_id: string | null;
  cite: string | null;
  label: string;
  ratio: number;
  runs: Run[];
};
export type Harmony = {
  node_id: string;
  family: "wcf" | "wlc" | "wsc";
  base: { work: string; name: string; node_id: string; cite: string; text: string; label: string | null };
  notes: { work: string; name: string; note: string }[];
  others: Counterpart[];
  prev: string | null;
  next: string | null;
};

/** The works whose sections can be compared: a Compare button shows on these. */
const COMPARABLE = /^(wcf|wcf1647|savoy|lbcf)\.\d+\.\d+$|^(wlc|wsc|wlc1647|wsc1647)\.q\d+$/;
export const comparable = (id: string) => COMPARABLE.test(id);

/** What the Compare button says: the Confession is compared with Savoy and the 1689 too. */
export const compareLabel = (id: string) =>
  /^(wlc|wsc)/.test(id) ? "Compare with the 1647 text" : "Compare with the 1647 text, Savoy and the 1689";

/** The link that opens the harmony in the side panel, and back. */
export const harmonyTarget = (id: string, withWork = "all") =>
  withWork === "all" ? `harmony:${id}` : `harmony:${id}?with=${withWork}`;
export function parseHarmony(target: string): { id: string; with: string } {
  const [id, query] = target.replace(/^harmony:/, "").split("?with=");
  return { id, with: query || "all" };
}

/** A label's look: the same words, a change of wording, or of substance. */
export function labelClass(label: string): string {
  if (label === "Identical") return "same";
  if (label === "Wording only") return "wording";
  if (label.startsWith("Not in") || label.startsWith("Added in")) return "absent";
  return "changed";
}
