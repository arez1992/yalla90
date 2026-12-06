// The always-on loop, run by GitHub Actions (.github/workflows/tick.yml); each run starts the next one.
export {};
await import("./net"); // time limit on every network call
if (!process.env.DATABASE_URL) { console.log("Not set up yet: add the DATABASE_URL secret (Neon)."); process.exit(0); }
const { env } = await import("./server-env");
const { dailyFixtures, newsJob, weeklyTables, resultsRoundup, newsRoundup, quizJob, compareJob, redoFixtures } = await import("./jobs");
const { activeMatchCount, liveInterval, watchLive } = await import("./live/watcher");
const { processQueue } = await import("./pipeline");
const { lineupsJob, matchesNeedingLineups } = await import("./live/lineups");
const { previewJob } = await import("./live/preview");
const { potmJob } = await import("./live/potm");
const { pollJob } = await import("./live/poll");
const { bigMatchJob } = await import("./live/bigmatch");
const { topicJob, mainTopicJob } = await import("./live/topic");
const { accountPlan, takes } = await import("./plan");
const { watchdogJob } = await import("./live/watchdog");
const { statsJob } = await import("./stats");
const { alert, alertsJob, weeklyReport } = await import("./alerts");
const { tiktokChannels } = await import("./publish/buffer");
const { checkTikTok, pausedUntil } = await import("./publish/tiktok-guard");

// TikTok channels in Buffer (checked hourly). The account in use now is remembered as the main one, so adding a
// second TikTok account later never changes where the main posts go; the other one becomes the second account.
let tiktokChecked = 0, tiktokMain = "", tiktokOther = "";
async function syncTikTok() {
  // Hourly; every 10 minutes while no second account is found, so a newly connected account is picked up soon.
  if (env.BUFFER_API_KEY && Date.now() - tiktokChecked > (tiktokOther || env.TIKTOK2_CHANNEL ? 3600e3 : 600e3)) {
    tiktokChecked = Date.now();
    try {
      const list = await tiktokChannels(env);
      await setState(env, "buffer_tiktok_channels", JSON.stringify(list));
      let main = env.BUFFER_TIKTOK_CHANNEL_ID || (await getState(env, "tiktok_main")) || "";
      if (!main) {
        const pick = list.length === 1 ? list[0] : list.find((c) => /yalla.?90/i.test(c.name));
        if (pick) { main = pick.id; await setState(env, "tiktok_main", main); }
      }
      tiktokMain = main;
      const others = list.filter((c) => c.id !== main);
      tiktokOther = others.length === 1 ? others[0].id : "";
      if (tiktokOther) console.log(`second TikTok account found in Buffer: ${others[0].name}`);
    } catch (e) { console.warn("buffer channels:", String(e).slice(0, 200)); }
  }
  if (tiktokMain) env.BUFFER_TIKTOK_CHANNEL_ID = tiktokMain;
  if (!env.TIKTOK2_CHANNEL && tiktokOther) env.TIKTOK2_CHANNEL = tiktokOther;
}
const { quotaUsedUp } = await import("./sources/football");
const { getState, setState, writeSummary } = await import("./state");
const { applySettings } = await import("./settings");
const started = Date.now();
// One run stays on for up to TICK_MINUTES (GitHub allows 6 hours), then the workflow starts the next one,
// so the system is always on and changes made in the dashboard are picked up within about a minute.
const budget = Number(process.env.TICK_MINUTES || 340) * 60e3;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const errors: string[] = [];
/** Runs one job; returns false if it failed. Errors are kept (table "state", name "errors") and shown on the run page. */
// Hang guard: a step that never returns (a network call without an answer) once stopped the whole system for
// 30+ minutes. With no progress for 10 minutes the run ends with an error; the workflow starts the next one.
let progressAt = Date.now(), progressName = "start";
// Each stage of a post (images, video, publish) also counts as progress.
(globalThis as any).yallaProgress = (n: string) => { progressAt = Date.now(); progressName = n; };
setInterval(() => {
  if (Date.now() - progressAt < 10 * 60e3) return;
  console.error(`HANG: no progress for 10 minutes (in "${progressName}"): ending this run so the next one starts`);
  process.exit(1);
}, 60e3).unref();

async function step(name: string, fn: () => Promise<unknown>) {
  progressAt = Date.now(); progressName = name;
  try { await fn(); return true; } catch (err) {
    console.error(`${name} failed:`, err);
    errors.push(`${new Date().toISOString().slice(0, 16)} ${name}: ${String((err as Error)?.stack ?? err).slice(0, 600)}`);
    const old = (await getState(env, "errors").catch(() => null)) ?? "";
    await setState(env, "errors", [errors.at(-1), ...old.split("\n---\n")].filter(Boolean).slice(0, 20).join("\n---\n")).catch(() => {});
    await alert(env, `step:${name}`, `"${name}" failed: ${String((err as Error)?.message ?? err).slice(0, 300)}`, 3).catch(() => {});
    return false;
  }
}

/**
 * Is the database awake right now? Asked from Neon's API, which does not wake it.
 * Awake without us means someone is using the dashboard.
 * null = no NEON_API_KEY (then an open dashboard is noticed at the next 14-minute check).
 */
async function databaseAwake(): Promise<boolean | null> {
  const key = process.env.NEON_API_KEY, project = process.env.NEON_PROJECT_ID || "dark-hat-00375724";
  if (!key) return null;
  try {
    const r = await fetch(`https://console.neon.tech/api/v2/projects/${project}/endpoints`, { headers: { Authorization: `Bearer ${key}`, Accept: "application/json" } });
    if (!r.ok) return null;
    const body = await r.json() as { endpoints?: { current_state?: string; type?: string }[] };
    return (body.endpoints ?? []).some((e) => e.type !== "read_only" && e.current_state === "active");
  } catch { return null; }
}

/** Whether main has moved on since this run started (public repository: no token needed). */
async function newCodeOnMain(): Promise<boolean> {
  const repo = process.env.GITHUB_REPOSITORY, sha = process.env.GITHUB_SHA;
  if (!repo || !sha) return false;
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/commits/main`, { headers: { Accept: "application/vnd.github.sha", "User-Agent": "yalla90" } });
    const head = r.ok ? (await r.text()).trim() : "";
    return /^[0-9a-f]{40}$/.test(head) && head !== sha;
  } catch { return false; }
}

/** News sources are checked every NEWS_MINUTES (dashboard), 5 to 60. */
const newsEvery = () => Math.min(60, Math.max(5, Number(env.NEWS_MINUTES) || 10)) * 60e3;

/** Jobs that run on a clock: fixtures daily, tables on Mondays, news every 14 minutes, cleanup daily. */
async function scheduled() {
  // Clock in Baghdad time (TIMEZONE); hours and days come from the dashboard's schedule.
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: env.TIMEZONE, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23", weekday: "short" }).formatToParts(new Date()).map((p) => [p.type, p.value]));
  const today = `${parts.year}-${parts.month}-${parts.day}`, hour = Number(parts.hour);
  const weekday = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].indexOf(parts.weekday);
  if (hour >= (Number(env.FIXTURES_HOUR) || 9) && (await getState(env, "fixtures")) !== today) {
    if (await step("fixtures", () => dailyFixtures(env))) await setState(env, "fixtures", today);
  }
  if (weekday === (env.TABLES_DAY ? Number(env.TABLES_DAY) : 1) && hour >= (Number(env.TABLES_HOUR) || 12) && (await getState(env, "tables")) !== today) {
    if (await step("tables", () => weeklyTables(env))) await setState(env, "tables", today);
  }
  // Long videos: results of the football day (default 01:00) and top news (default 14:00), once a day each.
  if (hour >= (env.RESULTS_ROUNDUP_HOUR ? Number(env.RESULTS_ROUNDUP_HOUR) : 1) && (await getState(env, "results_roundup")) !== today) {
    if (await step("results roundup", () => resultsRoundup(env))) await setState(env, "results_roundup", today);
  }
  if (hour >= (env.NEWS_ROUNDUP_HOUR ? Number(env.NEWS_ROUNDUP_HOUR) : 14) && (await getState(env, "news_roundup")) !== today) {
    if (await step("news roundup", () => newsRoundup(env))) await setState(env, "news_roundup", today);
  }
  // Analytics for the dashboard, every 3 hours.
  if (Date.now() - Number((await getState(env, "stats")) ?? 0) >= 3 * 3600e3) {
    await setState(env, "stats", String(Date.now()));
    await step("stats", () => statsJob(env));
  }
  // Alerts to the owner (Telegram) every 10 minutes; weekly report (default Friday 21:00).
  if (Date.now() - Number((await getState(env, "alerts_check")) ?? 0) >= 10 * 60e3) {
    await setState(env, "alerts_check", String(Date.now()));
    await step("alerts", () => alertsJob(env));
  }
  if (weekday === (env.REPORT_DAY ? Number(env.REPORT_DAY) : 5) && hour >= (env.REPORT_HOUR ? Number(env.REPORT_HOUR) : 21) && (await getState(env, "weekly_report_day")) !== today) {
    if (await step("weekly report", () => weeklyReport(env))) await setState(env, "weekly_report_day", today);
  }
  // Match previews, a few hours before the day's biggest matches.
  await step("polls", () => pollJob(env));
  if (!(await quotaUsedUp(env))) await step("big match of the day", () => bigMatchJob(env));
  if (!(await quotaUsedUp(env))) await step("previews", () => previewJob(env));
  if (!(await quotaUsedUp(env))) await step("player of the match", () => potmJob(env));
  // Daily "WHO AM I?" quiz (default 19:00).
  if (hour >= (env.QUIZ_HOUR ? Number(env.QUIZ_HOUR) : 19) && (await getState(env, "quiz")) !== today) {
    if (await step("quiz", () => quizJob(env))) await setState(env, "quiz", today);
  }
  // Daily "WHO'S BETTER?" player comparison (default 15:00).
  if (hour >= (env.COMPARE_HOUR ? Number(env.COMPARE_HOUR) : 15) && (await getState(env, "compare")) !== today && !(await quotaUsedUp(env))) {
    if (await step("player comparison", () => compareJob(env))) await setState(env, "compare", today);
  }
  // FOOTVORA's own quiz and comparison: other players, other times (defaults 12:00 and 23:00).
  // FOOTVORA plan (owner, 6 Dec): 4 videos a day, all over 1 minute: 14:00 comparison, 18:00 topic of the day,
  // 23:00 the day's results, 01:00 quiz (3 questions, only the first answered).
  // While FOOTVORA is paused (owner: until Wed 9 Dec 9 AM) its videos are not even made.
  const fvPaused = (await pausedUntil(env, "tt2")) > 0;
  const fv = accountPlan(env).tiktok2, fvAt = (k: string) => (!fvPaused && fv.kinds.includes(k) ? fv.hours?.[k] ?? 99 : 99);
  if (hour >= fvAt("compare") && (await getState(env, "tt2_compare")) !== today && !(await quotaUsedUp(env))) {
    await tt2Slot("FOOTVORA comparison", "tt2_compare", `tt2:compare:${today}`, today, () => compareJob(env, true));
  }
  if (hour >= fvAt("quiz") && (await getState(env, "tt2_quiz")) !== today && !(await quotaUsedUp(env))) {
    await tt2Slot("FOOTVORA quiz", "tt2_quiz", `tt2:quiz:${today}`, today, () => quizJob(env, true));
  }
  // Second daily quiz (default 12:00), other players than the evening one (players are not used again for 60 days).
  if (env.QUIZ2_HOUR !== "off" && hour >= (env.QUIZ2_HOUR ? Number(env.QUIZ2_HOUR) : 12) && (await getState(env, "quiz2")) !== today && !(await quotaUsedUp(env))) {
    if (await step("midday quiz", () => quizJob(env, false, true))) await setState(env, "quiz2", today);
  }
  // FOOTVORA topic of the day (default 18:00) and the day's results (default 23:00).
  if (hour >= fvAt("topic") && (await getState(env, "tt2_topic")) !== today) {
    await tt2Slot("FOOTVORA topic of the day", "tt2_topic", `tt2:topic:${today}`, today, () => topicJob(env, today));
  }
  // Yalla 90's topic of the day, only when chosen for one of its accounts (dashboard, Accounts), at the same hour as FOOTVORA's.
  const mainTopic = (["instagram", "facebook", "tiktok"] as const).some((a) => takes(env, a, "topic"));
  if (mainTopic && hour >= (fv.hours?.topic ?? 18) && hour < 23 && (await getState(env, "topic_main")) !== today) {
    if (await step("topic of the day (Yalla 90)", () => mainTopicJob(env, today))) await setState(env, "topic_main", today);
  }
  if (hour >= fvAt("results_roundup") && (await getState(env, "tt2_results")) !== today) {
    await tt2Slot("FOOTVORA results roundup", "tt2_results", `tt2:results_roundup:${today}`, today, () => resultsRoundup(env, true));
  }
  // Hourly self-check: what is missing on a platform is sent again while fresh; the owner hears only of what it cannot fix.
  if (Date.now() - Number((await getState(env, "watchdog_at")) ?? 0) >= 60 * 60e3) {
    await setState(env, "watchdog_at", String(Date.now()));
    await step("hourly check", () => watchdogJob(env, today, hour));
  }
  const lastNews = Number((await getState(env, "news")) ?? 0);
  if (Date.now() - lastNews >= newsEvery() - 30e3) {
    await setState(env, "news", String(Date.now()));
    await step("news", () => newsJob(env));
  }
  if ((await getState(env, "cleanup")) !== today) {
    await step("cleanup", cleanup);
    await setState(env, "cleanup", today);
  }
}

/**
 * One FOOTVORA slot: the job runs until its post exists, up to 4 tries (one per clock cycle, ~15 minutes apart);
 * after the 4th failed try the hourly check tells the owner.
 */
async function tt2Slot(name: string, stateKey: string, key: string, today: string, fn: () => Promise<unknown>) {
  const triesKey = `${stateKey}_tries`;
  const [d, n] = ((await getState(env, triesKey)) ?? "").split("#");
  const tries = d === today ? Number(n) || 0 : 0;
  await step(name, fn);
  const made = await env.DB.prepare("SELECT 1 FROM posts WHERE key = ?").bind(key).first();
  if (made || tries + 1 >= 4) await setState(env, stateKey, today);
  else await setState(env, triesKey, `${today}#${tries + 1}`);
}

/** Daily clean-up so the free database (0.5 GB) never fills up. */
async function cleanup() {
  const run = (q: string) => env.DB.prepare(q).run();
  // Videos: after 24 hours (published ones are deleted right after publishing).
  await run("DELETE FROM files WHERE key LIKE 'video/%' AND created_at < now() - interval '24 hours'");
  await run("UPDATE posts SET video_key = NULL WHERE video_key IS NOT NULL AND NOT EXISTS (SELECT 1 FROM files f WHERE f.key = posts.video_key)");
  // Post images: after 3 days.
  await run("DELETE FROM files WHERE key LIKE 'posts/%' AND created_at < now() - interval '3 days'");
  // Old records: posts after 30 days, finished matches after 7 days, duplicate-check lists after 30 days.
  await run("DELETE FROM posts WHERE created_at < now() - interval '30 days' AND status NOT IN ('queued','rendering','publishing')");
  await run("DELETE FROM matches WHERE status IN ('finished','postponed') AND updated_at < now() - interval '7 days'");
  await run("DELETE FROM seen_news WHERE created_at < now() - interval '30 days'");
  await run("DELETE FROM seen_events WHERE created_at < now() - interval '30 days'");
  // Logos and player photos are fetched again when needed after 60 days.
  await run("DELETE FROM files WHERE (key LIKE 'player/%' OR key LIKE 'logo/%') AND created_at < now() - interval '60 days'");
  await run("DELETE FROM assets WHERE checked_at < now() - interval '60 days'");
  // Video background photos: fetched again after 30 days.
  await run("DELETE FROM files WHERE key LIKE 'photo/%' AND created_at < now() - interval '30 days'");
  await run("DELETE FROM assets WHERE id LIKE 'bg:%' AND checked_at < now() - interval '30 days'");
  // Size, for the dashboard.
  const r = await env.DB.prepare("SELECT pg_database_size(current_database())::bigint AS b").first<{ b: string }>();
  if (r) await setState(env, "storage", String(r.b));
}

/** "Make it now" buttons in the dashboard (state "request": fixtures | news | tables). */
async function requests() {
  const r = await getState(env, "request");
  if (!r) return;
  await env.DB.prepare("DELETE FROM state WHERE name = 'request'").run();
  console.log("dashboard asked for:", r);
  if (r === "fixtures") await step("fixtures (dashboard)", () => dailyFixtures(env));
  if (r === "fixtures_instagram") await step("fixtures again (Instagram)", () => redoFixtures(env, ["instagram"]));
  if (r === "tables") await step("tables (dashboard)", () => weeklyTables(env));
  if (r === "news") { await setState(env, "news", String(Date.now())); await step("news (dashboard)", () => newsJob(env)); }
}

/** One look at everything; full = also the clock jobs. Returns whether a match is on, and whether lineups are expected soon. */
async function cycle(full: boolean): Promise<{ live: boolean; soon: boolean }> {
  await applySettings(env);
  await setState(env, "heartbeat", new Date().toISOString());
  if ((await getState(env, "paused")) === "true") { console.log("paused (dashboard)"); return { live: false, soon: false }; }
  // Publishing switch stored in the database: 'false' = make posts but do not publish.
  const autoPublish = await getState(env, "auto_publish");
  if (autoPublish) env.AUTO_PUBLISH = autoPublish;
  // A run that was killed half way leaves posts in 'rendering': give them another go.
  await env.DB.prepare("UPDATE posts SET status = 'queued', updated_at = now() WHERE status = 'rendering' AND updated_at < now() - interval '20 minutes' AND attempts < 3").run();
  await requests();
  // Before the clock jobs: FOOTVORA's jobs need the second TikTok channel (found in Buffer), also in a fresh run.
  await syncTikTok();
  if (full) await scheduled();
  const live = (await activeMatchCount(env)) > 0;
  if (live) {
    const every = (await liveInterval(env)) * 60e3;
    const lastLive = Number((await getState(env, "live")) ?? 0);
    if (Date.now() - lastLive >= every - 30e3) {
      await setState(env, "live", String(Date.now()));
      await step("live", () => watchLive(env));
    }
  }
  // Lineups: about an hour before kick-off.
  const soon = (await matchesNeedingLineups(env)).length > 0;
  if (soon && !(await quotaUsedUp(env))) await step("lineups", () => lineupsJob(env));
  if (env.BUFFER_API_KEY) await step("tiktok check", () => checkTikTok(env));
  await step("queue", () => processQueue(env));
  return { live, soon };
}

// The database (Neon free plan) sleeps after 5 idle minutes and only awake time counts against the free hours,
// so the loop touches it only when something is due, a match is on, or the dashboard is open.
let lastFull = 0, live = false, soon = false, lastTouch = 0, userHere = false;
const FULL_EVERY = () => Math.min(14 * 60e3, newsEvery()); // clock jobs (news, fixtures, ...)
const OWN_WAKE = 5.5 * 60e3;   // after our own query the database stays awake this long
for (;;) {
  const due = Date.now() - lastFull >= FULL_EVERY();
  let look = due || live || userHere || (soon && Date.now() - lastTouch >= Math.max(3, Number(env.LINEUPS_EVERY) || 8) * 60e3);
  // Awake although we have not touched it lately: someone opened the dashboard.
  if (!look && Date.now() - lastTouch > OWN_WAKE) look = (await databaseAwake()) === true;
  if (look) {
    lastTouch = Date.now();
    if (due) lastFull = Date.now();
    try {
      ({ live, soon } = await cycle(due));
      const seen = Date.parse((await getState(env, "dashboard_seen")) ?? "") || 0;
      userHere = Date.now() - seen < 2 * 60e3; // the open dashboard writes this every 45 s
    } catch (e) { await step("cycle", () => Promise.reject(e)); live = false; soon = false; userHere = false; }
  }
  progressAt = Date.now(); progressName = "loop";
  if (Date.now() - started > budget) break;
  // New code pushed to GitHub: end this run so the next one (started by the workflow) uses it.
  if (due && (await newCodeOnMain())) { console.log("new code on main: restarting"); break; }
  await sleep(30e3);
}

if (errors.length) {
  if (process.env.GITHUB_STEP_SUMMARY) {
    const { appendFile } = await import("node:fs/promises");
    await appendFile(process.env.GITHUB_STEP_SUMMARY, "## ❌ Errors\n\n```\n" + errors.join("\n\n") + "\n```\n\n");
  }
}
await writeSummary(env);
const { closeBrowser } = await import("./graphics/render");
await closeBrowser();
await env.DB.close();
console.log("done");
process.exit();
