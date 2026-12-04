import type { Env } from "../env";
import { DASHBOARD_HTML } from "./page";
import { bufferChannels } from "../publish/buffer";
import { BUNDLED_LOGO } from "../graphics/assets";

const json = (d: unknown, status = 200) => new Response(JSON.stringify(d), { status, headers: { "Content-Type": "application/json" } });

/** Admin routes must sit behind Cloudflare Access; Access adds this header after login. */
function isAdmin(req: Request, env: Env) {
  return env.DEV_NO_AUTH === "true" || !!req.headers.get("cf-access-authenticated-user-email");
}

export async function handle(req: Request, env: Env): Promise<Response> {
  const url = new URL(req.url);

  // Public: the logo, and stored images (posts, team logos, player photos) for the renderer and the social networks.
  if (url.pathname === "/media/brand/logo.png" && req.method === "GET") {
    return new Response(BUNDLED_LOGO, { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=86400" } });
  }
  if (/^\/media\/(posts|logo|player)\//.test(url.pathname) && req.method === "GET") {
    const obj = await env.MEDIA.get(url.pathname.slice("/media/".length));
    if (!obj) return new Response("not found", { status: 404 });
    return new Response(obj.body, { headers: { "Content-Type": obj.httpMetadata?.contentType ?? "image/png", "Cache-Control": "public, max-age=86400" } });
  }

  if (!isAdmin(req, env)) return new Response("Forbidden: protect this Worker with Cloudflare Access", { status: 403 });

  if (url.pathname === "/" && req.method === "GET") return new Response(DASHBOARD_HTML, { headers: { "Content-Type": "text/html; charset=utf-8" } });

  if (url.pathname === "/api/posts" && req.method === "GET") {
    const status = url.searchParams.get("status");
    const q = status
      ? env.DB.prepare("SELECT * FROM posts WHERE status = ? ORDER BY id DESC LIMIT 100").bind(status)
      : env.DB.prepare("SELECT * FROM posts ORDER BY id DESC LIMIT 100");
    return json((await q.all()).results);
  }

  const m = url.pathname.match(/^\/api\/posts\/(\d+)\/(stop|retry)$/);
  if (m && req.method === "POST") {
    const [, id, action] = m;
    if (action === "stop") await env.DB.prepare("UPDATE posts SET status = 'stopped', updated_at = datetime('now') WHERE id = ? AND status IN ('queued','ready')").bind(id).run();
    else await env.DB.prepare("UPDATE posts SET status = 'queued', attempts = 0, error = NULL, updated_at = datetime('now') WHERE id = ? AND status IN ('failed','stopped')").bind(id).run();
    return json({ ok: true });
  }

  // Setup helper: shows Buffer organization and channel ids.
  if (url.pathname === "/api/buffer/channels" && req.method === "GET") {
    try { return json(await bufferChannels(env)); } catch (e) { return json({ error: String(e) }, 502); }
  }

  return new Response("not found", { status: 404 });
}
