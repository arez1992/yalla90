// Tiny proxy for API-Football, to run on a server with a fixed IP (e.g. an Oracle Cloud Always Free VM).
// API-Football then always sees the same IP instead of GitHub's shared ones.
// Run:  PROXY_SECRET=<long random text> node af-proxy.mjs     (Node 18+, no packages needed)
// Then set the GitHub secrets API_FOOTBALL_PROXY=http://<server-ip>:8080 and PROXY_SECRET=<same text>.
import http from "node:http";

const SECRET = process.env.PROXY_SECRET;
const PORT = Number(process.env.PORT || 8080);
if (!SECRET || SECRET.length < 16) throw new Error("Set PROXY_SECRET (16+ characters)");

http.createServer(async (req, res) => {
  try {
    if (req.method !== "GET" || req.headers["x-proxy-secret"] !== SECRET || !req.headers["x-apisports-key"]) {
      res.writeHead(403).end("forbidden");
      return;
    }
    const up = await fetch("https://v3.football.api-sports.io" + req.url, {
      headers: { "x-apisports-key": String(req.headers["x-apisports-key"]) },
    });
    const headers = { "content-type": up.headers.get("content-type") || "application/json" };
    for (const h of ["x-ratelimit-requests-remaining", "x-ratelimit-requests-limit"]) {
      const v = up.headers.get(h);
      if (v !== null) headers[h] = v;
    }
    res.writeHead(up.status, headers).end(Buffer.from(await up.arrayBuffer()));
  } catch (e) {
    res.writeHead(502).end(String(e));
  }
}).listen(PORT, () => console.log("API-Football proxy on port", PORT));
