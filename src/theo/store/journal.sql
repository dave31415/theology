-- data/journal.db: readers' journals (theo.journal). Kept apart from app.db, which is copied to
-- development machines (deploy/copy-data.sh). text is the reader's own words: never logged, shown
-- to anyone else or put in a prompt.
CREATE TABLE IF NOT EXISTS entries (
  user_id INTEGER NOT NULL,
  id TEXT NOT NULL,                     -- random, made by the browser, so a save sent twice isn't two entries
  passages TEXT NOT NULL DEFAULT '[]',  -- JSON: [{book, chapter, first, last}]; first and last null: the whole chapter
  text TEXT NOT NULL,
  created TEXT NOT NULL, updated TEXT NOT NULL,
  revision INTEGER NOT NULL,            -- counts saves, so that an older copy can't overwrite a newer one
  PRIMARY KEY (user_id, id)
);
-- A reader's own template for entries; no row: the standard questions (web/src/journal.ts).
CREATE TABLE IF NOT EXISTS templates (user_id INTEGER PRIMARY KEY, text TEXT NOT NULL);
