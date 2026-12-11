-- Every Scripture reference in the library's text (st.index.citations).
--   kind     proof: a reference in a standard's footnote (the proof texts of WCF 1.1, HC Q. 1);
--            text: a reference in the prose of any work, a standard's included
--   book_ord, start, stop: the verses cited, as chapter*1000 + verse (as in passages); only verses
--            and ranges of at most st.index.citations.MAX_VERSES verses, never whole chapters
--   marker   proof: the footnote's label ('1.1a', 'q1b'); text: NULL
--   clause   proof: the words the footnote is attached to; text: NULL (the sentence is cut from
--            the node's text at pos when asked for: st.index.citations.excerpt)
--   pos      where the reference (proof: the footnote's marker) is in the node's text, as a
--            character offset: the order of the references within the node
CREATE TABLE IF NOT EXISTS citations (
  node_id TEXT, work_id TEXT,
  kind TEXT,
  book_ord INT, start INT, stop INT,
  marker TEXT,
  clause TEXT,
  pos INT
);
CREATE INDEX IF NOT EXISTS citations_ref ON citations(book_ord, start, stop);
CREATE INDEX IF NOT EXISTS citations_node ON citations(node_id);
-- How many references each node has (rows of citations, both kinds), for telling a section that
-- is about a verse from one that lists it among forty others. Nodes with none have no row.
CREATE TABLE IF NOT EXISTS citation_counts (
  node_id TEXT PRIMARY KEY, work_id TEXT, refs INT
);
