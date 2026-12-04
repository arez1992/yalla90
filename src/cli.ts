// Run one job by hand: npm run job -- fixtures | tables | news | live | queue
export {};
process.env.CLI = "1";
const { env } = await import("./server-env");
const { dailyFixtures, newsJob, weeklyTables } = await import("./jobs");
const { watchLive } = await import("./live/watcher");
const { processQueue } = await import("./pipeline");
const jobs: Record<string, () => Promise<unknown>> = {
  fixtures: () => dailyFixtures(env), tables: () => weeklyTables(env), news: () => newsJob(env), live: () => watchLive(env), queue: () => processQueue(env),
};
const jobName = process.argv[2] ?? "";
if (!jobs[jobName]) { console.log("usage: npm run job -- fixtures|tables|news|live|queue"); process.exit(1); }
await jobs[jobName]();
console.log("done");
process.exit(0);
