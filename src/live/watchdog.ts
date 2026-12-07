// Hourly self-check: compares what went out on Facebook, Instagram, TikTok and FOOTVORA with the plan, sends
// again what is missing while it is still fresh, and alerts the owner only when it cannot fix something itself.
import type { Env } from "../env";
import type { PostKind } from "../types";
import { getState, setState } from "../state";
import { enqueue } from "../queue";
import { alert } from "../alerts";
import { stillFresh } from "../pipeline";
import { accountPlan, takes } from "../plan";
import { dayStart } from "../day";

interface Row { id: number; key: string; kind: string; data: string; context: string; status: string; results: string | null; error: string | null; created_at: string }

export async function watchdogJob(env: Env, today: string, hour: number) {
  const fixed: string[] = [], problems: string[] = [];

  // 1. Posts of the last 8 hours that missed Instagram or failed on Facebook, with no late copy yet.
  const { results: rows } = await env.DB.prepare(
    `SELECT p.id, p.key, p.kind, p.data, p.context, p.status, p.results, p.error, p.created_at::text AS created_at FROM posts p
     WHERE p.created_at > now() - interval '8 hours' AND p.status IN ('published','failed') AND p.key NOT LIKE 'tt2:%'
       AND p.key !~ ':(ig|fb|tiktok)$' AND p.kind <> 'goal' ORDER BY p.id`,
  ).all<Row>();
  const { results: copies } = await env.DB.prepare(
    "SELECT key FROM posts WHERE created_at > now() - interval '9 hours' AND key ~ ':(ig|fb)$'",
  ).all<{ key: string }>();
  const have = new Set(copies.map((c) => c.key));
  const until = Date.parse((await getState(env, "ig_paused_until")) ?? "") || 0;
  // Instagram restricted by Meta: no catch-up copies (more tries make the restriction last longer).
  const igRest = until > Date.now() + 2 * 3600e3;
  let at = Math.max(Date.now() + 5 * 60e3, until + 2 * 60e3);
  for (const p of rows) {
    const data = JSON.parse(p.data);
    if (data.only || !stillFresh(p.kind, data, p.created_at)) continue;
    let res: { platform: string; ok: boolean; error?: string }[] = [];
    try { res = JSON.parse(p.results ?? "[]"); } catch { /* no results */ }
    const ig = res.find((r) => r.platform === "instagram");
    // Missing entirely: left out at the time (a pause or the 6-minute gap); a used daily number is checked again before sending.
    if (!igRest && (!ig || !ig.ok) && !have.has(`${p.key}:ig`)) {
      await enqueue(env, p.kind as PostKind, `${p.key}:ig`, { ...data, only: ["instagram"] }, p.context, new Date(at));
      at += 8 * 60e3;
      fixed.push(`#${p.id} ${p.kind} → Instagram`);
    }
    if (res.some((r) => r.platform === "facebook" && !r.ok) && !have.has(`${p.key}:fb`)) {
      await enqueue(env, p.kind as PostKind, `${p.key}:fb`, { ...data, only: ["facebook"] }, p.context, new Date(Date.now() + 5 * 60e3));
      fixed.push(`#${p.id} ${p.kind} → Facebook`);
    }
  }

  // 1b. Yalla 90 TikTok's 3 long videos of the day (results roundup, news roundup, comparison): on TikTok, or a
  //     TikTok-only copy (sent within its daily number; 25 minutes between TikTok posts).
  for (const key of [`results_roundup:${today}`, `news_roundup:${today}`, `compare:${today}`].filter((k) => takes(env, "tiktok", k.split(":")[0]))) {
    const r = await env.DB.prepare("SELECT id, kind, data, context, status, results, created_at::text AS created_at FROM posts WHERE key = ?").bind(key).first<Row>();
    if (!r || r.status !== "published" || (r.results ?? "").includes('"platform":"tiktok","ok":true')) continue;
    if (Date.now() - Date.parse(r.created_at) > 8 * 3600e3) continue;
    const copy = await env.DB.prepare("SELECT status FROM posts WHERE key = ?").bind(`${key}:tiktok`).first<{ status: string }>();
    if (copy?.status === "published" || copy?.status === "queued" || copy?.status === "rendering") continue;
    if (copy) { problems.push(`${key} did not reach TikTok (copy ${copy.status})`); continue; }
    await enqueue(env, r.kind as PostKind, `${key}:tiktok`, { ...JSON.parse(r.data), only: ["tiktok"] }, r.context, new Date(Date.now() + 5 * 60e3));
    fixed.push(`${key} → TikTok`);
  }

  // 2. The daily videos: made and sent? (Each job is tried again every cycle until it works; here a failed post
  //    gets one more go, and a missing one is reported.)
  const h = (v: string | undefined, d: number) => (v ? Number(v) : d);
  const fv = accountPlan(env).tiktok2;
  const yesterday = new Date(Date.parse(`${today}T12:00:00Z`) - 86400e3).toISOString().slice(0, 10);
  const plan: [string, number, string][] = [
    [`quiz:${today}:2`, h(env.QUIZ2_HOUR === "off" ? "99" : env.QUIZ2_HOUR, 12), "midday quiz"],
    [`compare:${today}`, h(env.COMPARE_HOUR, 15), "player comparison"],
    [`quiz:${today}`, h(env.QUIZ_HOUR, 19), "evening quiz"],
    [`news_roundup:${today}`, h(env.NEWS_ROUNDUP_HOUR, 14), "news roundup"],
    // FOOTVORA's 4 daily videos (owner's plan, 6 Dec).
    // FOOTVORA's own videos, at the hours chosen in the dashboard (Accounts).
    ...(fv.kinds.includes("compare") ? [[`tt2:compare:${today}`, fv.hours?.compare ?? 14, "FOOTVORA comparison"] as [string, number, string]] : []),
    ...(fv.kinds.includes("topic") ? [[`tt2:topic:${today}`, fv.hours?.topic ?? 18, "FOOTVORA topic of the day"] as [string, number, string]] : []),
    ...(fv.kinds.includes("results_roundup") && (fv.hours?.results_roundup ?? 23) >= 22 ? [[`tt2:results_roundup:${yesterday}`, -1, "FOOTVORA results roundup (last night)"] as [string, number, string]] : []),
    ...(fv.kinds.includes("results_roundup") && (fv.hours?.results_roundup ?? 23) < 22 ? [[`tt2:results_roundup:${today}`, fv.hours?.results_roundup ?? 23, "FOOTVORA results roundup"] as [string, number, string]] : []),
    ...(fv.kinds.includes("quiz") ? [[`tt2:quiz:${today}`, fv.hours?.quiz ?? 1, "FOOTVORA quiz"] as [string, number, string]] : []),
  ];
  const retried = new Set(((await getState(env, "watchdog_retried")) ?? "").split(",").filter(Boolean));
  const tt2Paused = Date.parse((await getState(env, "tiktok2_paused_until")) ?? "") > Date.now();
  for (const [key, due, name] of plan) {
    if (hour < due + 2 || (tt2Paused && key.startsWith("tt2:"))) continue;
    const r = await env.DB.prepare("SELECT id, status, error FROM posts WHERE key = ?").bind(key).first<{ id: number; status: string; error: string | null }>();
    if (!r) { problems.push(`${name} was not made today`); continue; }
    if (r.status === "failed" || (r.status === "stopped" && /video|render|record/i.test(r.error ?? ""))) {
      if (retried.has(key)) { problems.push(`${name} (#${r.id}) failed twice: ${(r.error ?? "").slice(0, 120)}`); continue; }
      await env.DB.prepare("UPDATE posts SET status = 'queued', attempts = 0, publish_at = now(), error = 'watchdog: one more try' WHERE id = ?").bind(r.id).run();
      retried.add(key);
      fixed.push(`${name} (#${r.id}) tried again`);
    }
  }
  await setState(env, "watchdog_retried", [...retried].filter((k) => k.includes(today) || k.includes(yesterday)).join(","));

  // 3. Late copies that could not be sent, and posts stuck in the queue.
  const bad = await env.DB.prepare(
    "SELECT COUNT(*)::int AS n, string_agg(id::text, ',') AS ids FROM posts WHERE key ~ ':(ig|fb)$' AND status = 'failed' AND updated_at > now() - interval '65 minutes'",
  ).first<{ n: number; ids: string | null }>();
  if (bad?.n) problems.push(`${bad.n} late Instagram/Facebook copies failed too (#${bad.ids})`);
  const stuck = await env.DB.prepare(
    "SELECT COUNT(*)::int AS n FROM posts WHERE status IN ('queued','rendering','publishing') AND publish_at < now() - interval '3 hours'",
  ).first<{ n: number }>();
  if (stuck?.n) problems.push(`${stuck.n} posts waiting in the queue for over 3 hours`);

  // Dashboard rule (owner, 6 Dec): every account posts only the kinds, and never more than the number, chosen for it.
  try { problems.push(...(await planBreaches(env))); } catch (e) { console.warn("plan check:", String(e).slice(0, 200)); }

  const line = `${new Date().toISOString().slice(0, 16)} fixed: ${fixed.length ? fixed.join("; ") : "nothing needed"}${problems.length ? ` | could not fix: ${problems.join("; ")}` : ""}`;
  console.log("watchdog:", line);
  await setState(env, "watchdog", line);
  if (problems.length) await alert(env, "watchdog", `Hourly check found something it could not fix:\n${problems.join("\n")}`, 3);
}

/** What went out in the last hour against the dashboard's Accounts settings (kinds and daily numbers). */
async function planBreaches(env: Env): Promise<string[]> {
  const out: string[] = [];
  const meta = [["instagram", Number(env.IG_PER_DAY) || 40], ["facebook", Number(env.FB_PER_DAY) || 40]] as const;
  for (const [a, cap] of meta) {
    const like = `%"platform":"${a}","ok":true%`;
    const { results } = await env.DB.prepare(`SELECT id, kind FROM posts WHERE updated_at > now() - interval '65 minutes' AND results LIKE '${like}'`).all<{ id: number; kind: string }>();
    const wrong = results.filter((r) => !takes(env, a, r.kind));
    if (wrong.length) out.push(`${a}: ${wrong.length} posts of a kind not chosen for it (#${wrong.map((r) => r.id).join(",")})`);
    const day = await env.DB.prepare(`SELECT COUNT(*)::int AS n FROM posts WHERE updated_at > ? AND results LIKE '${like}'`).bind(dayStart(env)).first<{ n: number }>();
    if (results.length && (day?.n ?? 0) > cap) out.push(`${a}: ${day?.n} posts today, the dashboard number is ${cap}`);
  }
  for (const [acc, plan, cap] of [["main", "tiktok", Number(env.TIKTOK_PER_DAY) || 12], ["tt2", "tiktok2", Number(env.TIKTOK2_PER_DAY) || 4]] as const) {
    const { results } = await env.DB.prepare("SELECT p.id, p.kind FROM tiktok_sent t JOIN posts p ON p.id = t.post_id WHERE t.account = ? AND t.status <> 'error' AND t.sent_at > now() - interval '65 minutes'").bind(acc).all<{ id: number; kind: string }>();
    const wrong = results.filter((r) => !takes(env, plan, r.kind));
    if (wrong.length) out.push(`${plan}: ${wrong.length} videos of a kind not chosen for it (#${wrong.map((r) => r.id).join(",")})`);
    const day = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM tiktok_sent WHERE account = ? AND status <> 'error' AND sent_at > ?").bind(acc, dayStart(env)).first<{ n: number }>();
    if (results.length && (day?.n ?? 0) > cap) out.push(`${plan}: ${day?.n} videos today, the dashboard number is ${cap}`);
  }
  return out;
}
