// After a big match ends: the 65-second "match breakdown" video (graphics/breakdown.ts) for the accounts that take it
// on the dashboard (Accounts): Yalla 90 (TikTok, Instagram reel, Facebook) and FOOTVORA (its own design).
import type { Env } from "../env";
import type { Match, MatchEvent } from "../types";
import { enqueue } from "../queue";
import { matchRank } from "../clubs-rank";
import { takes } from "../plan";
import { dayStart } from "../day";
import { pausedUntil } from "../publish/tiktok-guard";
import { getState } from "../state";

export async function queueBreakdown(env: Env, m: Match, goals: MatchEvent[]) {
  if (!goals.some((g) => g.type !== "red_card")) return;
  // State "breakdown_all_days": local dates (YYYY-MM-DD, comma-separated) when every finished match gets a breakdown,
  // big or not (owner, 7 Dec: "tonight has no big match, but post them anyway").
  // By the match's kick-off day, so a match that ends after local midnight still counts (7 Dec: two were missed).
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE || "Asia/Baghdad" }).format(new Date(m.kickoff || Date.now()));
  const allToday = String((await getState(env, "breakdown_all_days").catch(() => null)) ?? "").split(",").map((x) => x.trim()).includes(today);
  const big = allToday || matchRank(env, m) >= 20;
  const count = async (like: string) => Number((await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE key LIKE ? AND created_at > ?").bind(like, dayStart(env)).first<{ n: number }>())?.n ?? 0);
  const context = `MATCH BREAKDOWN (65-second animated video of every goal): ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name} (${m.leagueName}). `
    + `Goals: ${goals.filter((g) => g.type !== "red_card").map((g) => `${g.minute}' ${g.player?.name}`).join(", ")}. Ask fans who the man of the match was.`
    + `\n(Image check: the image is only the cover of a long video with the match numbers. Do not reject it for things that are not on it.)`;
  const data = { match: { ...m }, goals };
  // Yalla 90: at most BREAKDOWN_PER_DAY a day (default 2), 15 minutes after the full-time post.
  let yalla = false;
  if (big && (["instagram", "facebook", "tiktok"] as const).some((a) => takes(env, a, "breakdown")) && (await count("breakdown:%")) < Math.max(Number(env.BREAKDOWN_PER_DAY) || 2, allToday ? 6 : 0)) {
    yalla = true;
    await enqueue(env, "breakdown", `breakdown:${m.id}`, data, context, new Date(Date.now() + 15 * 60e3));
  }
  // One-off FOOTVORA nights (state "tt2_breakdown_extra" = "YYYY-MM-DD|league id|how many|match ids (optional, only these)", owner 8 Dec: "3 Champions
  // League results on FOOTVORA tonight"): those matches go to FOOTVORA even while it is paused or the match is not big.
  const [xDay, xLeague, xMax, xIds] = String((await getState(env, "tt2_breakdown_extra").catch(() => null)) ?? "").split("|");
  // Never the same match as Yalla 90's TikTok (owner, 7 Dec).
  if (xDay === today && String(m.league) === xLeague && (!xIds || xIds.split(",").includes(String(m.id))) && !(yalla && takes(env, "tiktok", "breakdown"))) {
    const n = Number((await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE key LIKE 'tt2:breakdown:%' AND data LIKE '%\"tt2Extra\":true%' AND created_at > now() - interval '14 hours'").first<{ n: number }>())?.n ?? 0);
    if (n < (Number(xMax) || 3)) return enqueue(env, "breakdown", `tt2:breakdown:${m.id}`, { ...data, tt2Extra: true }, context + "\n(Second TikTok account: write a fresh caption.)", new Date(Date.now() + 45 * 60e3));
  }
  if (!big) return;
  // FOOTVORA: one a day (its fixed daily videos keep their places), not while it is paused, and never the same match
  // as Yalla 90's TikTok (owner, 7 Dec: the two accounts must not post the same thing close together).
  if (!(yalla && takes(env, "tiktok", "breakdown")) && takes(env, "tiktok2", "breakdown") && !(await pausedUntil(env, "tt2")) && (await count("tt2:breakdown:%")) < 1) {
    await enqueue(env, "breakdown", `tt2:breakdown:${m.id}`, data, context + "\n(Second TikTok account: write a fresh caption.)", new Date(Date.now() + 45 * 60e3));
  }
}
