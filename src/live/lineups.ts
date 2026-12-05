// Starting lineups, posted about an hour before kick-off (API-Football publishes them when the clubs announce them).
import type { Env } from "../env";
import type { Match } from "../types";
import { fixturesOn, lineups } from "../sources/football";
import { getState, setState } from "../state";
import { enqueue } from "../queue";
import { worthPosting } from "../clubs-rank";
import { nameScore } from "./watcher";

// Per match, while the lineup is not out yet (1 API-Football request each). Both set in the dashboard's schedule.
const tryEvery = (env: Env) => Math.max(3, Number(env.LINEUPS_EVERY) || 8) * 60e3;
const before = (env: Env) => Math.min(120, Math.max(20, Number(env.LINEUPS_BEFORE) || 60)) * 60e3;

/** Matches that kick off within the next 70 minutes and have no lineup post yet. */
export async function matchesNeedingLineups(env: Env): Promise<{ id: string; json: string }[]> {
  const now = Date.now();
  const { results } = await env.DB.prepare(
    "SELECT m.id, m.json FROM matches m WHERE m.status = 'scheduled' AND m.kickoff > ? AND m.kickoff <= ? AND NOT EXISTS (SELECT 1 FROM posts p WHERE p.key = 'lineups:' || m.id)",
  ).bind(new Date(now + 5 * 60e3).toISOString(), new Date(now + before(env) + 5 * 60e3).toISOString()).all<{ id: string; json: string }>();
  return results;
}

export async function lineupsJob(env: Env) {
  const due = await matchesNeedingLineups(env);
  if (!due.length) return;
  const tries: Record<string, number> = JSON.parse((await getState(env, "lineup_tries")) ?? "{}");
  for (const row of due) {
    if (Date.now() - (tries[row.id] ?? 0) < tryEvery(env)) continue;
    tries[row.id] = Date.now();
    const m = JSON.parse(row.json) as Match;
    if (!worthPosting(env, "lineups", { match: m })) continue; // small match: no API calls spent on it
    const fixture = await apiFootballId(env, m);
    if (!fixture) continue;
    const ls = await lineups(env, fixture);
    if (ls.length < 2 || ls.some((l) => l.players.length < 11)) continue; // not out yet
    // Our own team names (and crests) for the two sides, in home/away order.
    const [home, away] = nameScore(ls[0].team.name, m.home.name) >= nameScore(ls[1].team.name, m.home.name) ? [ls[0], ls[1]] : [ls[1], ls[0]];
    const ctx = `Starting lineups, ${m.home.name} vs ${m.away.name} (${m.leagueName}), kick-off ${m.kickoff}.\n`
      + [home, away].map((l) => `${l.team.name} (${l.formation ?? ""}): ${l.players.map((p) => p.name).join(", ")}. Coach: ${l.coach ?? "?"}`).join("\n");
    await enqueue(env, "lineups", `lineups:${m.id}`, { match: m, lineups: [home, away] }, ctx);
  }
  // Keep the list small.
  for (const k of Object.keys(tries)) if (Date.now() - tries[k] > 3 * 3600e3) delete tries[k];
  await setState(env, "lineup_tries", JSON.stringify(tries));
}

/** API-Football id of a match (today's matches may come from SportAPI: then matched by names and time, 1 request a day). */
export async function apiFootballId(env: Env, m: Match): Promise<string | null> {
  if (!m.id.startsWith("s:")) return m.id;
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE }).format(new Date(m.kickoff));
  let list: { id: string; h: string; a: string; k: string }[];
  const cached = await getState(env, `af_day`);
  if (cached?.startsWith(day + "|")) list = JSON.parse(cached.slice(day.length + 1));
  else {
    list = (await fixturesOn(env, day)).map((x) => ({ id: x.id, h: x.home.name, a: x.away.name, k: x.kickoff }));
    await setState(env, "af_day", `${day}|${JSON.stringify(list)}`);
  }
  const t = Date.parse(m.kickoff);
  let best: string | null = null, score = 0;
  for (const x of list) {
    if (Math.abs(Date.parse(x.k) - t) > 30 * 60e3) continue;
    const s = nameScore(x.h, m.home.name) + nameScore(x.a, m.away.name);
    if (s > score) { best = x.id; score = s; }
  }
  return best;
}
