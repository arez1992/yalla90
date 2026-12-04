import type { Env } from "./env";
import { handle } from "./dashboard/api";
import { dailyFixtures, newsJob, weeklyTables } from "./jobs";
import { watchLive } from "./live/watcher";
import { processQueue } from "./pipeline";

export default {
  fetch: (req: Request, env: Env) => handle(req, env),

  async scheduled(event: ScheduledController, env: Env, ctx: ExecutionContext) {
    const run = (name: string, fn: () => Promise<unknown>) =>
      ctx.waitUntil(fn().catch((e) => console.error(`job ${name} failed`, e)));
    switch (event.cron) {
      case "* * * * *":
        run("live", async () => { await watchLive(env); await processQueue(env); });
        break;
      case "0 6 * * *":
        run("fixtures", () => dailyFixtures(env));
        break;
      case "0 9 * * MON":
        run("tables", () => weeklyTables(env));
        break;
      case "*/30 * * * *":
        run("news", () => newsJob(env));
        break;
    }
  },
} satisfies ExportedHandler<Env>;
