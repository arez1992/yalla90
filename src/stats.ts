// Analytics for the dashboard: follower counts (Facebook Page, Instagram) once a day, and views / likes /
// comments / shares of each published post on Facebook, Instagram and TikTok (TikTok through Buffer).
import type { Env } from "./env";
import { graph, pageId, readingAllowed, metaUsage } from "./publish/social";
import { bufferPostMetrics } from "./publish/buffer";

interface M { views?: number; likes?: number; comments?: number; shares?: number }

export async function statsJob(env: Env) {
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE }).format(new Date());
  const save = (platform: string, followers: number | null, media: number | null) =>
    env.DB.prepare("INSERT INTO account_stats (day, platform, followers, media) VALUES (?, ?, ?, ?) ON CONFLICT (day, platform) DO UPDATE SET followers = EXCLUDED.followers, media = EXCLUDED.media, updated_at = now()")
      .bind(day, platform, followers, media).run();
  try {
    const fb = await graph(env, `/${await pageId(env)}`, { fields: "followers_count,fan_count" }, "GET");
    await save("facebook", Number(fb.followers_count ?? fb.fan_count ?? 0), null);
  } catch (e) { console.warn("stats facebook:", String(e)); }
  try {
    const ig = await graph(env, `/${env.INSTAGRAM_ACCOUNT_ID}`, { fields: "followers_count,media_count" }, "GET");
    await save("instagram", Number(ig.followers_count ?? 0), Number(ig.media_count ?? 0));
  } catch (e) { console.warn("stats instagram:", String(e)); }

  // Posts of the last 14 days: every 6 hours while fresh (first 2 days), then once a day.
  const { results } = await env.DB.prepare(
    `SELECT id, results FROM posts WHERE status = 'published' AND results IS NOT NULL AND updated_at > now() - interval '14 days'
     AND (metrics_at IS NULL OR (metrics_at < now() - interval '6 hours' AND updated_at > now() - interval '2 days') OR metrics_at < now() - interval '24 hours')
     ORDER BY metrics_at NULLS FIRST LIMIT 12`,
  ).all<{ id: number; results: string }>();
  for (const p of results) {
    // Meta counts every call against the app's hourly budget; publishing comes first.
    if (!readingAllowed()) { console.log(`stats: Meta usage ${metaUsage}%, the rest next time`); break; }
    const out: Record<string, M> = {};
    for (const r of JSON.parse(p.results) as { platform: string; ok: boolean; id?: string }[]) {
      if (!r.ok || !r.id) continue;
      try {
        if (r.platform === "facebook") out.facebook = await facebookMetrics(env, r.id);
        if (r.platform === "instagram") out.instagram = await instagramMetrics(env, r.id.replace(/^reel:/, ""));
        if (r.platform === "tiktok" || r.platform === "tiktok2") {
          const m = await bufferPostMetrics(env, r.id.replace(/^(video|image):/, ""));
          // Buffer's metric names vary by network: match by word.
          const pick = (...words: string[]) => { const k = Object.keys(m).find((n) => words.some((w) => n.includes(w))); return k ? m[k] : 0; };
          out[r.platform] = { views: pick("view", "play", "impression"), likes: pick("like", "reaction"), comments: pick("comment"), shares: pick("share") };
          (out as any)[`${r.platform}_raw`] = m;
        }
      } catch (e) {
        console.warn(`stats post ${p.id} ${r.platform}:`, String(e).slice(0, 200));
        ((out as any).errors ??= {})[r.platform] = String(e).slice(0, 200);
      }
    }
    await env.DB.prepare("UPDATE posts SET metrics = ?, metrics_at = now() WHERE id = ?").bind(JSON.stringify(out), p.id).run();
  }
}

async function facebookMetrics(env: Env, id: string): Promise<M> {
  if (id.startsWith("reel:")) {
    const vid = id.slice(5);
    // Views need the read_insights permission on the Page token; without it, likes and comments only.
    const basic = async (): Promise<M> => {
      const v = await graph(env, `/${vid}`, { fields: "likes.summary(true).limit(0),comments.summary(true).limit(0)" }, "GET");
      return { likes: Number(v.likes?.summary?.total_count ?? 0), comments: Number(v.comments?.summary?.total_count ?? 0) };
    };
    let ins: any;
    try { ins = await graph(env, `/${vid}/video_insights`, { metric: "fb_reels_total_plays,post_video_likes_by_reaction_type,post_video_social_actions" }, "GET"); }
    catch (e) { if (String(e).includes("read_insights")) return basic(); throw e; }
    const val = (name: string) => (ins.data as any[]).find((x) => x.name === name)?.values?.[0]?.value;
    const reactions = val("post_video_likes_by_reaction_type");
    const social = val("post_video_social_actions") ?? {};
    return {
      views: Number(val("fb_reels_total_plays") ?? 0),
      likes: reactions && typeof reactions === "object" ? Object.values(reactions as Record<string, number>).reduce((a, b) => a + Number(b), 0) : 0,
      comments: Number(social.COMMENT ?? social.comment ?? 0), shares: Number(social.SHARE ?? social.share ?? 0),
    };
  }
  const p = await graph(env, `/${id}`, { fields: "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0),shares" }, "GET");
  let views = 0;
  try {
    const ins = await graph(env, `/${id}/insights`, { metric: "post_impressions_unique" }, "GET");
    views = Number(ins.data?.[0]?.values?.[0]?.value ?? 0);
  } catch { /* photo insights not available for every post */ }
  return { views, likes: Number(p.reactions?.summary?.total_count ?? 0), comments: Number(p.comments?.summary?.total_count ?? 0), shares: Number(p.shares?.count ?? 0) };
}

async function instagramMetrics(env: Env, id: string): Promise<M> {
  try {
    const ins = await graph(env, `/${id}/insights`, { metric: "views,likes,comments,shares" }, "GET");
    const v = (n: string) => Number((ins.data as any[]).find((x) => x.name === n)?.values?.[0]?.value ?? 0);
    return { views: v("views"), likes: v("likes"), comments: v("comments"), shares: v("shares") };
  } catch {
    const m = await graph(env, `/${id}`, { fields: "like_count,comments_count" }, "GET");
    return { likes: Number(m.like_count ?? 0), comments: Number(m.comments_count ?? 0) };
  }
}
