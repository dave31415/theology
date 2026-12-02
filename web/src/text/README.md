# Text pages

Longer passages of the app's wording, as Markdown, so they can be edited as ordinary text. Each is
imported whole (`import about from "./text/about.md?raw"`) and rendered with `react-markdown`.

- `about.md`: the About page (sidebar, and "What is Theo?" on the sign-in page).

After editing, rebuild the client (`npm run build` in `web/`) and reload; `npm run dev` shows
changes straight away.
