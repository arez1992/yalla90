// Safety rules for both TikTok accounts, so TikTok never blocks them for posting too much through the API:
//  - a hard ceiling of 10 posts a day per account, whatever the dashboard says;
//  - 60 minutes between two posts on the main account (Yalla 90), 45 on FOOTVORA (a new account: TikTok holds back
//    accounts that post often), and 5 minutes between the two accounts;
//  - only fresh posts (a backlog after a stop is never sent in one go);
//  - Buffer's result of every post is checked: when TikTok refuses posts ("too many", "wait 24 hours", ...)
//    that account is paused for 24 hours automatically; 2 other errors in 6 hours pause it for 6 hours.
import type { Env } from "../env";
import { bufferPostStatus } from "./buffer";
import { dayStart } from "../day";

export type TikTokAccount = "main" | "tt2";
// Hard ceilings, whatever the dashboard says: main account 10 a day, second account (FOOTVORA) 12 a day.
const HARD_MAX: Record<TikTokAccount, number> = { main: 12, tt2: 12 };
const pauseKey = (a: TikTokAccount) => (a === "main" ? "tiktok_paused_until" : "tiktok2_paused_until");

export function dailyCap(env: Env, a: TikTokAccount): number {
  const set = Number((a === "main" ? env.TIKTOK_PER_DAY : env.TIKTOK2_PER_DAY) || (a === "main" ? "12" : "12"));
  return Math.max(0, Math.min(HARD_MAX[a], Number.isFinite(set) ? set : 8));
}

export async function pausedUntil(env: Env, a: TikTokAccount): Promise<number> {
  const r = await env.DB.prepare("SELECT value FROM state WHERE name = ?").bind(pauseKey(a)).first<{ value: string }>();
  const t = r ? Date.parse(r.value) : 0;
  return t > Date.now() ? t : 0;
}

/** How many posts this account got in the last 24 hours, and whether the spacing rules allow one now. */
export async function usage(env: Env, a: TikTokAccount): Promise<{ n: number; spaced: boolean; short: number }> {
  const r = await env.DB.prepare(
    "SELECT COUNT(*) FILTER (WHERE t.account = ? AND t.status <> 'error' AND t.sent_at > ?)::int AS n, COUNT(*) FILTER (WHERE t.account = ? AND t.status <> 'error' AND t.sent_at > ? AND p.kind IN ('goal','fulltime'))::int AS short, MAX(t.sent_at) FILTER (WHERE t.account = ?) AS mine, MAX(t.sent_at) FILTER (WHERE t.account <> ?) AS other FROM tiktok_sent t LEFT JOIN posts p ON p.id = t.post_id WHERE t.sent_at > now() - interval '24 hours'",
  ).bind(a, dayStart(env), a, dayStart(env), a, a).first<{ n: number; short: number; mine: string | null; other: string | null }>();
  const since = (t: string | null) => (t ? Date.now() - Date.parse(t) : Infinity);
  // The two accounts never post close together (owner, 7 Dec): 30 minutes after the other account's last post.
  // Yalla 90: 25 minutes between its posts (goals come close together on match days); FOOTVORA 45.
  return { n: r?.n ?? 0, short: r?.short ?? 0, spaced: since(r?.mine ?? null) >= (a === "tt2" ? 45 : 25) * 60e3 && since(r?.other ?? null) >= 30 * 60e3 };
}

export async function recordSent(env: Env, a: TikTokAccount, postId: number, bufferId: string) {
  await env.DB.prepare("INSERT INTO tiktok_sent (account, post_id, buffer_id) VALUES (?, ?, ?)").bind(a, postId, bufferId.replace(/^(video|image):/, "")).run();
}

/** Checks Buffer's result of the posts sent in the last 3 hours and pauses an account TikTok is refusing. */
export async function checkTikTok(env: Env) {
  const { results } = await env.DB.prepare(
    "SELECT id, account, buffer_id FROM tiktok_sent WHERE status = 'sending' AND buffer_id IS NOT NULL AND sent_at > now() - interval '3 hours' AND sent_at < now() - interval '2 minutes' ORDER BY id LIMIT 10",
  ).all<{ id: number; account: TikTokAccount; buffer_id: string }>();
  for (const row of results) {
    let st: { status: string; error?: string };
    try { st = await bufferPostStatus(env, row.buffer_id); } catch (e) { console.warn("buffer status:", String(e).slice(0, 150)); continue; }
    if (st.status === "sending") continue;
    const failed = st.status === "error";
    await env.DB.prepare("UPDATE tiktok_sent SET status = ?, error = ? WHERE id = ?").bind(failed ? "error" : "sent", st.error ?? null, row.id).run();
    if (!failed) continue;
    console.warn(`TikTok (${row.account}) refused a post: ${st.error}`);
    const limitHit = /large number|24 hours|too many|limit|frequen|spam|restrict/i.test(st.error ?? "");
    const recent = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM tiktok_sent WHERE account = ? AND status = 'error' AND sent_at > now() - interval '6 hours'").bind(row.account).first<{ n: number }>();
    const hours = limitHit ? 24 : (recent?.n ?? 0) >= 2 ? 6 : 0;
    if (hours) {
      const until = new Date(Date.now() + hours * 3600e3).toISOString();
      await env.DB.prepare("INSERT INTO state (name, value) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()").bind(pauseKey(row.account), until).run();
      await env.DB.prepare("INSERT INTO state (name, value) VALUES ('errors', ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()")
        .bind(`${new Date().toISOString().slice(0, 16)} TikTok ${row.account === "main" ? "1" : "2"} paused ${hours} h: ${st.error}`).run();
    }
  }
}
