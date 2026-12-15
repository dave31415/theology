-- Every verse of Scripture the library's text cites (st.index.citations).
CREATE TABLE IF NOT EXISTS citations (
  node_id TEXT, work_id TEXT,
  kind TEXT,                         -- proof (a footnote of the standards) | text (a reference in prose)
  book_ord INT, start INT, stop INT, -- chapter*1000 + verse, as in passages
  marker TEXT,                       -- proof: the footnote's label ('2.1a'); text: NULL
  clause TEXT,                       -- proof: the words the footnote is attached to; text: NULL
  pos INT                            -- where in the node's text the reference stands (characters)
);
CREATE INDEX IF NOT EXISTS citations_ref ON citations(book_ord, start, stop);
CREATE INDEX IF NOT EXISTS citations_node ON citations(node_id);
