// "Player of the match": the best-rated players of the day's biggest finished matches (API-Football ratings),
// about 20 minutes after full time when the ratings are final. 1 API-Football request per post.
import type { Env } from "../env";
import type { Match } from "../types";
import { matchPlayers } from "../sources/football";
import { accountFits } from "../sources/clubs";
import { enqueue } from "../queue";
import { apiFootballId } from "./lineups";

export async function potmJob(env: Env) {
  const max = Math.max(0, Number(env.POTM_PER_DAY || "4"));
  const done = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE kind = 'potm' AND created_at > now() - interval '20 hours'").first<{ n: number }>();
  let left = max - (done?.n ?? 0);
  if (left <= 0) return;
  const { results } = await env.DB.prepare(
    "SELECT m.id, m.json, m.home_goals, m.away_goals FROM matches m WHERE m.status = 'finished' AND m.kickoff > ? AND m.updated_at < now() - interval '20 minutes' AND m.updated_at > now() - interval '4 hours' AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.key = 'potm:' || m.id)",
  ).bind(new Date(Date.now() - 8 * 3600e3).toISOString()).all<{ id: string; json: string; home_goals: number; away_goals: number }>();
  if (!results.length) return;
  const clubs = env.CLUB_ACCOUNTS.split(",").map((s) => s.trim()).filter(Boolean);
  const leagueOrder = env.LEAGUES.split(",").map((s) => s.trim());
  const rank = (m: Match) => [m.home.name, m.away.name].filter((t) => clubs.some((c) => accountFits(c, t))).length * 100 - Math.max(0, leagueOrder.indexOf(m.league));
  const ms = results.map((r) => ({ ...(JSON.parse(r.json) as Match), id: r.id, homeGoals: r.home_goals, awayGoals: r.away_goals })).sort((a, b) => rank(b) - rank(a));
  for (const m of ms) {
    if (left <= 0) break;
    const fid = await apiFootballId(env, m);
    if (!fid) continue;
    const players = (await matchPlayers(env, fid)).filter((p) => p.minutes >= 30).slice(0, 3);
    if (players.length < 3) continue; // ratings not out yet: try again next time
    left--;
    const line = (p: (typeof players)[number]) => `${p.player.name} (${p.team.name}) rating ${p.rating.toFixed(1)}: ${p.goals} goals, ${p.assists} assists, ${p.shots} shots on target, ${p.keyPasses} key passes, ${p.dribbles} dribbles, ${p.tackles} tackles${p.saves ? `, ${p.saves} saves` : ""}`;
    await enqueue(env, "potm", `potm:${m.id}`, { match: m, players },
      `Player of the match (API-Football ratings), ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name} (${m.leagueName}):\n`
      + players.map((p, i) => `${i + 1}. ${line(p)}`).join("\n") + `\nAsk people if they agree in the comments.`);
  }
}
