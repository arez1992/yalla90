// Match previews, a few hours before the biggest matches of the day: form, last meetings, win chances,
// and "who wins? comment below". 1 API-Football request per preview.
import type { Env } from "../env";
import type { Match } from "../types";
import { prediction } from "../sources/football";
import { accountFits } from "../sources/clubs";
import { enqueue } from "../queue";
import { apiFootballId } from "./lineups";

const before = (env: Env) => Math.min(360, Math.max(60, Number(env.PREVIEW_BEFORE) || 180)) * 60e3;

export async function previewJob(env: Env) {
  const now = Date.now();
  const max = Math.max(0, Number(env.PREVIEWS_PER_DAY || "4"));
  const done = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE kind = 'preview' AND created_at > now() - interval '20 hours'").first<{ n: number }>();
  let left = max - (done?.n ?? 0);
  if (left <= 0) return;
  const { results } = await env.DB.prepare(
    "SELECT m.id, m.json FROM matches m WHERE m.status = 'scheduled' AND m.kickoff > ? AND m.kickoff <= ? AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.key = 'preview:' || m.id)",
  ).bind(new Date(now + 30 * 60e3).toISOString(), new Date(now + before(env)).toISOString()).all<{ id: string; json: string }>();
  if (!results.length) return;
  // Biggest first: matches of the clubs we follow (club accounts), then by league order.
  const clubs = env.CLUB_ACCOUNTS.split(",").map((s) => s.trim()).filter(Boolean);
  const leagueOrder = env.LEAGUES.split(",").map((s) => s.trim());
  const rank = (m: Match) => [m.home.name, m.away.name].filter((t) => clubs.some((c) => accountFits(c, t))).length * 100 - Math.max(0, leagueOrder.indexOf(m.league));
  const ms = results.map((r) => JSON.parse(r.json) as Match).sort((a, b) => rank(b) - rank(a));
  for (const m of ms) {
    if (left <= 0) break;
    const fid = await apiFootballId(env, m);
    if (!fid) continue;
    const p = await prediction(env, fid);
    if (!p) continue;
    left--;
    await enqueue(env, "preview", `preview:${m.id}`, { match: m, prediction: p },
      `Match preview: ${m.home.name} vs ${m.away.name} (${m.leagueName}), kick-off ${m.kickoff}.\n`
      + `Form (last 5, oldest first): ${m.home.name} ${p.form.home || "?"}, ${m.away.name} ${p.form.away || "?"}.\n`
      + `Last meetings: ${p.h2h.map((h) => `${h.date} ${h.home} ${h.homeGoals}-${h.awayGoals} ${h.away}`).join("; ") || "none"}.\n`
      + (p.season ? `This season in ${m.leagueName}: ${m.home.name} P${p.season.home.played} W${p.season.home.wins} D${p.season.home.draws} L${p.season.home.losses}, goals ${p.season.home.scored}-${p.season.home.conceded}, clean sheets ${p.season.home.cleanSheets}; ${m.away.name} P${p.season.away.played} W${p.season.away.wins} D${p.season.away.draws} L${p.season.away.losses}, goals ${p.season.away.scored}-${p.season.away.conceded}, clean sheets ${p.season.away.cleanSheets}.\n` : "")
      + `Ask people in the caption to comment their score prediction.`);
  }
}
