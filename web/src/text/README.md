# Text pages

The app's longer wording, as Markdown, so it can be edited as ordinary text. Each file is imported
whole (`import about from "./text/about.md?raw"`).

- `about.md`: the About page (sidebar, and "What is Theo?" on the sign-in page). Full Markdown:
  `#` the title, `##` sections, bold, lists, links.
- `welcome.md`: the welcome screen of a new chat. Plain paragraphs, separated by blank lines.
- `examples.md`: the example questions; the welcome screen shows three at random. Each question
  is a line starting with `- `; other lines are ignored.
- `invite.md`: the message to send with an invitation, copied as written (plain text, not
  rendered). `{link}`, `{site}`, `{days}` and `{questions}` are filled in.

Short labels stay in `src/content.ts`. After editing, rebuild the client (`npm run build` in
`web/`) and reload; `npm run dev` shows changes straight away.
