-- Cross-references (st.index.crossrefs): OpenBible.info's links from a verse to a verse or
-- passage, with readers' votes, and data/crossrefs.yaml's corrections.
--   book_ord, chapter, verse              the verse linked from
--   to_book_ord, to_start, to_stop        the verses linked to, as chapter*1000 + verse (as in passages)
--   votes                                 readers' votes (pairs voted below 0 are left out)
--   reverse                               1: not in the data this way round, but the other way
--                                         (B -> A for its A -> B), ranked a little lower
CREATE TABLE IF NOT EXISTS crossrefs (
  book_ord INT, chapter INT, verse INT,
  to_book_ord INT, to_start INT, to_stop INT,
  votes INT,
  reverse INT
);
CREATE INDEX IF NOT EXISTS crossrefs_from ON crossrefs(book_ord, chapter, verse);
