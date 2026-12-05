// Pre-match poll (image only): "Your prediction?" for the biggest matches, POLL_BEFORE minutes before kick-off
// (default 300, so it comes out before the preview video). Fans vote with a reaction (Facebook) or comment 1 / X / 2
// and their exact score. No API-Football request: only our own match data.
import type { Env } from "../env";
import type { Match } from "../types";
import { matchRank, worthPosting } from "../clubs-rank";
import { enqueue } from "../queue";

const before = (env: Env) => Math.min(720, Math.max(120, Number(env.POLL_BEFORE) || 300)) * 60e3;

export async function pollJob(env: Env) {
  const now = Date.now();
  const max = Math.max(0, Number(env.POLLS_PER_DAY || "4"));
  const done = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE kind = 'poll' AND status <> 'stopped' AND created_at > now() - interval '20 hours'").first<{ n: number }>();
  let left = max - (done?.n ?? 0);
  if (left <= 0) return;
  const { results } = await env.DB.prepare(
    "SELECT m.id, m.json FROM matches m WHERE m.status = 'scheduled' AND m.kickoff > ? AND m.kickoff <= ? AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.key = 'poll:' || m.id)",
  ).bind(new Date(now + 90 * 60e3).toISOString(), new Date(now + before(env)).toISOString()).all<{ id: string; json: string }>();
  const ms = results.map((r) => JSON.parse(r.json) as Match).filter((m) => worthPosting(env, "poll", { match: m }))
    .sort((a, b) => matchRank(env, b) - matchRank(env, a));
  for (const m of ms.slice(0, left)) {
    await enqueue(env, "poll", `poll:${m.id}`, { match: m },
      `Pre-match poll: ${m.home.name} vs ${m.away.name} (${m.leagueName}${m.round ? `, ${m.round}` : ""}), kick-off ${m.kickoff}.\n`
      + `The image asks fans to vote: like (👍) or comment 1 = ${m.home.name} win, love (❤️) or X = draw, wow (😮) or 2 = ${m.away.name} win, and to comment their exact score.\n`
      + `Write the caption as this question to the fans, with the same three vote options. Do not predict the result yourself.`);
  }
}
