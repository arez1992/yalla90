-- Posts: one row per generated post. status: queued -> rendering -> ready -> published | failed | stopped
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  data TEXT NOT NULL,
  context TEXT NOT NULL,
  image_key TEXT,
  caption_ku TEXT,
  caption_ar TEXT,
  caption_en TEXT,
  hashtags TEXT,
  quality_note TEXT,
  publish_at TEXT NOT NULL DEFAULT (datetime('now')),
  results TEXT,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS posts_status ON posts(status, publish_at);

-- Last known state of each match, so the live watcher only reacts to changes.
CREATE TABLE IF NOT EXISTS matches (
  id TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  home_goals INTEGER NOT NULL DEFAULT 0,
  away_goals INTEGER NOT NULL DEFAULT 0,
  kickoff TEXT NOT NULL,
  json TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Events already turned into posts.
CREATE TABLE IF NOT EXISTS seen_events (
  id TEXT PRIMARY KEY,
  match_id TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Image library: logos and player photos cached in R2.
CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY,           -- e.g. team:<id> or player:<name>
  kind TEXT NOT NULL,            -- logo | player
  r2_key TEXT,                   -- null = looked up, nothing good enough found
  width INTEGER,
  height INTEGER,
  source TEXT,
  credit TEXT,
  checked_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- News items already seen.
CREATE TABLE IF NOT EXISTS seen_news (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
