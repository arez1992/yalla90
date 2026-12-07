// Scheduled jobs that create posts.
import type { Env } from "./env";
import type { Match } from "./types";
import { fixturesOn, leagues, standings, topAssists, topScorers } from "./sources/football";
import { sportFixturesOn, sportLeagues, sportStandings } from "./sources/sportapi";
import { latestNews, articleText } from "./sources/news";
import { clubPosts } from "./sources/clubs";
import { pickNews } from "./ai/writer";
import { enqueue } from "./queue";
import { fixturesForImage } from "./graphics/templates";
import { clubTier, matchRank } from "./clubs-rank";
import { BREAKING_PER_DAY, isClubSource, sourceLabel, tierOf as newsTier } from "./graphics/brand";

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
  // All of the day's matches in one post: the video shows them page by page; the image shows the first ones.
  await enqueue(env, "fixtures", `fixtures:${date}:0`, { date, matches }, describeFixtures(matches, env.TIMEZONE));
}

function describeFixtures(ms: Match[], tz: string) {
  const t = (iso: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
  const { shown, more } = fixturesForImage(ms);
  const note = more ? `\n(Image check: the image lists only the first ${shown.length} matches and a line "+${more} MORE MATCHES IN THE VIDEO"; the others are in the video. That is correct; do not reject the image for the matches not listed.)` : "";
  return `Today's ${ms.length} matches (kick-off times). Do NOT mention Baghdad, UTC or any time zone in the caption.\n` + ms.map((m) => `${m.leagueName}: ${m.home.name} vs ${m.away.name} at ${t(m.kickoff)}`).join("\n") + note;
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
  // News starts at NEWS_START_HOUR local time (default 10:00) and runs until midnight.
  const hourNow = Number(new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hour12: false, timeZone: env.TIMEZONE }).format(new Date())) % 24;
  if (hourNow < (env.NEWS_START_HOUR ? Number(env.NEWS_START_HOUR) : 10)) return;
  // Instagram accounts every 30 minutes only: each account is one Meta call, and Meta limits the app's calls per hour
  // (too many and posting to Instagram fails with "Application request limit reached").
  const lastIg = Number((await env.DB.prepare("SELECT value FROM state WHERE name = 'club_posts_at'").first<{ value: string }>())?.value ?? 0);
  let fromIg: Awaited<ReturnType<typeof clubPosts>> = [];
  // Every hour, and not while Instagram is paused by Meta or has posts waiting: publishing comes first.
  const igPaused = Date.parse((await env.DB.prepare("SELECT value FROM state WHERE name = 'ig_paused_until'").first<{ value: string }>())?.value ?? "") > Date.now();
  const igWaiting = await env.DB.prepare("SELECT 1 FROM posts WHERE status = 'queued' AND key ~ ':ig$' LIMIT 1").first();
  if (Date.now() - lastIg >= 60 * 60e3 && !igPaused && !igWaiting) {
    await env.DB.prepare("INSERT INTO state (name, value) VALUES ('club_posts_at', ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()").bind(String(Date.now())).run();
    fromIg = await clubPosts(env);
  }
  const items = [...(await latestNews(env)), ...fromIg];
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
  // Limit: at most NEWS_PER_HOUR (default 2) an hour and NEWS_PER_DAY (default 20) a local day; the most important first.
  // Failed posts do not count; the day is the local calendar day (from midnight), not the last 24 hours.
  const count = async (since: Date) => Number((await env.DB.prepare("SELECT count(*) AS n FROM posts WHERE kind = 'news' AND status <> 'failed' AND created_at > ?").bind(since.toISOString()).first<{ n: number }>())?.n ?? 0);
  const now = new Date(), local = new Date(now.toLocaleString("en-US", { timeZone: env.TIMEZONE }));
  const midnight = new Date(now.getTime() - ((local.getHours() * 60 + local.getMinutes()) * 60 + local.getSeconds()) * 1000);
  const room = Math.max(0, Math.min((Number(env.NEWS_PER_HOUR) || 2) - (await count(new Date(now.getTime() - 3600e3))), (Number(env.NEWS_PER_DAY) || 20) - (await count(midnight))));
  // Big clubs first (club ranking). Stories about other clubs: at most NEWS_SMALL_PER_DAY a day (default 6).
  const tierOf = (p: { club: string }) => (p.club ? clubTier(env, p.club) : 1);
  picks.sort((a, b) => tierOf(b) - tierOf(a));
  const { results: today } = await env.DB.prepare("SELECT data FROM posts WHERE kind = 'news' AND status <> 'failed' AND created_at > ?").bind(midnight.toISOString()).all<{ data: string }>();
  let small = Math.max(0, Number(env.NEWS_SMALL_PER_DAY ?? "6") - today.filter((r) => tierOf({ club: String(JSON.parse(r.data).club ?? "") }) === 0).length);
  for (let i = picks.length - 1; i >= 0; i--) if (tierOf(picks[i]) === 0) { if (small > 0 && i < room) small--; else { console.log(`news: skipped (small club): ${picks[i].headline}`); picks.splice(i, 1); } }
  if (picks.length > room) console.log(`news: limit reached, posting ${room} of ${picks.length} picks`);
  picks.splice(room);
  // Marked as seen only after Gemini answered, so a failed run looks at them again.
  for (const n of fresh) await env.DB.prepare("INSERT INTO seen_news (id) VALUES (?) ON CONFLICT (id) DO NOTHING").bind(n.id).run();
  // Half as videos, half as pictures (NEWS_VIDEOS a day, default 10), taking turns: video, picture, video...
  let made = today.length, videos = today.filter((r) => JSON.parse(r.data).video !== false).length;
  const maxVideos = env.NEWS_VIDEOS ? Number(env.NEWS_VIDEOS) : 10;
  // Labels (owner, 7 Dec): OFFICIAL only when the club's own account posted it; BREAKING at most BREAKING_PER_DAY a day.
  let breaking = Math.max(0, BREAKING_PER_DAY - today.filter((r) => JSON.parse(r.data).tier === "BREAKING").length);
  for (const p of picks) {
    const item = fresh.find((n) => n.id === p.id);
    if (!item) continue;
    // Full details for the caption: the club's post or the feed text, plus the article itself when it can be read.
    const article = await articleText(item.url);
    const details = [item.summary, article].filter(Boolean).join("\n").slice(0, 3000);
    const video = videos < maxVideos && (made % 2 === 0 || made - videos >= (Number(env.NEWS_PER_DAY) || 20) - maxVideos);
    made++; if (video) videos++;
    let tier = newsTier(p.tier);
    if (tier === "OFFICIAL" && !isClubSource(item.source)) tier = "NEWS";
    if (tier === "BREAKING") { if (breaking > 0) breaking--; else tier = isClubSource(item.source) ? "OFFICIAL" : "NEWS"; }
    await enqueue(env, "news", `news:${p.id}`, { headline: p.headline, source: item.source, player: p.player, club: p.club, video, tier }, `${p.summary}\nSource: ${item.source}\nSource name: ${sourceLabel(item.source)}\n${tier === "NEWS" ? "" : `Label: ${tier}\n`}Details (for the caption only; the image shows just the headline, do not reject the image for details not on it):\n${details}`);
  }
}

// ---------- daily long videos (60-90 s) ----------
const localDay = (tz: string, d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(d);

const COVER_NOTE = "\n(Image check: the image is only the cover of a long video. It may show one story, a teaser or a blurred headline; the full list is in the video. Do not reject it for stories or results that are not on the image.)";

/** All results of the football day (matches that kicked off in the last 26 hours), with their scorers. */
/** tt2: FOOTVORA's own roundup at 23:00 of the same day (today's finished matches, English), not a copy. */
export async function resultsRoundup(env: Env, tt2 = false) {
  const day = localDay(env.TIMEZONE, new Date(Date.now() - (tt2 ? 0 : 6) * 3600e3));
  const { results: rows } = await env.DB.prepare(
    "SELECT id, json, home_goals, away_goals FROM matches WHERE status = 'finished' AND kickoff >= ? AND kickoff <= ? ORDER BY kickoff",
  ).bind(new Date(Date.now() - (tt2 ? 18 : 26) * 3600e3).toISOString(), new Date().toISOString()).all<{ id: string; json: string; home_goals: number; away_goals: number }>();
  const items = [];
  for (const r of rows) {
    const m = { ...(JSON.parse(r.json) as Match), homeGoals: r.home_goals, awayGoals: r.away_goals, status: "finished" as const };
    const ft = await env.DB.prepare("SELECT data FROM posts WHERE key = ?").bind(`fulltime:${r.id}`).first<{ data: string }>();
    const goals = ft ? (JSON.parse(ft.data).goals ?? []) : [];
    items.push({ match: m, goals });
  }
  // Biggest matches first (club ranking), the video shows 14 at most.
  items.sort((a, b) => matchRank(env, b.match) - matchRank(env, a.match));
  if (items.length < 3) { console.log(`results roundup: only ${items.length} finished matches, skipped`); return; }
  await enqueue(env, "results_roundup", `${tt2 ? "tt2:" : ""}results_roundup:${day}`, { date: day, items: items.slice(0, 14) },
    `All results of ${day} (long video):\n` + items.map(({ match: m }) => `${m.leagueName}: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name}`).join("\n") + COVER_NOTE);
}

/** The day's top stories (news posts of the last 24 hours) in one video. */
export async function newsRoundup(env: Env) {
  const day = localDay(env.TIMEZONE, new Date());
  const { results } = await env.DB.prepare(
    "SELECT data, context FROM posts WHERE kind = 'news' AND status IN ('ready','approved','published') AND created_at > now() - interval '24 hours' ORDER BY (status = 'published') DESC, id DESC LIMIT 6",
  ).all<{ data: string; context: string }>();
  if (results.length < 3) { console.log(`news roundup: only ${results.length} stories, skipped`); return; }
  const stories = results.map((r) => { const d = JSON.parse(r.data); return { headline: d.headline, summary: r.context.split("\n")[0], source: d.source, player: d.player, club: d.club }; });
  await enqueue(env, "news_roundup", `news_roundup:${day}`, { date: day, stories },
    `Today's top football news (long video):\n` + stories.map((s) => `- ${s.headline}: ${s.summary}`).join("\n") + COVER_NOTE);
}

/**
 * Daily "WHO AM I?" quiz: a player from a followed league's top scorers (1 API-Football request),
 * not one used in the last 60 days. Clues first, a countdown, then the answer.
 */
/** tt2: FOOTVORA's own quiz (other leagues and players than Yalla 90's, posted only there). */
export async function quizJob(env: Env, tt2 = false, second = false) {
  if (tt2 && (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off" || env.QUIZ_ROUNDS === "off")) return;
  const ls = leagues(env);
  if (!ls.length) return;
  const day = localDay(env.TIMEZONE, new Date());
  // The long version (~70 s): 3 well-known players, the photo gets sharper with every clue. The old one-player quiz
  // is only used when not enough well-known players with a good photo are found (QUIZ_ROUNDS=off: always the old one).
  if (env.QUIZ_ROUNDS !== "off") {
    const { quizRoundsData } = await import("./live/players");
    const q = await quizRoundsData(env, { shift: tt2 ? 3 : second ? 1 : 0 });
    if (q) {
      // FOOTVORA (owner, 6 Dec): only round 1 shows its answer; rounds 2 and 3 are answered in the comments.
      if (tt2) q.reveal = 1;
      await enqueue(env, "quiz", `${tt2 ? "tt2:" : ""}quiz:${day}${second ? ":2" : ""}`, q,
        `QUIZ POST "Guess the player" with 3 rounds: a blurred photo gets sharper with every clue (league, nationality, age and position, this season's goals). `
        + (tt2 ? `Only round 1's answer is shown in the video; rounds 2 and 3 end with "WHO IS IT? COMMENT YOUR ANSWER" and stay blurred. ` : "")
        + `The answers${tt2 ? " (never shown for rounds 2-3)" : " (revealed in the video only)"}: ${q.rounds.map((r) => `${r.player.name} (${r.team.name})`).join(", ")}. `
        + `IMPORTANT for captions: do NOT write any of these players' names or clubs in the caption or hashtags; ask people to comment how many they got (0/3 to 3/3).`);
      return;
    }
  }  if (tt2 || second) return; // FOOTVORA and the midday quiz: only the long quiz

  const n = Math.floor(Date.now() / 86400e3);
  const league = ls[n % ls.length];
  const sc = await topScorers(env, league);
  const used: Record<string, string> = JSON.parse((await env.DB.prepare("SELECT value FROM state WHERE name = 'quiz_used'").first<{ value: string }>())?.value ?? "{}");
  const cutoff = Date.now() - 60 * 86400e3;
  const pool = sc.rows.slice(0, 20).filter((r) => r.info?.nationality && !(used[r.player.id ?? r.player.name] && Date.parse(used[r.player.id ?? r.player.name]) > cutoff));
  if (!pool.length) { console.log("quiz: no player left for league", league); return; }
  const pick = pool[n % pool.length];
  used[pick.player.id ?? pick.player.name] = new Date().toISOString();
  await env.DB.prepare("INSERT INTO state (name, value) VALUES ('quiz_used', ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()").bind(JSON.stringify(used)).run();
  const i = pick.info!;
  await enqueue(env, "quiz", `quiz:${day}`, { leagueName: sc.leagueName, player: pick.player, team: pick.team, info: i },
    `QUIZ POST "Who am I?" about a ${sc.leagueName} player. Clues shown: nationality ${i.nationality}, age ${i.age ?? "?"}, position ${i.position ?? "?"}, `
    + `this season ${i.goals ?? 0} goals, ${i.assists ?? 0} assists in ${i.apps ?? "?"} games. The answer (revealed at the end of the video only): ${pick.player.name} (${pick.team.name}). `
    + `IMPORTANT for captions: do NOT write the player's name or club in the caption or hashtags; ask people to guess in the comments.`);
}

/** Today's fixtures again as one new post, only for the platforms given (dashboard / one-off request). */
export async function redoFixtures(env: Env, only: string[]) {
  const date = today(env.TIMEZONE);
  const { results } = await env.DB.prepare("SELECT json FROM matches WHERE status = 'scheduled' AND kickoff > ? ORDER BY kickoff").bind(new Date().toISOString()).all<{ json: string }>();
  const matches = results.map((r) => JSON.parse(r.json) as Match).filter((m) => new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE }).format(new Date(m.kickoff)) === date);
  if (matches.length) await enqueue(env, "fixtures", `fixtures:${date}:redo${Date.now()}`, { date, matches, only }, describeFixtures(matches, env.TIMEZONE));
  console.log(`fixtures again: ${matches.length} matches for ${only.join(", ")}`);
}

/**
 * Daily "WHO'S BETTER?" video (~70 s): the best tier-1 scorer of two leagues compared on this season's club numbers
 * (4 API-Football requests). COMPARE=off turns it off.
 */
export async function compareJob(env: Env, tt2 = false) {
  if (env.COMPARE === "off" || (tt2 && (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off"))) return;
  const { compareData, compareCategories } = await Promise.all([import("./live/players"), import("./graphics/players")]).then(([x, y]) => ({ ...x, ...y }));
  const { compareWhy } = await import("./live/players");
  compareWhy.length = 0;
  // FOOTVORA: other leagues than Yalla 90's; failing that, the same leagues with other players (used ones are skipped).
  const c = (await compareData(env, { shift: tt2 ? 2 : 0 })) ?? (tt2 ? await compareData(env, { shift: 0 }) : null);
  if (!c) {
    const why = compareWhy.join("; ") || "no leagues";
    const { setState } = await import("./state");
    await setState(env, `${tt2 ? "tt2_" : ""}compare_why`, `${new Date().toISOString().slice(0, 16)} ${why}`);
    console.warn(`comparison: no pair found (${why.slice(0, 300)})`); // the hourly check reports a missing video
    return;
  }
  const day = localDay(env.TIMEZONE, new Date());
  const cats = compareCategories(c);
  const wa = cats.filter((k) => k.a > k.b).length, wb = cats.filter((k) => k.b > k.a).length;
  await enqueue(env, "compare", `${tt2 ? "tt2:" : ""}compare:${day}`, c,
    `PLAYER COMPARISON "Who's better?" this season (club competitions, API-Football numbers): ${c.a.player.name} (${c.a.team.name}, ${c.a.leagueName}) vs ${c.b.player.name} (${c.b.team.name}, ${c.b.leagueName}). `
    + cats.map((k) => `${k.label.toLowerCase()}: ${k.a} vs ${k.b}`).join("; ")
    + `. Categories won: ${wa}-${wb}. Ask people to comment 1 (${c.a.player.name}) or 2 (${c.b.player.name}).`);
}
