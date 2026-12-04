// Goals from the official club Instagram accounts (first source by default, see GOAL_SOURCE; also used when
// API-Football's daily limit is used up): read the accounts and let Gemini
// pick out goals and full-time results that the captions state clearly. Only scores higher than the
// last known score are posted, so nothing is repeated.
import type { Env } from "../env";
import type { Match, MatchEvent } from "../types";
import { clubPosts } from "../sources/clubs";
import { geminiJson } from "../ai/gemini";
import { enqueue } from "../queue";

interface Row { id: string; status: string; home_goals: number; away_goals: number; json: string }
interface Found { postId: string; matchId: string; kind: "goal" | "fulltime" | "none"; homeGoals: number; awayGoals: number; scorer: string; minute: number; side: "home" | "away" | "" }

const SYSTEM = `You read captions from official football club Instagram accounts during matches.
For each caption, decide if it clearly reports a GOAL or the FULL-TIME result of one of the listed matches.
Clubs often write short captions in their own language with emojis, e.g. "BUT ! ⚽️ Dembélé 🔴🔵 0-1" or "GOOOL 23' ...": a score like 0-1 or 1-0 written next to a goal word (goal, but, gol, tor, goool) counts as a goal.
Use only what the caption states. If the score or match is not clear, use kind "none".
Return the matchId from the list, the score after that goal (or the final score), and for a goal the scorer, minute and side (home/away) when stated (empty string / 0 when not).`;

const SCHEMA = {
  type: "OBJECT",
  properties: {
    items: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          postId: { type: "STRING" }, matchId: { type: "STRING" }, kind: { type: "STRING", enum: ["goal", "fulltime", "none"] },
          homeGoals: { type: "INTEGER" }, awayGoals: { type: "INTEGER" }, scorer: { type: "STRING" }, minute: { type: "INTEGER" }, side: { type: "STRING" },
        },
        required: ["postId", "matchId", "kind", "homeGoals", "awayGoals", "scorer", "minute", "side"],
      },
    },
  },
  required: ["items"],
};

export async function clubFallback(env: Env) {
  const { results: rows } = await env.DB.prepare(
    "SELECT id, status, home_goals, away_goals, json FROM matches WHERE status NOT IN ('finished','postponed') AND kickoff <= ? AND kickoff >= ?",
  ).bind(new Date(Date.now() + 5 * 60e3).toISOString(), new Date(Date.now() - 180 * 60e3).toISOString()).all<Row>();
  if (rows.length === 0) return;

  // Only the accounts of clubs that are playing now.
  const playing = rows.flatMap((r) => { const m = JSON.parse(r.json) as Match; return [m.home.name, m.away.name]; });
  const fresh = [];
  for (const p of await clubPosts(env, playing)) {
    const id = `live:${p.id}`;
    if (await env.DB.prepare("SELECT 1 FROM seen_events WHERE id = ?").bind(id).first()) continue;
    fresh.push(p);
  }
  if (fresh.length === 0) return;

  const matches = rows.map((r) => ({ row: r, m: JSON.parse(r.json) as Match }));
  const list = matches.map(({ row, m }) => `matchId=${row.id}: ${m.home.name} (home) vs ${m.away.name} (away), last known score ${row.home_goals}-${row.away_goals}`).join("\n");
  const captions = fresh.map((p) => `postId=${p.id} account=${p.source}\n${p.summary.slice(0, 600)}`).join("\n---\n");
  const r = await geminiJson<{ items: Found[] }>(env, SYSTEM, [{ text: `Matches now:\n${list}\n\nCaptions:\n${captions}` }], SCHEMA);
  // Mark the captions as read only after the AI has read them, so a failed AI call is retried next poll.
  for (const p of fresh) await env.DB.prepare("INSERT INTO seen_events (id, match_id) VALUES (?, 'club') ON CONFLICT (id) DO NOTHING").bind(`live:${p.id}`).run();

  for (const f of r.items) {
    const hit = matches.find((x) => x.row.id === f.matchId);
    if (!hit || f.kind === "none") continue;
    const cur = await env.DB.prepare("SELECT status, home_goals, away_goals FROM matches WHERE id = ?").bind(f.matchId).first<{ status: string; home_goals: number; away_goals: number }>();
    if (!cur || cur.status === "finished") continue;
    const m: Match = { ...hit.m, homeGoals: f.homeGoals, awayGoals: f.awayGoals };
    const source = fresh.find((p) => p.id === f.postId)?.source ?? "official club account";

    if (f.kind === "goal") {
      if (f.homeGoals + f.awayGoals <= cur.home_goals + cur.away_goals) continue; // already known
      const side = f.side === "away" ? "away" : "home";
      const event: MatchEvent = {
        id: `${f.matchId}:${f.homeGoals}-${f.awayGoals}`, matchId: f.matchId, type: "goal", minute: f.minute || 0, team: side,
        player: { name: f.scorer || (side === "home" ? m.home.name : m.away.name) },
      };
      await env.DB.prepare("UPDATE matches SET status = 'live', home_goals = ?, away_goals = ?, updated_at = now() WHERE id = ?").bind(f.homeGoals, f.awayGoals, f.matchId).run();
      await enqueue(env, "goal", `goal:${event.id}`, { match: m, event },
        `Goal${f.scorer ? ` by ${f.scorer}` : ""}${f.minute ? ` in minute ${f.minute}` : ""}. Score now: ${m.home.name} ${f.homeGoals}-${f.awayGoals} ${m.away.name}. Competition: ${m.leagueName}. Source: ${source}.`);
    } else {
      await env.DB.prepare("UPDATE matches SET status = 'finished', home_goals = ?, away_goals = ?, updated_at = now() WHERE id = ?").bind(f.homeGoals, f.awayGoals, f.matchId).run();
      await enqueue(env, "fulltime", `fulltime:${f.matchId}`, { match: m, goals: [] },
        `Full time: ${m.home.name} ${f.homeGoals}-${f.awayGoals} ${m.away.name} (${m.leagueName}). Source: ${source}.`);
    }
  }
}
