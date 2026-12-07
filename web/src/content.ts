// The subject-specific wording of the app, kept in one place. Everything else in the client
// is about chat, sources and display, and doesn't need to know what the library is about.
// The longer passages are Markdown files in src/text/ (see its README), read in here.
import examples from "./text/examples.md?raw";
import invite from "./text/invite.md?raw";
import welcome from "./text/welcome.md?raw";

/** A text's paragraphs: the blocks between blank lines, each joined into one line, except
 *  that a line ending in a backslash keeps its line break (as in Markdown). */
export function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) =>
      p
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean)
        .map((l, i, all) => (l.endsWith("\\") ? l.slice(0, -1).trimEnd() + "\n" : i < all.length - 1 ? l + " " : l))
        .join("")
        .trim(),
    )
    .filter(Boolean);
}

/** The items of a Markdown list ("- …" lines, continued on indented lines); anything else in
 *  the file is ignored. */
export function listItems(text: string): string[] {
  const items: string[] = [];
  let inItem = false;
  for (const line of text.split("\n")) {
    const start = line.match(/^\s*[-*]\s+(.+?)\s*$/);
    if (start) {
      items.push(start[1]);
      inItem = true;
    } else if (inItem && /^\s+\S/.test(line)) {
      items[items.length - 1] += " " + line.trim();
    } else {
      inItem = false;
    }
  }
  return items;
}

export const content = {
  logoAlt: "Theo — Explore theology",
  /** The front page's headline, above text/landing.md. */
  tagline: "Questions in theology, answered from the sources.",
  /** The welcome screen, one string per paragraph (text/welcome.md). */
  welcome: paragraphs(welcome),
  /** Example questions; the welcome screen shows three at random (text/examples.md, src/examples.ts). */
  examples: listItems(examples),
  /** The message the owner sends with an invitation (text/invite.md); {link}, {site}, {days} and
   *  {questions} are filled in. Paragraphs as in the file; a line ending in "\\" keeps its break. */
  inviteMessage: paragraphs(invite).join("\n\n"),
  /** Under the favoured-shelves checkboxes in Settings › Answers. */
  shelvesNote: "Scripture and the Westminster Standards still come first; these shelves are searched as well.",
};
