/** Node Markdown is written for the agent: headings end in (`id`) and the outline of a long
 *  passage lists children as "- `id` Heading (1,234w)". Hide the IDs and make the outline links. */
export function readable(md: string): string {
  return md
    .replace(/^- `([\w.-]+)` (.+?) \(([\d,]+)w[^)]*\)(.*)$/gm, (_m, id, heading, words) =>
      `- [${heading}](#node:${id}) (${words} words)`)
    .replace(/^\[([\d,]+) words in all — too long to show whole\. Read a child:\]$/m,
      "*This passage is long ($1 words). Open a part:*")
    .replace(/^\[starts partway through, ([\d,]+) words in, before the passage found\]$/m,
      "*(Starting partway through, $1 words in, a little before the passage found.)*")
    .replace(/^\[own text continues: ([\d,]+) words in all; use --max-words to read more\]$/m,
      "*(Shortened here: $1 words in all.)*")
    .replace(/^(#{1,6} .+?)\s+\(`[\w.-]+`\)\s*$/gm, "$1");
}
