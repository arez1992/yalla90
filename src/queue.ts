import type { Env } from "./env";
import type { PostKind } from "./types";

/** Adds a post to the queue once. The key makes it idempotent (same goal never posted twice). */
export async function enqueue(env: Env, kind: PostKind, key: string, data: unknown, context: string, publishAt?: Date) {
  await env.DB.prepare(
    "INSERT INTO posts (key, kind, data, context, publish_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT (key) DO NOTHING",
  ).bind(key, kind, JSON.stringify(data), context, (publishAt ?? new Date()).toISOString()).run();
}
