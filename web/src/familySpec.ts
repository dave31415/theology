// A family tree in an answer: the agent writes a ```family block (see study/CLAUDE.md), e.g.
//
//   title: Abraham's family
//   root: abraham_58
//
// - `root:` the person at the centre, by ID from `st person` / `st people` (a name works too:
//   the most named person who goes by it);
// - `title:` the heading;
// - `focus:` who to show first, if not the root (the larger view opens on whoever the small one
//   was showing; its home button still goes back to the root).
// A block with no keys at all is the root ("abraham_58"), so "family:abraham_58" opens that family.

export interface FamilySpec {
  title: string;
  root: string;
  focus: string;
}

export function parseFamilySpec(text: string): FamilySpec {
  const spec: FamilySpec = { title: "", root: "", focus: "" };
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const keyed = lines.filter((l) => /^(title|root|focus)\s*:/i.test(l));
  if (!keyed.length) {
    spec.root = lines.join(" ");
    return spec;
  }
  for (const l of keyed) {
    const i = l.indexOf(":");
    const key = l.slice(0, i).trim().toLowerCase() as keyof FamilySpec;
    spec[key] = l.slice(i + 1).trim();
  }
  return spec;
}

/** The block for the same tree, shown first at `focus`. */
export function familyBlock(spec: FamilySpec, focus: string): string {
  return [spec.title && `title: ${spec.title}`, `root: ${spec.root}`, focus !== spec.root && `focus: ${focus}`]
    .filter(Boolean)
    .join("\n");
}

/** A person's known ancestors and descendants: short for beside a name ("↑21 ↓731"), and in words.
 *  A side with none is left out; both are "" when there are none at all. */
export function lineageText(p: { ancestors: number; descendants: number }): { short: string; words: string } {
  const sides = [
    { n: p.ancestors, arrow: "↑", word: "ancestor" },
    { n: p.descendants, arrow: "↓", word: "descendant" },
  ].filter((s) => s.n > 0);
  return {
    short: sides.map((s) => `${s.arrow}${s.n}`).join(" "),
    words: sides.map((s) => `${s.n} known ${s.word}${s.n === 1 ? "" : "s"}`).join(", "),
  };
}

/** The heading for a family tree: its title, else "Family tree". */
export function familyTitle(spec: FamilySpec): string {
  return spec.title || "Family tree";
}
