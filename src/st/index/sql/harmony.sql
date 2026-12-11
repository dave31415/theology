-- The confession harmony, from data/harmony.yaml (st.index.harmony).
-- One group per section of the Westminster Confession (or question of a catechism): the section
-- and each corresponding section of the 1647 text, Savoy and the 1689. A section with no
-- Westminster counterpart is a group alone.
CREATE TABLE IF NOT EXISTS harmony (
    grp  INTEGER NOT NULL,
    work TEXT NOT NULL,          -- wcf, wcf1647, savoy, lbcf, wlc, wlc1647, wsc, wsc1647
    node TEXT NOT NULL UNIQUE
);
CREATE INDEX IF NOT EXISTS harmony_grp ON harmony(grp);
-- Short, hand-written notes on a chapter's substantive differences, by chapter of the Confession
-- and the text they are about.
CREATE TABLE IF NOT EXISTS harmony_notes (family TEXT, chapter INTEGER, work TEXT, note TEXT);
-- Spellings that differ between the editions, compared as one ('unexcusable' -> 'inexcusable').
CREATE TABLE IF NOT EXISTS harmony_spelling (variant TEXT PRIMARY KEY, form TEXT);
