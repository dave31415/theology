// The feature branches the demos show, in the order `node run.mjs all` plays them. Each runs from
// its own worktree (../theology-wt/<branch>), which has its own data, on its own port.

export const WORKTREES = process.env.DEMO_WORKTREES || "/Users/david/code/theology-wt";
// DEMO_WORKTREE=<path>: play every demo from that one checkout (the features merged together).
const ONE = process.env.DEMO_WORKTREE;

export const FEATURES = [
  { id: "proof-texts", title: "Proof texts and confession harmony", port: 8201 },
  { id: "through-the-centuries", title: "Interpretation through the centuries", port: 8202 },
  { id: "cross-references", title: "Cross-references in the reader", port: 8203 },
  { id: "person-pages", title: "Person and place pages", port: 8204 },
  { id: "timelines", title: "Timelines", port: 8205 },
  { id: "export", title: "Export an answer or conversation", port: 8206 },
  { id: "book-intros", title: "Book introductions", port: 8207 },
  { id: "glossary", title: "Glossary", port: 8208 },
  { id: "library-search", title: "Library search", port: 8209 },
  { id: "conversation-search", title: "Search past conversations", port: 8210 },
].map((f) => ({ ...f, worktree: ONE || `${WORKTREES}/${f.id}`, url: `http://127.0.0.1:${f.port}/` }));
