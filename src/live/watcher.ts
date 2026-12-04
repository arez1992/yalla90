// Live watcher: every minute while a match is on, compares the score with the last known state.
// New goal -> goal post. Match finished -> full-time post.
import type { Env } from "../env";
import type { Match, MatchEvent } from "../types";
import { liveMatches, matchById, matchEvents } from "../sources/football";
import { enqueue } from "../queue";

export async function watchLive(env: Env) {
  // Only call the API when one of today's matches is in its window (15 min before kick-off to 2.5 h after).
  const active = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM matches WHERE status != 'finished' AND kickoff <= ? AND kickoff >= ?",
  ).bind(new Date(Date.now() + 15 * 60e3).toISOString(), new Date(Date.now() - 150 * 60e3).toISOString()).first<{ n: number }>();
  if (!active?.n) return;

  const live = await liveMatches(env);
  // A match that was live before but is no longer in the live list has probably finished: fetch it once.
  const { results: wasLive } = await env.DB.prepare("SELECT id FROM matches WHERE status IN ('live','halftime')").all<{ id: string }>();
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

    if (scoreChanged || justFinished) {
      const events = await matchEvents(env, m);
      const goals = events.filter(isGoal).sort((a, b) => a.minute - b.minute);
      if (scoreChanged) await postNewGoals(env, m, goals);
      if (justFinished) {
        await enqueue(env, "fulltime", `fulltime:${m.id}`, { match: m, goals }, describeFulltime(m, goals));
      }
    }
    await env.DB.prepare("INSERT OR REPLACE INTO matches (id, status, home_goals, away_goals, kickoff, json, updated_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now'))")
      .bind(m.id, m.status, m.homeGoals, m.awayGoals, m.kickoff, JSON.stringify(m)).run();
  }
}

const isGoal = (e: MatchEvent) => e.type === "goal" || e.type === "penalty" || e.type === "own_goal";

async function postNewGoals(env: Env, m: Match, goals: MatchEvent[]) {
  for (const g of goals) {
    const seen = await env.DB.prepare("SELECT 1 FROM seen_events WHERE id = ?").bind(g.id).first();
    if (seen) continue;
    await env.DB.prepare("INSERT OR IGNORE INTO seen_events (id, match_id) VALUES (?, ?)").bind(g.id, m.id).run();
    const ctx = `${g.type === "own_goal" ? "Own goal" : g.type === "penalty" ? "Penalty goal" : "Goal"} by ${g.player.name} (${g.team === "home" ? m.home.name : m.away.name}) in minute ${g.minute}.`
      + (g.assist ? ` Assist: ${g.assist.name}.` : "")
      + ` Score now: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name}. Competition: ${m.leagueName}.`;
    await enqueue(env, "goal", `goal:${g.id}`, { match: m, event: g }, ctx);
  }
}

function describeFulltime(m: Match, goals: MatchEvent[]) {
  return `Full time: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name} (${m.leagueName}).\nGoals: `
    + (goals.map((g) => `${g.player.name} ${g.minute}'${g.type === "penalty" ? " (pen)" : g.type === "own_goal" ? " (og)" : ""}`).join(", ") || "none");
}
