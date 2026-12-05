import type { Env } from "./env";
import type { PostKind } from "./types";
import { worthPosting } from "./clubs-rank";

/** Adds a post to the queue once. The key makes it idempotent (same goal never posted twice).
 * Goals, lineups and full time of small matches are kept as 'stopped' (the daily roundup still uses them,
 * and the dashboard can post one by hand with "retry"). */
export async function enqueue(env: Env, kind: PostKind, key: string, data: unknown, context: string, publishAt?: Date) {
  const worth = worthPosting(env, kind, data);
  if (!worth) console.log(`${kind} ${key}: small match, kept but not posted`);
  await env.DB.prepare(
    "INSERT INTO posts (key, kind, data, context, publish_at, status, error) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (key) DO NOTHING",
  ).bind(key, kind, JSON.stringify(data), context, (publishAt ?? new Date()).toISOString(), worth ? "queued" : "stopped", worth ? null : "small match (club ranking)").run();
}
