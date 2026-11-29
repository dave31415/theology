// Split an answer into the sections the study prompt asks for, so the UI can order and collapse
// them: the answer itself, **Beyond your library**, and **Sources**. Study mode writes Sources
// first; the UI shows Beyond your library first.

export type Sections = {
  head: string; // a saved conversation's question heading, shown above the sections
  main: string;
  beyond: string;
  sources: string;
  tail: string; // a saved conversation's <details> (Passages read), left as it is
};

const SOURCES = /^\s*(?:\*\*Sources:?\*\*:?|#{2,4} Sources)\s*$/i;
// "**Beyond your library**" on its own line, or "**Beyond your library.** text…" / ":** text…"
const BEYOND = /^\s*(?:\*\*Beyond your library[.:]?\*\*[.:]?|#{2,4} Beyond your library)\s*(.*)$/i;

export function splitAnswer(md: string): Sections {
  const out: Sections = { head: "", main: "", beyond: "", sources: "", tail: "" };
  const lines = md.split("\n");
  let i = 0;
  // A saved turn starts with "## question", or "## Question" plus a quoted question.
  if (lines[0]?.startsWith("## ")) {
    const head = [lines[0]];
    i = 1;
    while (i < lines.length && (lines[i].trim() === "" || lines[i].startsWith(">"))) head.push(lines[i++]);
    out.head = head.join("\n");
  }
  let key: keyof Sections = "main";
  const parts: Record<keyof Sections, string[]> = { head: [], main: [], beyond: [], sources: [], tail: [] };
  for (; i < lines.length; i++) {
    const line = lines[i];
    let m: RegExpMatchArray | null;
    if (key !== "tail" && line.startsWith("<details")) key = "tail";
    else if (key !== "tail" && SOURCES.test(line)) {
      key = "sources";
      continue;
    } else if (key !== "tail" && (m = line.match(BEYOND))) {
      key = "beyond";
      if (m[1].trim()) parts.beyond.push(m[1]);
      continue;
    }
    parts[key].push(line);
  }
  out.main = parts.main.join("\n").trim();
  out.beyond = parts.beyond.join("\n").trim();
  out.sources = parts.sources.join("\n").trim();
  out.tail = parts.tail.join("\n").trim();
  return out;
}

/** Number of bullets in a Sources section. */
export function countItems(md: string): number {
  return (md.match(/^\s*[-*] /gm) || []).length;
}
