// Alerts to the owner (Telegram) when something goes wrong, and a weekly report of what worked best.
// Telegram: secrets TELEGRAM_BOT_TOKEN (from @BotFather) and TELEGRAM_CHAT_ID. Without them, alerts are only
// kept in the database (state "alerts") and shown in the run log.
import type { Env } from "./env";
import { getState, setState } from "./state";

export async function notify(env: Env, text: string) {
  console.log("ALERT:", text.replace(/\n/g, " | "));
  const old = (await getState(env, "alerts").catch(() => null)) ?? "";
  await setState(env, "alerts", [`${new Date().toISOString().slice(0, 16)} ${text}`, ...old.split("\n---\n")].filter(Boolean).slice(0, 30).join("\n---\n")).catch(() => {});
  const token = process.env.TELEGRAM_BOT_TOKEN, chat = process.env.TELEGRAM_CHAT_ID;
  if (!token || !chat) return;
  try {
    const r = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chat, text: text.slice(0, 4000), disable_web_page_preview: true }),
    });
    if (!r.ok) console.warn("telegram:", r.status, (await r.text()).slice(0, 200));
  } catch (e) { console.warn("telegram failed:", String(e)); }
}

/** Sends `text` unless the same alert (key) was sent in the last `hours`. */
export async function alert(env: Env, key: string, text: string, hours = 6) {
  const last = Number((await getState(env, `alert:${key}`).catch(() => null)) ?? 0);
  if (Date.now() - last < hours * 3600e3) return;
  await setState(env, `alert:${key}`, String(Date.now())).catch(() => {});
  await notify(env, `⚠️ Yalla 90\n${text}`);
}

/** Checks run every cycle (a few cheap queries). */
export async function alertsJob(env: Env) {
  // Posts that failed in the last hour.
  const { results: failed } = await env.DB.prepare(
    "SELECT id, kind, error FROM posts WHERE status = 'failed' AND updated_at > now() - interval '60 minutes' ORDER BY id DESC LIMIT 5",
  ).all<{ id: number; kind: string; error: string | null }>();
  if (failed.length) await alert(env, "failed", `${failed.length} post(s) failed in the last hour:\n` + failed.map((f) => `#${f.id} ${f.kind}: ${(f.error ?? "").slice(0, 140)}`).join("\n"), 1);

  // Facebook token expired or missing permissions (Instagram goes through the same token).
  const tok = await env.DB.prepare(
    "SELECT id FROM posts WHERE updated_at > now() - interval '3 hours' AND (results ILIKE '%OAuthException%' OR results ILIKE '%\"code\":190%' OR results ILIKE '%session has expired%' OR results ILIKE '%access token%') LIMIT 1",
  ).first<{ id: number }>();
  if (tok) await alert(env, "fb_token", "The Facebook token has expired or lost a permission (post #" + tok.id + "). Make a new token and put it in the FACEBOOK_PAGE_ACCESS_TOKEN secret.", 12);

  // TikTok accounts paused by our guard (TikTok refused posts).
  for (const [key, name] of [["tiktok_paused_until", "TikTok (main)"], ["tiktok2_paused_until", "TikTok 2 (FOOTVORA)"]] as const) {
    const until = await getState(env, key);
    if (until && Date.parse(until) > Date.now()) {
      const local = new Intl.DateTimeFormat("en-GB", { timeZone: env.TIMEZONE, weekday: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(until));
      await alert(env, `${key}:${until}`, `${name} is paused until ${local} because TikTok refused posts. It starts again by itself.`, 48);
    }
  }

  // API-Football refused us (suspended account / quota).
  const sus = await getState(env, "af_suspended");
  if (sus && Date.now() - Date.parse(sus) < 30 * 60e3) await alert(env, "af", "API-Football refused requests (account suspended or quota used up). Live goals may be late until it works again.", 6);

  // Nothing published for 4 hours during the day (10:00 to 01:00 local time).
  const hour = Number(new Intl.DateTimeFormat("en-US", { timeZone: env.TIMEZONE, hour: "2-digit", hourCycle: "h23" }).format(new Date()));
  if (hour >= 10 || hour < 1) {
    const last = await env.DB.prepare("SELECT max(updated_at) AS t FROM posts WHERE status = 'published'").first<{ t: string | null }>();
    if (last?.t && Date.now() - Date.parse(last.t) > 4 * 3600e3) await alert(env, "silent", "Nothing has been published for more than 4 hours. Check the dashboard (queue and errors).", 4);
  }
}

// ---------- weekly report ----------
type M = { views?: number; likes?: number; comments?: number; shares?: number };
const KIND: Record<string, string> = {
  goal: "Goals", fulltime: "Full time", fixtures: "Fixtures", results_roundup: "Results roundup", news_roundup: "News roundup",
  news: "News", club_news: "Club news", quiz: "Quiz", preview: "Previews", potm: "Player of the match", standings: "Tables",
  scorers: "Top scorers", assists: "Top assists", lineups: "Lineups",
};
const PLATFORM: Record<string, string> = { facebook: "Facebook", instagram: "Instagram", tiktok: "TikTok", tiktok2: "TikTok 2" };

/** What worked best in the last 7 days: followers gained, best post types, best hours, top posts. Saved in state "weekly_report". */
export async function weeklyReport(env: Env) {
  const { results: posts } = await env.DB.prepare(
    "SELECT id, kind, key, caption_en, metrics, updated_at FROM posts WHERE status = 'published' AND metrics IS NOT NULL AND updated_at > now() - interval '7 days'",
  ).all<{ id: number; kind: string; key: string; caption_en: string | null; metrics: string; updated_at: string }>();
  const lines: string[] = ["📊 Yalla 90 — weekly report"];

  // Followers: change over the week.
  const { results: acc } = await env.DB.prepare(
    "SELECT platform, day, followers FROM account_stats WHERE day >= to_char(now() - interval '8 days', 'YYYY-MM-DD') AND followers IS NOT NULL ORDER BY day",
  ).all<{ platform: string; day: string; followers: number }>();
  const fol: string[] = [];
  for (const p of ["facebook", "instagram"]) {
    const rows = acc.filter((r) => r.platform === p);
    if (rows.length) fol.push(`${PLATFORM[p]}: ${rows.at(-1)!.followers.toLocaleString("en")} (${rows.length > 1 ? (rows.at(-1)!.followers - rows[0].followers >= 0 ? "+" : "") + (rows.at(-1)!.followers - rows[0].followers) : "new"})`);
  }
  if (fol.length) lines.push("", "👥 Followers", ...fol);

  const views = (m: M | undefined) => Number(m?.views ?? 0);
  for (const plat of ["instagram", "facebook", "tiktok", "tiktok2"]) {
    const rows = posts.map((p) => ({ p, m: (JSON.parse(p.metrics) as Record<string, M>)[plat] })).filter((x) => x.m && views(x.m) > 0);
    if (rows.length < 3) continue;
    const total = rows.reduce((s, x) => s + views(x.m), 0);
    lines.push("", `▶️ ${PLATFORM[plat]}: ${rows.length} posts, ${total.toLocaleString("en")} views (avg ${Math.round(total / rows.length).toLocaleString("en")})`);
    // Best post types by average views (at least 2 posts).
    const byKind = new Map<string, number[]>();
    for (const x of rows) byKind.set(x.p.kind, [...(byKind.get(x.p.kind) ?? []), views(x.m)]);
    const kinds = [...byKind].filter(([, v]) => v.length >= 2).map(([k, v]) => [k, v.reduce((a, b) => a + b, 0) / v.length] as const).sort((a, b) => b[1] - a[1]);
    if (kinds.length) lines.push("Best types: " + kinds.slice(0, 3).map(([k, v]) => `${KIND[k] ?? k} (${Math.round(v)})`).join(", ") + (kinds.length > 3 ? ` · weakest: ${KIND[kinds.at(-1)![0]] ?? kinds.at(-1)![0]} (${Math.round(kinds.at(-1)![1])})` : ""));
    // Best hours (local time, 3-hour blocks).
    const byHour = new Map<number, number[]>();
    for (const x of rows) {
      const h = Number(new Intl.DateTimeFormat("en-US", { timeZone: env.TIMEZONE, hour: "2-digit", hourCycle: "h23" }).format(new Date(x.p.updated_at)));
      const b = Math.floor(h / 3) * 3;
      byHour.set(b, [...(byHour.get(b) ?? []), views(x.m)]);
    }
    const hours = [...byHour].filter(([, v]) => v.length >= 2).map(([h, v]) => [h, v.reduce((a, b) => a + b, 0) / v.length] as const).sort((a, b) => b[1] - a[1]);
    if (hours.length) lines.push("Best time: " + hours.slice(0, 2).map(([h, v]) => `${String(h).padStart(2, "0")}:00-${String((h + 3) % 24).padStart(2, "0")}:00 (${Math.round(v)})`).join(", "));
    // Top 3 posts.
    const top = rows.sort((a, b) => views(b.m) - views(a.m)).slice(0, 3);
    lines.push("Top: " + top.map((x) => `#${x.p.id} ${KIND[x.p.kind] ?? x.p.kind} ${views(x.m).toLocaleString("en")}`).join(" · "));
  }
  if (lines.length === 1) lines.push("", "No view numbers yet. Reconnect TikTok in Buffer and give the Facebook token the read_insights permission, then the next report has data.");
  const text = lines.join("\n");
  await setState(env, "weekly_report", JSON.stringify({ at: new Date().toISOString(), text }));
  await notify(env, text);
}
