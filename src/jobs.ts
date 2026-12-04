// Scheduled jobs that create posts.
import type { Env } from "./env";
import type { Match } from "./types";
import { fixturesOn, leagues, standings, topAssists, topScorers } from "./sources/football";
import { latestNews } from "./sources/news";
import { clubPosts } from "./sources/clubs";
import { pickNews } from "./ai/writer";
import { enqueue } from "./queue";

const today = (tz: string) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date()); // YYYY-MM-DD

export async function dailyFixtures(env: Env) {
  const date = today(env.TIMEZONE);
  const matches = await fixturesOn(env, date);
  // Remember today's matches so the live watcher knows when to look.
  for (const m of matches) {
    await env.DB.prepare("INSERT INTO matches (id, status, home_goals, away_goals, kickoff, json) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status, home_goals = EXCLUDED.home_goals, away_goals = EXCLUDED.away_goals, kickoff = EXCLUDED.kickoff, json = EXCLUDED.json, updated_at = now()")
      .bind(m.id, m.status, m.homeGoals, m.awayGoals, m.kickoff, JSON.stringify(m)).run();
  }
  if (matches.length === 0) return;
  matches.sort((a, b) => a.kickoff.localeCompare(b.kickoff));
  // One image fits about 10 matches; split if more.
  for (let i = 0; i < matches.length; i += 10) {
    const chunk = matches.slice(i, i + 10);
    await enqueue(env, "fixtures", `fixtures:${date}:${i}`, { date, matches: chunk }, describeFixtures(chunk, env.TIMEZONE));
  }
}

function describeFixtures(ms: Match[], tz: string) {
  const t = (iso: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
  return "Today's matches (Baghdad time):\n" + ms.map((m) => `${m.leagueName}: ${m.home.name} vs ${m.away.name} at ${t(m.kickoff)}`).join("\n");
}

export async function weeklyTables(env: Env) {
  const week = today(env.TIMEZONE);
  for (const league of leagues(env)) {
    const t = await standings(env, league);
    if (t.rows.length) await enqueue(env, "standings", `standings:${league}:${week}`, { league, leagueName: t.leagueName, rows: t.rows },
      `${t.leagueName} table, top 10:\n` + t.rows.slice(0, 10).map((r) => `${r.rank}. ${r.team.name} ${r.points} pts`).join("\n"));
    const sc = await topScorers(env, league);
    if (sc.rows.length) await enqueue(env, "scorers", `scorers:${league}:${week}`, { league, leagueName: sc.leagueName, rows: sc.rows },
      `${sc.leagueName} top scorers:\n` + sc.rows.slice(0, 8).map((r) => `${r.rank}. ${r.player.name} (${r.team.name}) ${r.value} goals`).join("\n"));
    const as = await topAssists(env, league);
    if (as.rows.length) await enqueue(env, "assists", `assists:${league}:${week}`, { league, leagueName: as.leagueName, rows: as.rows },
      `${as.leagueName} top assists:\n` + as.rows.slice(0, 8).map((r) => `${r.rank}. ${r.player.name} (${r.team.name}) ${r.value} assists`).join("\n"));
  }
}

export async function newsJob(env: Env) {
  const items = [...(await latestNews(env)), ...(await clubPosts(env))];
  const fresh = [];
  for (const n of items) {
    const seen = await env.DB.prepare("SELECT 1 FROM seen_news WHERE id = ?").bind(n.id).first();
    if (!seen) fresh.push(n);
  }
  if (fresh.length === 0) return;
  for (const n of fresh) await env.DB.prepare("INSERT INTO seen_news (id) VALUES (?) ON CONFLICT (id) DO NOTHING").bind(n.id).run();
  const picks = await pickNews(env, fresh);
  for (const p of picks) {
    const item = fresh.find((n) => n.id === p.id);
    if (!item) continue;
    await enqueue(env, "news", `news:${p.id}`, { headline: p.headline, source: item.source, player: p.player, club: p.club }, `${p.summary}\nSource: ${item.source}`);
  }
}
