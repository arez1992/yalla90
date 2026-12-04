// One scheduled run, started by GitHub Actions every 15 minutes (.github/workflows/tick.yml).
// Does whatever is due, and while a match is on keeps watching it for up to TICK_MINUTES.
export {};
if (!process.env.DATABASE_URL) { console.log("Not set up yet: add the DATABASE_URL secret (Neon)."); process.exit(0); }
const { env } = await import("./server-env");
const { dailyFixtures, newsJob, weeklyTables } = await import("./jobs");
const { activeMatchCount, liveInterval, watchLive } = await import("./live/watcher");
const { processQueue } = await import("./pipeline");
const { getState, setState, writeSummary } = await import("./state");
const { applySettings } = await import("./settings");
await applySettings(env);

const started = Date.now();
const budget = Number(process.env.TICK_MINUTES || 13) * 60e3;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const errors: string[] = [];
/** Runs one job; returns false if it failed. Errors are kept (table "state", name "errors") and shown on the run page. */
async function step(name: string, fn: () => Promise<unknown>) {
  try { await fn(); return true; } catch (err) {
    console.error(`${name} failed:`, err);
    errors.push(`${new Date().toISOString().slice(0, 16)} ${name}: ${String((err as Error)?.stack ?? err).slice(0, 600)}`);
    process.exitCode = 1;
    return false;
  }
}

if ((await getState(env, "paused")) === "true") {
  console.log("Paused. Run the Control workflow with 'resume' to start again.");
} else {
  // Publishing switch stored in the database (overrides the AUTO_PUBLISH variable): 'false' = make posts but do not publish.
  const autoPublish = await getState(env, "auto_publish");
  if (autoPublish) env.AUTO_PUBLISH = autoPublish;
  console.log(`publishing: ${env.AUTO_PUBLISH === "true" ? "on" : "off (posts are made but not published)"}`);

  // A run that was killed half way leaves posts in 'rendering': give them another go.
  await env.DB.prepare("UPDATE posts SET status = 'queued', updated_at = now() WHERE status = 'rendering' AND updated_at < now() - interval '20 minutes' AND attempts < 3").run();

  const now = new Date();
  const today = now.toISOString().slice(0, 10);

  // Today's matches: once a day from 06:00 UTC (09:00 Baghdad).
  if (now.getUTCHours() >= 6 && (await getState(env, "fixtures")) !== today) {
    if (await step("fixtures", () => dailyFixtures(env))) await setState(env, "fixtures", today);
  }
  // Tables, top scorers, top assists: Mondays from 09:00 UTC (12:00 Baghdad).
  if (now.getUTCDay() === 1 && now.getUTCHours() >= 9 && (await getState(env, "tables")) !== today) {
    if (await step("tables", () => weeklyTables(env))) await setState(env, "tables", today);
  }
  // News: every 15 minutes.
  const lastNews = Number((await getState(env, "news")) ?? 0);
  if (Date.now() - lastNews >= 14 * 60e3) {
    await setState(env, "news", String(Date.now()));
    await step("news", () => newsJob(env));
  }
  // Old post images are not needed after a week (keeps the free database small).
  if ((await getState(env, "cleanup")) !== today) {
    await env.DB.prepare("DELETE FROM files WHERE key LIKE 'posts/%' AND created_at < now() - interval '7 days'").run();
    // Player photos and logos are fetched again when needed after 60 days.
    await env.DB.prepare("DELETE FROM files WHERE (key LIKE 'player/%' OR key LIKE 'logo/%') AND created_at < now() - interval '60 days'").run();
    await env.DB.prepare("DELETE FROM assets WHERE checked_at < now() - interval '60 days'").run();
    await setState(env, "cleanup", today);
  }

  // Live: watch and post; keep going while a match is on and time is left.
  for (;;) {
    const every = (await liveInterval(env)) * 60e3;
    let lastLive = Number((await getState(env, "live")) ?? 0);
    if (Date.now() - lastLive >= every - 30e3) {
      lastLive = Date.now();
      await setState(env, "live", String(lastLive));
      await step("live", () => watchLive(env));
    }
    await step("queue", () => processQueue(env));
    if (!(await activeMatchCount(env))) break;
    const wait = Math.max(30e3, lastLive + every - Date.now());
    if (Date.now() - started + wait > budget) break;
    await sleep(wait);
  }
}

if (errors.length) {
  const old = (await getState(env, "errors")) ?? "";
  await setState(env, "errors", [...errors, ...old.split("\n---\n")].filter(Boolean).slice(0, 20).join("\n---\n"));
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
