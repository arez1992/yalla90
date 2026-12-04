// Scheduled jobs that create posts.
import type { Env } from "./env";
import type { Match } from "./types";
import { fixturesOn, leagues, standings, topAssists, topScorers } from "./sources/football";
import { sportFixturesOn, sportLeagues, sportStandings } from "./sources/sportapi";
import { latestNews } from "./sources/news";
import { clubPosts } from "./sources/clubs";
import { pickNews } from "./ai/writer";
import { enqueue } from "./queue";

const today = (tz: string) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date()); // YYYY-MM-DD

export async function dailyFixtures(env: Env) {
  const date = today(env.TIMEZONE);
  // Today's matches come from SportAPI; if it fails, from API-Football (1 request).
  let matches: Match[];
  try {
    matches = await sportFixturesOn(env, date);
    // Leagues added in the dashboard that SportAPI does not know: their matches come from API-Football.
    const afOnly = (env.AF_ONLY_LEAGUES ?? "").split(",").filter(Boolean);
    if (afOnly.length) matches.push(...(await fixturesOn(env, date)).filter((m) => afOnly.includes(m.league)));
  } catch (e) {
    console.warn("SportAPI failed, using API-Football for today's matches:", String(e));
    matches = await fixturesOn(env, date);
  }
  // Remember them so the live watcher knows when to look (scores already seen live are kept).
  for (const m of matches) {
    await env.DB.prepare("INSERT INTO matches (id, status, home_goals, away_goals, kickoff, json) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET kickoff = EXCLUDED.kickoff, json = EXCLUDED.json, status = CASE WHEN matches.status IN ('live','halftime','finished') THEN matches.status ELSE EXCLUDED.status END, updated_at = now()")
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
  // League tables from SportAPI.
  for (const league of sportLeagues(env)) {
    const t = await sportStandings(env, league);
    if (t.rows.length) await enqueue(env, "standings", `standings:${league}:${week}`, { league, leagueName: t.leagueName, rows: t.rows },
      `${t.leagueName} table, top 10:\n` + t.rows.slice(0, 10).map((r) => `${r.rank}. ${r.team.name} ${r.points} pts`).join("\n"));
  }
  // Tables of leagues that have no SportAPI id come from API-Football.
  for (const league of (env.AF_ONLY_LEAGUES ?? "").split(",").filter(Boolean)) {
    const t = await standings(env, league);
    if (t.rows.length) await enqueue(env, "standings", `standings:af${league}:${week}`, { league, leagueName: t.leagueName, rows: t.rows },
      `${t.leagueName} table, top 10:\n` + t.rows.slice(0, 10).map((r) => `${r.rank}. ${r.team.name} ${r.points} pts`).join("\n"));
  }
  // Top scorers and assists from API-Football (2 requests per league, once a week).
  for (const league of leagues(env)) {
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
  // Headlines posted in the last 2 days, so the same story from another account is not posted again.
  const { results: recent } = await env.DB.prepare("SELECT data FROM posts WHERE kind = 'news' AND created_at > now() - interval '2 days' ORDER BY id DESC LIMIT 60").all<{ data: string }>();
  const recentHeadlines = recent.map((r) => String(JSON.parse(r.data).headline ?? "")).filter(Boolean);
  const picks = await pickNews(env, fresh, recentHeadlines);
  // Marked as seen only after Gemini answered, so a failed run looks at them again.
  for (const n of fresh) await env.DB.prepare("INSERT INTO seen_news (id) VALUES (?) ON CONFLICT (id) DO NOTHING").bind(n.id).run();
  for (const p of picks) {
    const item = fresh.find((n) => n.id === p.id);
    if (!item) continue;
    await enqueue(env, "news", `news:${p.id}`, { headline: p.headline, source: item.source, player: p.player, club: p.club }, `${p.summary}\nSource: ${item.source}`);
  }
}
