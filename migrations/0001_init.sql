-- Postgres (Neon). Created automatically on every run (IF NOT EXISTS).
-- Posts: one row per generated post. status: queued -> rendering -> ready -> published | failed | stopped
CREATE TABLE IF NOT EXISTS posts (
  id SERIAL PRIMARY KEY,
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
  publish_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  results TEXT,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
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
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Events already turned into posts.
CREATE TABLE IF NOT EXISTS seen_events (
  id TEXT PRIMARY KEY,
  match_id TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Image library: logos and player photos (bytes stored in "files").
CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  r2_key TEXT,
  width INTEGER,
  height INTEGER,
  source TEXT,
  credit TEXT,
  checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- News items already seen.
CREATE TABLE IF NOT EXISTS seen_news (
  id TEXT PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Stored files (images).
CREATE TABLE IF NOT EXISTS files (
  key TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  data BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- When each scheduled job last ran, and the pause switch.
CREATE TABLE IF NOT EXISTS state (
  name TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Design templates made in the admin dashboard. kinds: "all" or a comma list (goal,fulltime,fixtures,standings,scorers,assists,news).
CREATE TABLE IF NOT EXISTS templates (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  kinds TEXT NOT NULL DEFAULT 'all',
  theme TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- A post can be re-made with a chosen template.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS template_id INTEGER;
ALTER TABLE posts ADD COLUMN IF NOT EXISTS video_key TEXT;

-- Style learning: captions the owner edited or approved in the dashboard (good examples for the AI).
CREATE TABLE IF NOT EXISTS style_examples (
  id SERIAL PRIMARY KEY,
  kind TEXT NOT NULL,
  ku TEXT, ar TEXT, en TEXT, hashtags TEXT,
  source TEXT NOT NULL DEFAULT 'approved',
  post_id INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- How the page writes names (players, clubs, words) in Kurdish and Arabic.
CREATE TABLE IF NOT EXISTS glossary (
  id SERIAL PRIMARY KEY,
  en TEXT NOT NULL UNIQUE,
  ku TEXT, ar TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Analytics: daily follower counts per platform, and per-post views/likes/comments/shares (JSON in posts.metrics).
CREATE TABLE IF NOT EXISTS account_stats (day text NOT NULL, platform text NOT NULL, followers integer, media integer, updated_at timestamptz DEFAULT now(), PRIMARY KEY (day, platform));
ALTER TABLE posts ADD COLUMN IF NOT EXISTS metrics text, ADD COLUMN IF NOT EXISTS metrics_at timestamptz;

-- Every post sent to a TikTok account (main / tt2): daily limits, spacing, and Buffer's send result.
CREATE TABLE IF NOT EXISTS tiktok_sent (id SERIAL PRIMARY KEY, account TEXT NOT NULL, post_id INTEGER, buffer_id TEXT, status TEXT NOT NULL DEFAULT 'sending', error TEXT, sent_at TIMESTAMPTZ NOT NULL DEFAULT now());
