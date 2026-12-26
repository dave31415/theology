-- Confession harmony (st.index.harmony, from data/harmony.yaml): which section of each confession
-- corresponds to which section of the American Westminster Standards.
CREATE TABLE IF NOT EXISTS harmony (
  base TEXT,                         -- the row: a section of wcf, wlc or wsc
  work_id TEXT,                      -- a member's work (the base's own work too)
  node_id TEXT,                      -- its section
  note TEXT                          -- a short hand-written note on a substantive difference, or NULL
);
CREATE INDEX IF NOT EXISTS harmony_node ON harmony(node_id);
CREATE INDEX IF NOT EXISTS harmony_base ON harmony(base);
-- Sections of Savoy and the 1689 with no WCF counterpart (Savoy's and the 1689's ch. 20, "Of the Gospel").
CREATE TABLE IF NOT EXISTS harmony_added (work_id TEXT, node_id TEXT);
-- How each two members of a row differ (st.index.harmony.diff, spelling ignored), both ways.
CREATE TABLE IF NOT EXISTS harmony_pairs (a TEXT, b TEXT, kind TEXT, similarity REAL);
CREATE INDEX IF NOT EXISTS harmony_pairs_a ON harmony_pairs(a, b);
