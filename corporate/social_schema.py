"""Additive social workflow migration. All existing corporate tables are retained."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS social_accounts(
 platform TEXT PRIMARY KEY, credential TEXT, account TEXT, organization TEXT,
 name TEXT, mode TEXT NOT NULL DEFAULT 'disabled', checks TEXT, checked TEXT,
 categories TEXT NOT NULL DEFAULT '[]', policy TEXT);
CREATE TABLE IF NOT EXISTS social_events(
 id TEXT PRIMARY KEY, category TEXT NOT NULL, evidence TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS social_posts(
 id TEXT PRIMARY KEY, event TEXT NOT NULL REFERENCES social_events(id),
 platform TEXT NOT NULL REFERENCES social_accounts(platform),
 language TEXT NOT NULL, campaign TEXT NOT NULL, caption TEXT NOT NULL,
 hashtags TEXT NOT NULL, media TEXT, fingerprint TEXT NOT NULL,
 due TEXT NOT NULL, state TEXT NOT NULL, approval TEXT, task TEXT REFERENCES tasks(id),
 provider_id TEXT, attempts INTEGER NOT NULL DEFAULT 0, retry_at TEXT, error TEXT,
 created TEXT NOT NULL, updated TEXT NOT NULL, UNIQUE(event,platform));
CREATE INDEX IF NOT EXISTS social_post_queue ON social_posts(state,due);
CREATE TABLE IF NOT EXISTS social_moves(
 id INTEGER PRIMARY KEY, post TEXT NOT NULL REFERENCES social_posts(id),
 previous_role TEXT REFERENCES roles(id), next_role TEXT REFERENCES roles(id),
 stage TEXT NOT NULL, task TEXT REFERENCES tasks(id), stamp TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS social_metrics(
 id INTEGER PRIMARY KEY, platform TEXT NOT NULL REFERENCES social_accounts(platform),
 post TEXT REFERENCES social_posts(id), measured TEXT NOT NULL, status TEXT NOT NULL,
 metrics TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS social_metrics_filter ON social_metrics(platform,post,measured);
INSERT OR IGNORE INTO social_accounts(platform) VALUES ('facebook'),('instagram'),('buffer');
PRAGMA user_version=2;
"""
