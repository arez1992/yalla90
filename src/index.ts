import type { Env } from "./env";
import { handle } from "./dashboard/api";
import { dailyFixtures, newsJob, weeklyTables } from "./jobs";
import { watchLive } from "./live/watcher";
import { processQueue } from "./pipeline";
import { ensureSchema } from "./schema";

export default {
  async fetch(req: Request, env: Env) {
    await ensureSchema(env);
    return handle(req, env);
  },

  async scheduled(event: ScheduledController, env: Env, ctx: ExecutionContext) {
    const run = (name: string, fn: () => Promise<unknown>) =>
      ctx.waitUntil(ensureSchema(env).then(fn).catch((e) => console.error(`job ${name} failed`, e)));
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
      case "*/15 * * * *":
        run("news", () => newsJob(env));
        break;
    }
  },
} satisfies ExportedHandler<Env>;
