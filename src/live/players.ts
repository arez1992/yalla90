// Data for the two long player videos (see graphics/players.ts):
//  - quizRoundsData: 3 well-known players (tier-1 clubs first) from one league's top scorers, each with a photo
//    (1 API-Football request).
//  - compareData: the best tier-1 scorer of two different leagues, with this season's full numbers (4 requests).
// A player is not used again for 60 days (quiz) / 21 days (comparison).
import type { Env } from "../env";
import type { LeaderRow } from "../types";
import { leagues, playerSeason, topScorers } from "../sources/football";
import { clubTier } from "../clubs-rank";
import { playerPhotoCredit } from "../graphics/assets";
import { getState, setState } from "../state";
import type { QuizRoundsData, CompareData } from "../graphics/players";

const CUPS = new Set(["2", "3", "848"]); // Champions League, Europa League, Conference League: no domestic scorers list
const domestic = (env: Env) => leagues(env).filter((l) => !CUPS.has(l));
const dayNo = () => Math.floor(Date.now() / 86400e3);

async function used(env: Env, name: string): Promise<Record<string, string>> {
  try { return JSON.parse((await getState(env, name)) ?? "{}"); } catch { return {}; }
}
const fresh = (u: Record<string, string>, id: string, days: number) => !(u[id] && Date.parse(u[id]) > Date.now() - days * 86400e3);

/** Famous first: tier-1 clubs, then tier 2, then the scorers list order. */
const byFame = (env: Env) => (x: LeaderRow, y: LeaderRow) => clubTier(env, y.team.name) - clubTier(env, x.team.name) || x.rank - y.rank;

export async function quizRoundsData(env: Env, opts: { league?: string; mark?: boolean; shift?: number } = {}): Promise<QuizRoundsData | null> {
  const ls = domestic(env);
  if (!ls.length) return null;
  // Well-known players only (tier-1 clubs), from up to 3 leagues (1 request each), so people can really guess them.
  const n = dayNo() + (opts.shift ?? 0);
  // Today's 3 leagues first, then every other league; if still short, tier-2 clubs too, then players last used
  // 21+ days ago (3 quizzes a day use up the best-known players quickly; a day must never go without its quiz).
  const first = opts.league ? [opts.league] : [0, 1, 2].map((k) => ls[(n + k * 2) % ls.length]);
  const order = [...first, ...(opts.league ? [] : ls)].filter((l, i, all) => all.indexOf(l) === i);
  const u = await used(env, "quiz_used");
  const rounds: QuizRoundsData["rounds"] = [];
  const stages: [number, number][] = [[2, 60], [1, 60], [1, 21]]; // [lowest club tier, days before a player comes back]
  const tables = new Map<string, Awaited<ReturnType<typeof topScorers>>>();
  for (const [tier, days] of stages) {
    for (const league of order) {
      if (rounds.length >= 3) break;
      let sc = tables.get(league);
      if (!sc) { sc = await topScorers(env, league).catch(() => undefined); if (!sc) continue; tables.set(league, sc); }
      const pool = sc.rows.slice(0, 20).filter((r) => r.info?.nationality && clubTier(env, r.team.name) >= tier && fresh(u, r.player.id ?? r.player.name, days)
        && !rounds.some((x) => x.player.id === r.player.id)).sort(byFame(env));
      let fromThis = rounds.filter((x) => x.leagueName === sc!.leagueName).length;
      for (const r of pool) {
        // At most 2 from one league, so the "league" clue helps; only players with a good photo (the photo is the game).
        if (rounds.length >= 3 || fromThis >= 2) break;
        if (!(await playerPhotoCredit(env, r.player, r.team.name).catch(() => undefined))) continue;
        rounds.push({ player: r.player, team: r.team, leagueName: sc.leagueName, info: r.info! });
        fromThis++;
      }
    }
    if (rounds.length >= 3) break;
  }
  if (rounds.length < 3) { console.log(`quiz rounds: only ${rounds.length} well-known players with a photo`); return null; }
  // Easiest last: the most famous player is the final round.
  rounds.reverse();
  if (opts.mark !== false) {
    for (const r of rounds) u[r.player.id ?? r.player.name] = new Date().toISOString();
    await setState(env, "quiz_used", JSON.stringify(u));
  }
  return { rounds };
}

export async function compareData(env: Env, opts: { leagues?: [string, string]; mark?: boolean; shift?: number } = {}): Promise<CompareData | null> {
  const ls = domestic(env);
  if (ls.length < 2) return null;
  const u = await used(env, "compare_used");
  // No pair with photos in today's two leagues: the next pair of leagues (a day never goes without its video).
  for (let k = 0; k < (opts.leagues ? 1 : Math.min(4, ls.length)); k++) {
    const n = dayNo() + (opts.shift ?? 0) + k * 3;
    const r = await comparePair(env, opts.leagues ?? [ls[n % ls.length], ls[(n + 1 + (Math.floor(n / ls.length) % (ls.length - 1))) % ls.length]], u, opts.mark);
    if (r) return r;
  }
  return null;
}

/** Why the last comparison found no pair (for the run log and the dashboard). */
export const compareWhy: string[] = [];

async function comparePair(env: Env, [l1, l2]: [string, string], u: Record<string, string>, mark?: boolean): Promise<CompareData | null> {
  const pick = async (league: string) => {
    const sc = await topScorers(env, league);
    for (const r of sc.rows.slice(0, 15).filter((r) => clubTier(env, r.team.name) > 0 && fresh(u, r.player.id ?? r.player.name, 21)).sort(byFame(env))) {
      if (await playerPhotoCredit(env, r.player, r.team.name).catch(() => undefined)) return r;
    }
    return null;
  };
  const [x, y] = [await pick(l1), await pick(l2)];
  if (!x?.player.id || !y?.player.id) { compareWhy.push(`${l1}/${l2}: no player with a photo (${x?.player.name ?? "-"} / ${y?.player.name ?? "-"})`); return null; }
  const [a, b] = [await playerSeason(env, x.player.id), await playerSeason(env, y.player.id)];
  if (!a || !b) { compareWhy.push(`${l1}/${l2}: no season numbers (${x.player.name} / ${y.player.name})`); return null; }
  // Same photo key as the scorers list (player id), so the photo found above is used.
  a.player = { ...x.player, ...a.player }; b.player = { ...y.player, ...b.player };
  if (mark !== false) {
    u[x.player.id] = u[y.player.id] = new Date().toISOString();
    await setState(env, "compare_used", JSON.stringify(u));
  }
  return { a, b };
}
