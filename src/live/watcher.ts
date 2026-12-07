// Live watcher: while a match is on, compares the score with the last known state.
// New goal -> goal post. Match finished -> full-time post.
// Source: API-Football. When its daily limit is used up, the official club Instagram accounts (see fallback.ts).
// Today's matches come from SportAPI (rows with id "s:<id>"); API-Football rows are linked to them,
// so a goal or result is never posted twice, whichever source saw it first.
import type { Env } from "../env";
import { getState, setState } from "../state";
import type { Match, MatchEvent } from "../types";
import { liveMatches, matchById, matchEvents, QuotaError, quotaUsedUp, requestsLeft } from "../sources/football";
import { enqueue } from "../queue";
import { queueBreakdown } from "./breakdown";
import { clubFallback } from "./fallback";

const iso = (msFromNow: number) => new Date(Date.now() + msFromNow).toISOString();

/** Matches in their window (15 min before kick-off to 2.5 h after), or marked live in the last 4 hours. */
export async function activeMatchCount(env: Env) {
  const r = await env.DB.prepare(
    "SELECT COUNT(*)::int AS n FROM matches WHERE (status NOT IN ('finished','postponed') AND kickoff <= ? AND kickoff >= ?) OR (status IN ('live','halftime') AND kickoff >= ?)",
  ).bind(iso(15 * 60e3), iso(-150 * 60e3), iso(-240 * 60e3)).first<{ n: number }>();
  return r?.n ?? 0;
}

/**
 * Minutes until the next live check: spreads API-Football's daily requests over the matches still to come,
 * never faster than LIVE_POLL_MINUTES, never slower than 15.
 */
export async function liveInterval(env: Env): Promise<number> {
  const min = Math.max(1, Number(env.LIVE_POLL_MINUTES) || 3);
  if (await quotaUsedUp(env)) return Math.max(min, 5); // club accounts: gentle on Instagram's limits
  const left = (await requestsLeft(env)) ?? 100;
  const last = await env.DB.prepare("SELECT MAX(kickoff) AS k FROM matches WHERE id LIKE 's:%' AND status NOT IN ('finished','postponed') AND kickoff >= ?")
    .bind(iso(-150 * 60e3)).first<{ k: string | null }>();
  const windowMin = last?.k ? Math.max(30, (Date.parse(last.k) + 125 * 60e3 - Date.now()) / 60e3) : 120;
  const perPoll = 1.3; // one live call, plus an events call now and then
  const usable = Math.max(1, left - 5); // keep a few for full-time checks
  return Math.min(15, Math.max(min, Math.ceil((windowMin * perPoll) / usable)));
}

export async function watchLive(env: Env) {
  if (!(await activeMatchCount(env))) return;
  if (await quotaUsedUp(env)) return clubFallback(env);
  // Official club accounts first (dashboard: goal source). API-Football every other check, for goals the clubs
  // did not post, scorer details and full time; the score guard stops the same goal being posted twice.
  if ((env.GOAL_SOURCE ?? "clubs") === "clubs") {
    const turn = (Number(await getState(env, "af_turn")) || 0) + 1;
    await setState(env, "af_turn", String(turn));
    // Paid plan (plenty of requests): API-Football every check, club accounts every other check
    // (keeps Instagram's hourly limit safe). Free plan: clubs every check, API-Football every other.
    const plenty = ((await requestsLeft(env)) ?? 0) > 1000;
    // With plenty of API-Football requests the club accounts are not needed for goals (they cost Meta calls that
    // publishing needs): only every 4th check. Free plan: every check.
    if (!plenty || turn % 4 === 0) await clubFallback(env).catch((e) => console.warn("club accounts failed:", String(e)));
    if (!plenty && turn % 2 === 1) return;
  }
  try {
    await watchApiFootball(env);
  } catch (e) {
    if (e instanceof QuotaError) return clubFallback(env);
    throw e;
  }
}

async function watchApiFootball(env: Env) {
  const live = await liveMatches(env);
  // A match that was live before but is no longer in the live list has probably finished: fetch it once.
  const { results: wasLive } = await env.DB.prepare("SELECT id FROM matches WHERE status IN ('live','halftime') AND id NOT LIKE 's:%'").all<{ id: string }>();
  for (const row of wasLive) {
    if (!live.some((m) => m.id === row.id)) {
      const m = await matchById(env, row.id);
      if (m) live.push(m);
    }
  }
  for (const m of live) {
    const prev = await env.DB.prepare("SELECT status, home_goals, away_goals FROM matches WHERE id = ?").bind(m.id)
      .first<{ status: string; home_goals: number; away_goals: number }>();
    const scoreChanged = !prev || prev.home_goals !== m.homeGoals || prev.away_goals !== m.awayGoals;
    const justFinished = m.status === "finished" && prev?.status !== "finished";
    const linked = await linkedRow(env, m);
    let stored = { home: m.homeGoals, away: m.awayGoals };

    if (scoreChanged || justFinished) {
      const events = await matchEvents(env, m);
      const goals = events.filter(isGoal).sort((a, b) => a.minute - b.minute);
      // Events can lag behind the score: keep the old score so the next check looks again.
      if (goals.length < m.homeGoals + m.awayGoals && prev) stored = { home: prev.home_goals, away: prev.away_goals };
      // Goals already posted from the club accounts (they raise the stored score first).
      const already = linked ? linked.home_goals + linked.away_goals : prev ? prev.home_goals + prev.away_goals : 0;
      if (scoreChanged) await postNewGoals(env, m, goals, already);
      if (justFinished && linked?.status !== "finished") {
        await enqueue(env, "fulltime", `fulltime:${linked?.id ?? m.id}`, { match: m, goals }, describeFulltime(m, goals));
        await queueBreakdown(env, m, goals).catch((e) => console.warn("match breakdown:", String(e).slice(0, 200)));
      }
      if (justFinished && goals.length < m.homeGoals + m.awayGoals) stored = { home: m.homeGoals, away: m.awayGoals };
    }
    const clean = { ...m, rawEvents: undefined };
    await saveMatch(env, m.id, m.status, stored.home, stored.away, m.kickoff, JSON.stringify(clean));
    if (linked) {
      await env.DB.prepare("UPDATE matches SET status = ?, home_goals = GREATEST(home_goals, ?), away_goals = GREATEST(away_goals, ?), updated_at = now() WHERE id = ?")
        .bind(m.status, stored.home, stored.away, linked.id).run();
    }
  }
}

export async function saveMatch(env: Env, id: string, status: string, home: number, away: number, kickoff: string, json: string) {
  await env.DB.prepare("INSERT INTO matches (id, status, home_goals, away_goals, kickoff, json) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status, home_goals = EXCLUDED.home_goals, away_goals = EXCLUDED.away_goals, kickoff = EXCLUDED.kickoff, json = EXCLUDED.json, updated_at = now()")
    .bind(id, status, home, away, kickoff, json).run();
}

// ---- linking API-Football matches to today's SportAPI matches ----
interface Row { id: string; status: string; home_goals: number; away_goals: number; json: string }

const norm = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
  .replace(/\b(fc|cf|afc|ac|as|sc|ssc|club|de|del|the|calcio|1\.)\b/g, " ").split(/[^a-z0-9]+/).filter((w) => w.length >= 3);
const close = (a: string, b: string) => a === b || (a.length >= 5 && b.length >= 5 && a.slice(0, 5) === b.slice(0, 5));
/** How many name words two team names share ("Wolves" ~ "Wolverhampton", "Inter" ~ "Inter Milan"). */
export const nameScore = (a: string, b: string) => { const x = norm(a), y = norm(b); return x.filter((w) => y.some((v) => close(w, v))).length; };

async function linkedRow(env: Env, m: Match): Promise<Row | null> {
  const t = Date.parse(m.kickoff);
  const { results } = await env.DB.prepare("SELECT id, status, home_goals, away_goals, json FROM matches WHERE id LIKE 's:%' AND kickoff >= ? AND kickoff <= ?")
    .bind(new Date(t - 20 * 60e3).toISOString(), new Date(t + 20 * 60e3).toISOString()).all<Row>();
  // Best match by shared name words on both sides (so Manchester City is not taken for Manchester United).
  let best: Row | null = null, bestScore = 0;
  for (const r of results) {
    const s = JSON.parse(r.json) as Match;
    const score = nameScore(s.home.name, m.home.name) + nameScore(s.away.name, m.away.name);
    if (score > bestScore) { best = r; bestScore = score; }
  }
  return best;
}

const isGoal = (e: MatchEvent) => e.type === "goal" || e.type === "penalty" || e.type === "own_goal";

/**
 * The score right after each goal (so a late check that finds several goals posts 0-1 then 0-2, not 0-2 twice).
 * Own goals: API-Football's team field may name either side, so use whichever reading adds up to the real score.
 */
export function runningScores(m: Match, goals: MatchEvent[]): { home: number; away: number }[] {
  const run = (flipOwn: boolean) => {
    let home = 0, away = 0;
    return goals.map((g) => {
      const side = g.type === "own_goal" && flipOwn ? (g.team === "home" ? "away" : "home") : g.team;
      if (side === "home") home++; else away++;
      return { home, away };
    });
  };
  const a = run(false), b = run(true);
  const fits = (r: { home: number; away: number }[]) => r.length > 0 && r[r.length - 1].home === m.homeGoals && r[r.length - 1].away === m.awayGoals;
  return fits(a) || !fits(b) ? a : b;
}

async function postNewGoals(env: Env, m: Match, all: MatchEvent[], from: number) {
  const scores = runningScores(m, all);
  for (const [i, g] of all.entries()) {
    if (i < from) continue;
    // Score after this goal (falls back to the current score if events and score disagree).
    const sc = scores[i] && scores[i].home <= m.homeGoals && scores[i].away <= m.awayGoals ? scores[i] : { home: m.homeGoals, away: m.awayGoals };
    const at: Match = { ...m, homeGoals: sc.home, awayGoals: sc.away, rawEvents: undefined };
    const seen = await env.DB.prepare("SELECT 1 FROM seen_events WHERE id = ?").bind(g.id).first();
    if (seen) continue;
    await env.DB.prepare("INSERT INTO seen_events (id, match_id) VALUES (?, ?) ON CONFLICT (id) DO NOTHING").bind(g.id, m.id).run();
    const ctx = `${g.type === "own_goal" ? "Own goal" : g.type === "penalty" ? "Penalty goal" : "Goal"} by ${g.player.name} (${g.type === "own_goal" ? `own goal, counts for ${g.team === "home" ? m.home.name : m.away.name}` : g.team === "home" ? m.home.name : m.away.name}) in minute ${g.minute}.`
      + (g.assist ? ` Assist: ${g.assist.name}.` : "")
      + ` Score after this goal: ${m.home.name} ${sc.home}-${sc.away} ${m.away.name}. Competition: ${m.leagueName}.`;
    await enqueue(env, "goal", `goal:${g.id}`, { match: at, event: g }, ctx);
  }
}

function describeFulltime(m: Match, goals: MatchEvent[]) {
  return `Full time: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name} (${m.leagueName}).\nGoals: `
    + (goals.map((g) => `${g.player.name} ${g.minute}'${g.type === "penalty" ? " (pen)" : g.type === "own_goal" ? " (og)" : ""}`).join(", ") || "none");
}
