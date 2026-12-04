// Control commands (GitHub "Control" workflow, or `npm run job -- <command> [post id]` locally):
// status | pause | resume | stop <id> | retry <id> | fixtures | tables | news | live | queue | buffer-channels
export {};
const { env } = await import("./server-env");
const { dailyFixtures, newsJob, weeklyTables } = await import("./jobs");
const { watchLive } = await import("./live/watcher");
const { processQueue } = await import("./pipeline");
const { setState, writeSummary } = await import("./state");
const { bufferChannels } = await import("./publish/buffer");

const [command = "", arg = ""] = process.argv.slice(2);
const postId = () => { if (!/^\d+$/.test(arg)) throw new Error("give the post id (number), see the status table"); return Number(arg); };

const commands: Record<string, () => Promise<unknown>> = {
  status: async () => {},
  pause: () => setState(env, "paused", "true"),
  resume: () => setState(env, "paused", "false"),
  stop: () => env.DB.prepare("UPDATE posts SET status = 'stopped', updated_at = now() WHERE id = ? AND status IN ('queued','ready')").bind(postId()).run(),
  retry: () => env.DB.prepare("UPDATE posts SET status = 'queued', attempts = 0, error = NULL, updated_at = now() WHERE id = ? AND status IN ('failed','stopped')").bind(postId()).run(),
  fixtures: () => dailyFixtures(env),
  tables: () => weeklyTables(env),
  news: () => newsJob(env),
  live: () => watchLive(env),
  queue: () => processQueue(env),
  "buffer-channels": async () => console.log(JSON.stringify(await bufferChannels(env), null, 2)),
};

if (!commands[command]) {
  console.log(`usage: npm run job -- ${Object.keys(commands).join(" | ")} [post id]`);
  process.exit(1);
}
try {
  await commands[command]();
} catch (err) {
  console.error(err);
  process.exitCode = 1;
}
await writeSummary(env);
const { closeBrowser } = await import("./graphics/render");
await closeBrowser();
await env.DB.close();
process.exit();
