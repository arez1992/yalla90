// Optional dashboard on your own computer (npm run dashboard). Reads the same Neon database.
// Posting itself runs on GitHub Actions (src/tick.ts).
import http from "node:http";
import { env } from "./server-env";
import { handle } from "./dashboard/api";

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
