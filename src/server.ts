// Yalla 90 server: HTTP (dashboard + media) and the schedule, in one Node.js process.
import http from "node:http";
import { env } from "./server-env";
import { handle } from "./dashboard/api";
import { dailyFixtures, newsJob, weeklyTables } from "./jobs";
import { watchLive } from "./live/watcher";
import { processQueue } from "./pipeline";

const e = process.env;


// ---- HTTP ----
const port = Number(e.PORT ?? 8080);
http.createServer(async (req, res) => {
  try {
    const chunks: Buffer[] = [];
    for await (const c of req) chunks.push(c as Buffer);
    const body = chunks.length && req.method !== "GET" && req.method !== "HEAD" ? Buffer.concat(chunks) : undefined;
    const request = new Request(`http://localhost${req.url}`, { method: req.method, headers: req.headers as Record<string, string>, body });
    const response = await handle(request, env);
    res.writeHead(response.status, Object.fromEntries(response.headers));
    res.end(Buffer.from(await response.arrayBuffer()));
  } catch (err) {
    console.error("http error", err);
    res.writeHead(500).end("error");
  }
}).listen(port, "127.0.0.1", () => console.log(`Yalla 90 dashboard: http://localhost:${port}`));

// ---- schedule (times in UTC; Baghdad = UTC+3) ----
const running = new Set<string>();
function job(name: string, fn: () => Promise<unknown>) {
  if (running.has(name)) return; // never run the same job twice at once
  running.add(name);
  fn().catch((err) => console.error(`job ${name} failed`, err)).finally(() => running.delete(name));
}

function tick() {
  const now = new Date();
  const m = now.getUTCMinutes(), h = now.getUTCHours(), dow = now.getUTCDay();
  const every = Math.max(1, Number(env.LIVE_POLL_MINUTES || 2));
  job("queue", async () => {
    if (m % every === 0) await watchLive(env);
    await processQueue(env);
  });
  if (h === 6 && m === 0) job("fixtures", () => dailyFixtures(env));       // 09:00 Baghdad
  if (dow === 1 && h === 9 && m === 0) job("tables", () => weeklyTables(env)); // Monday 12:00 Baghdad
  if (m % 15 === 0) job("news", () => newsJob(env));
}

// Align to the start of each minute.
setTimeout(() => { tick(); setInterval(tick, 60_000); }, 60_000 - (Date.now() % 60_000));
console.log("scheduler started");

