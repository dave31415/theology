# Text pages

The app's longer wording, as Markdown, so it can be edited as ordinary text. Each file is
imported whole (`import about from "./text/about.md?raw"`). Keep lines to 90 characters.

- `landing.md`: the front page for signed-out visitors (`Landing.tsx`). The paragraphs before
  the first `##` are the introduction under the headline (`content.tagline`); the `##` sections
  follow the example answers. Full Markdown.
- `landing-tour.md`: the front page's screenshots, each a `### ` heading, then its image
  (`![description](/landing/name.webp)`, the file in `web/public/landing/`) and the text
  beside it. A second image straight after the first is shown instead on phones (up to 600px
  wide): a narrower crop, so its text stays legible. Images alternate sides.
- `about.md`: the About page (sidebar, and "What is Theo?" on the sign-in page). Full
  Markdown: `#` the title, `##` sections, bold, lists, links.
- `welcome.md`: the welcome screen of a new chat. Plain paragraphs, separated by blank
  lines; the lines of a paragraph are joined.
- `examples.md`: the example questions; the welcome screen shows three at random. Each
  question starts with `- `, and may go on to an indented next line; other lines are
  ignored.
- `invite.md`: the message to send with an invitation (plain text, not rendered).
  Paragraphs are separated by blank lines and their lines joined; a line ending in `\`
  keeps its line break. `{link}`, `{site}`, `{days}` and `{questions}` are filled in.

Short labels stay in `src/content.ts`. After editing, rebuild the client (`npm run build`
in `web/`) and reload; `npm run dev` shows changes straight away.
