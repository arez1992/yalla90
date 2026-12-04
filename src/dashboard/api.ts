import crypto from "node:crypto";
import type { Env } from "../env";
import { DASHBOARD_HTML } from "./page";
import { bufferChannels } from "../publish/buffer";
import { BUNDLED_LOGO } from "../graphics/assets";

const json = (d: unknown, status = 200) => new Response(JSON.stringify(d), { status, headers: { "Content-Type": "application/json" } });

/** Admin routes need the password from .env (browser login box, any username). */
function isAdmin(req: Request, env: Env) {
  if (!env.ADMIN_PASSWORD) return false;
  const h = req.headers.get("authorization") ?? "";
  if (!h.startsWith("Basic ")) return false;
  const pass = Buffer.from(h.slice(6), "base64").toString("utf8").split(":").slice(1).join(":");
  return pass.length === env.ADMIN_PASSWORD.length && crypto.timingSafeEqual(Buffer.from(pass), Buffer.from(env.ADMIN_PASSWORD));
}

export async function handle(req: Request, env: Env): Promise<Response> {
  const url = new URL(req.url);

  // Public: the logo, and stored images (posts, team logos, player photos) for the renderer and the social networks.
  if (url.pathname === "/media/brand/logo.png" && req.method === "GET") {
    return new Response(new Uint8Array(BUNDLED_LOGO), { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=86400" } });
  }
  if (/^\/media\/(posts|logo|player)\//.test(url.pathname) && req.method === "GET") {
    const obj = await env.MEDIA.get(url.pathname.slice("/media/".length));
    if (!obj) return new Response("not found", { status: 404 });
    return new Response(new Uint8Array(obj.body), { headers: { "Content-Type": obj.httpMetadata?.contentType ?? "image/png", "Cache-Control": "public, max-age=86400" } });
  }

  if (!isAdmin(req, env)) return new Response("Login required", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="Yalla 90"' } });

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
