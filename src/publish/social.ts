// Publishing through the Meta Graph API with your FACEBOOK_PAGE_ACCESS_TOKEN
// (one Page token works for both the Facebook Page and its linked Instagram account).
// The program runs on a home computer with no public address, so:
//   1. the image file is uploaded directly to the Facebook Page,
//   2. Instagram and Buffer (TikTok) get the public link of that Facebook photo (or reel).
import { getState, setState } from "../state";
import type { Env } from "../env";
import { postToTikTok } from "./buffer";
import { COVER_MS, coverFrame } from "../graphics/video";

export type Platform = "facebook" | "instagram" | "tiktok" | "tiktok2";
export interface PublishResult { platform: Platform; ok: boolean; id?: string; error?: string; skipped?: boolean }

const GRAPH = "https://graph.facebook.com/v27.0";

/**
 * Meta's hourly budget for the app, in % (highest of calls / CPU time / total time), from the X-App-Usage header of
 * the last answer. Publishing comes first: reading other accounts stops at READ_LIMIT %, so a post never fails with
 * "Application request limit reached" because of reading.
 */
export let metaUsage = 0, metaUsageAt = 0;
export const READ_LIMIT = 50;
export let usageHeaders = "";
export function noteUsage(res: Response) {
  usageHeaders = ["x-app-usage", "x-business-use-case-usage", "x-ad-account-usage"].map((k) => res.headers.get(k) ? `${k}=${res.headers.get(k)}` : "").filter(Boolean).join(" ").slice(0, 400);
  const h = res.headers.get("x-app-usage") ?? res.headers.get("x-business-use-case-usage");
  if (!h) return;
  try {
    const j = JSON.parse(h);
    const vals = (Array.isArray(Object.values(j)[0]) ? (Object.values(j)[0] as any[])[0] : j) as Record<string, number>;
    metaUsage = Math.max(Number(vals.call_count) || 0, Number(vals.total_cputime) || 0, Number(vals.total_time) || 0);
    metaUsageAt = Date.now();
  } catch { /* unknown format */ }
}
/** Reading other accounts is allowed: usage known to be low (or not measured for 30 minutes). */
export const readingAllowed = () => metaUsage < READ_LIMIT || Date.now() - metaUsageAt > 30 * 60e3;

export async function graph(env: Env, path: string, params: Record<string, string> | FormData, method: "GET" | "POST" = "POST") {
  const isForm = params instanceof FormData;
  const url = method === "GET" ? `${GRAPH}${path}?${new URLSearchParams(params as Record<string, string>)}` : `${GRAPH}${path}`;
  const res = await fetch(url, {
    method,
    headers: { Authorization: `Bearer ${env.FACEBOOK_PAGE_ACCESS_TOKEN}` },
    body: method === "POST" ? (isForm ? params : new URLSearchParams(params as Record<string, string>)) : undefined,
  });
  noteUsage(res);
  const json = (await res.json()) as any;
  if (/request limit/i.test(json.error?.message ?? "")) { metaUsage = 100; metaUsageAt = Date.now(); }
  // On a limit, the usage numbers Meta sent are kept in the error (to see which budget is used up).
  if (!res.ok || json.error) throw new Error(`Graph ${path}: ${json.error?.message ?? res.status}${/limit/i.test(json.error?.message ?? "") ? ` [code ${json.error?.code}/${json.error?.error_subcode ?? "-"} ${usageHeaders || "no usage headers"}]` : ""}`);
  return json;
}

export async function pageId(env: Env): Promise<string> {
  if (env.FACEBOOK_PAGE_ID) return env.FACEBOOK_PAGE_ID;
  return (await graph(env, "/me", { fields: "id" }, "GET")).id;
}

/** Uploads the image to the Page. Returns the post id and a public link to the photo. */
async function facebook(env: Env, image: Buffer, caption: string, publish: boolean) {
  const form = new FormData();
  form.append("source", new Blob([new Uint8Array(image)], { type: "image/jpeg" }), "post.jpg");
  form.append("message", caption);
  form.append("published", publish ? "true" : "false");
  const r = await graph(env, `/${await pageId(env)}/photos`, form);
  const info = await graph(env, `/${r.id}`, { fields: "images" }, "GET");
  const best = (info.images as { source: string; width: number }[]).sort((a, b) => b.width - a.width)[0];
  return { id: (r.post_id ?? r.id) as string, url: best.source };
}

async function instagram(env: Env, imageUrl: string, caption: string): Promise<string> {
  const ig = env.INSTAGRAM_ACCOUNT_ID;
  const container = await graph(env, `/${ig}/media`, { image_url: imageUrl, caption });
  for (let i = 0; i < 10; i++) {
    const s = await graph(env, `/${container.id}`, { fields: "status_code" }, "GET");
    if (s.status_code === "FINISHED") break;
    if (s.status_code === "ERROR" || s.status_code === "EXPIRED") throw new Error(`Instagram container ${s.status_code}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
  return (await graph(env, `/${ig}/media_publish`, { creation_id: container.id })).id;
}

/** Instagram story from a picture link (stories cannot carry a caption; polls cannot be added through the API). */
async function instagramStory(env: Env, imageUrl: string): Promise<string> {
  const ig = env.INSTAGRAM_ACCOUNT_ID;
  const container = await graph(env, `/${ig}/media`, { image_url: imageUrl, media_type: "STORIES" });
  for (let i = 0; i < 10; i++) {
    const s = await graph(env, `/${container.id}`, { fields: "status_code" }, "GET");
    if (s.status_code === "FINISHED") break;
    if (s.status_code === "ERROR" || s.status_code === "EXPIRED") throw new Error(`Instagram story container ${s.status_code}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
  return (await graph(env, `/${ig}/media_publish`, { creation_id: container.id })).id;
}

// ---------- video (goal clips) ----------
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Facebook Reel: start, upload bytes, wait until processed, publish. Returns the reel id and a link to the file. */
async function facebookReel(env: Env, video: Buffer, caption: string): Promise<{ id: string; url?: string }> {
  const page = await pageId(env);
  const start = await graph(env, `/${page}/video_reels`, { upload_phase: "start" });
  const up = await fetch(start.upload_url ?? `https://rupload.facebook.com/video-upload/v27.0/${start.video_id}`, {
    method: "POST",
    headers: { Authorization: `OAuth ${env.FACEBOOK_PAGE_ACCESS_TOKEN}`, offset: "0", file_size: String(video.length), "Content-Type": "application/octet-stream" },
    body: new Uint8Array(video),
  });
  if (!up.ok) throw new Error(`Facebook reel upload: ${up.status} ${(await up.text()).slice(0, 200)}`);
  // Cover: a frame with everything on screen, not the green opening frame.
  try {
    const form = new FormData();
    form.append("source", new Blob([new Uint8Array(await coverFrame(video))], { type: "image/jpeg" }), "cover.jpg");
    form.append("is_preferred", "true");
    await graph(env, `/${start.video_id}/thumbnails`, form);
  } catch (e) { console.warn("facebook reel cover skipped:", String(e).slice(0, 200)); }
  await graph(env, `/${page}/video_reels`, { video_id: start.video_id, upload_phase: "finish", video_state: "PUBLISHED", description: caption });
  let url: string | undefined;
  await sleep(15000);
  for (let i = 0; i < 16; i++) { // up to 3 minutes, few calls (Meta's hourly budget)
    if (i) await sleep(10000);
    const s = await graph(env, `/${start.video_id}`, { fields: "status,source" }, "GET");
    const st = s.status?.video_status;
    if (st === "error" || st === "upload_failed" || st === "expired") throw new Error(`Facebook reel ${st}: ${JSON.stringify(s.status?.processing_phase?.error ?? "")}`);
    if (s.source) url = s.source;
    if (st === "ready" && url) break;
  }
  return { id: String(start.video_id), url };
}

/** Instagram Reel by direct (resumable) upload: no public link needed. */
async function instagramReel(env: Env, video: Buffer, caption: string): Promise<string> {
  const ig = env.INSTAGRAM_ACCOUNT_ID;
  const c = await graph(env, `/${ig}/media`, { media_type: "REELS", upload_type: "resumable", caption, share_to_feed: "true", thumb_offset: String(COVER_MS) });
  const up = await fetch(c.uri ?? `https://rupload.facebook.com/ig-api-upload/v27.0/${c.id}`, {
    method: "POST",
    headers: { Authorization: `OAuth ${env.FACEBOOK_PAGE_ACCESS_TOKEN}`, offset: "0", file_size: String(video.length) },
    body: new Uint8Array(video),
  });
  if (!up.ok) throw new Error(`Instagram reel upload: ${up.status} ${(await up.text()).slice(0, 200)}`);
  await sleep(20000);
  for (let i = 0; i < 14; i++) { // up to 3.5 minutes; not too many calls (Meta counts every call against the app's hourly limit)
    if (i) await sleep(14000);
    const s = await graph(env, `/${c.id}`, { fields: "status_code,status" }, "GET");
    if (s.status_code === "FINISHED") return (await graph(env, `/${ig}/media_publish`, { creation_id: c.id })).id;
    if (s.status_code === "ERROR" || s.status_code === "EXPIRED") throw new Error(`Instagram reel ${s.status_code}: ${s.status ?? ""}`);
  }
  throw new Error("Instagram reel not processed in time");
}

/**
 * Publishes to every chosen platform. With a video (goal clip) each platform gets the video first,
 * and falls back to the image if the video fails there.
 */
export async function publish(env: Env, image: Buffer, caption: string, video?: Buffer, opts: { tiktok?: boolean; fbReel?: boolean; fb?: boolean; ig?: boolean; only?: string[]; videoOnly?: boolean; igCaption?: string; igFormat?: "reel" | "post" | "story"; igStoryToo?: boolean } = {}): Promise<PublishResult[]> {
  if (!env.FACEBOOK_PAGE_ACCESS_TOKEN) throw new Error("FACEBOOK_PAGE_ACCESS_TOKEN is not set");
  if ((await getState(env, "yalla_paused")) === "true") return []; // owner's switch: Yalla 90 paused on every platform
  const platforms = env.PLATFORMS.split(",").map((s) => s.trim()).filter((p) => p !== "tiktok" || opts.tiktok !== false)
    .filter((p) => p !== "instagram" || opts.ig !== false)
    .filter((p) => p !== "facebook" || opts.fb !== false)
    .filter((p) => !opts.only?.length || opts.only.includes(p));
  const out: PublishResult[] = [];
  const err = (e: unknown) => String(e).slice(0, 300);
  let videoUrl: string | undefined;
  const done = new Set<Platform>();
  const why: Partial<Record<Platform, string>> = {}; // the platform's own answer when its video failed (kept on the post)

  if (video) {
    // Facebook allows about 30 reels a day: past that, Facebook gets the image and the others still get the video.
    if (platforms.includes("facebook") && opts.fbReel !== false) {
      try { const r = await facebookReel(env, video, caption); videoUrl = r.url; out.push({ platform: "facebook", ok: true, id: `reel:${r.id}` }); done.add("facebook"); }
      catch (e) {
        why.facebook = err(e); console.warn("facebook reel failed, using the image:", err(e));
        // Facebook's spam limit on the Page's videos: no more video uploads for 12 hours (pictures go on).
        if (/limit how often you can post/i.test(String(e))) await setState(env, "fb_video_paused_until", new Date(Date.now() + 12 * 3600e3).toISOString()).catch(() => {});
      }
    }
    if (platforms.includes("instagram") && (!opts.igFormat || opts.igFormat === "reel")) {
      // One more try after a short wait: Instagram sometimes answers "ProcessingFailedError" and accepts the same file again.
      for (let i = 0; i < 2 && !done.has("instagram"); i++) {
        try { out.push({ platform: "instagram", ok: true, id: `reel:${await instagramReel(env, video, opts.igCaption || caption)}` }); done.add("instagram"); }
        catch (e) { why.instagram = err(e); console.warn(`instagram reel failed (try ${i + 1})${i ? ", using the image" : ""}:`, err(e)); if (!i) await new Promise((r) => setTimeout(r, 20_000)); }
      }
    }
    if (platforms.includes("tiktok") && env.BUFFER_API_KEY && !videoUrl) {
      try { videoUrl = await hostVideo(env, video); } catch (e) { console.warn("video link for TikTok failed:", err(e)); }
    }
    if (platforms.includes("tiktok") && env.BUFFER_API_KEY && videoUrl) {
      try { out.push({ platform: "tiktok", ok: true, id: `video:${await postToTikTok(env, { video: videoUrl }, opts.igCaption || caption)}` }); done.add("tiktok"); }
      catch (e) { console.warn("tiktok video failed:", err(e)); }
    }
  }
  const left = platforms.filter((p) => !done.has(p as Platform));
  if (!left.length) return out;
  // Long videos (quiz, comparison, roundups): a still picture alone makes no sense ("in this video..."), so a platform
  // whose video failed gets nothing now (the pipeline tries Instagram again later).
  if (video && opts.videoOnly) return [...out, ...left.map((p) => ({ platform: p as Platform, ok: false, error: `the video failed; a long video is never posted as a picture${why[p as Platform] ? ` (${why[p as Platform]!.slice(0, 200)})` : p === "facebook" && opts.fbReel === false ? " (Facebook reel limit for today)" : ""}` }))];

  // Images: Facebook first; it also gives the public image link the others need.
  // If Facebook is switched off (or already has the reel), the photo is uploaded unpublished just to get the link.
  let url: string;
  try {
    const fb = await facebook(env, image, caption, left.includes("facebook"));
    url = fb.url;
    if (left.includes("facebook")) out.push({ platform: "facebook", ok: true, id: fb.id });
  } catch (e) {
    return [...out, { platform: "facebook", ok: false, error: err(e) }];
  }

  if (left.includes("instagram")) {
    if (opts.igFormat === "reel") out.push({ platform: "instagram", ok: false, error: `the reel failed; a reel is never posted as a picture${why.instagram ? ` (${why.instagram.slice(0, 200)})` : ""}` });
    else if (opts.igFormat === "story") {
      try { out.push({ platform: "instagram", ok: true, id: `story:${await instagramStory(env, url)}` }); }
      catch (e) { out.push({ platform: "instagram", ok: false, error: err(e) }); }
    } else {
      try { out.push({ platform: "instagram", ok: true, id: await instagram(env, url, opts.igCaption || caption) }); }
      catch (e) { out.push({ platform: "instagram", ok: false, error: err(e) }); }
      // Every new post is also shared to the stories (the API cannot add the "new post" sticker: the same picture).
      if (opts.igStoryToo && out.some((r) => r.platform === "instagram" && r.ok)) {
        await sleep(8000);
        try { out.push({ platform: "instagram", ok: true, id: `story:${await instagramStory(env, url)}` }); }
        catch (e) { console.warn("instagram story copy failed:", err(e)); }
      }
    }
  }
  // TikTok takes videos only (owner's rule): never a picture there.
  if (left.includes("tiktok")) out.push({ platform: "tiktok", ok: false, skipped: true, error: video ? "the TikTok video failed (TikTok gets videos only)" : "no video (TikTok gets videos only)" });
  return out;
}

/**
 * Second TikTok account: the video is uploaded to the Facebook Page as an unpublished video only to get a public
 * link (Buffer fetches files from a link), then posted to that TikTok channel.
 */
/** Length of an MP4 in seconds, from its "mvhd" box (0 when it cannot be read). */
export function mp4Seconds(buf: Buffer): number {
  const i = buf.indexOf("mvhd");
  if (i < 0) return 0;
  const v = buf[i + 4];
  const scale = v === 1 ? buf.readUInt32BE(i + 24) : buf.readUInt32BE(i + 16);
  const dur = v === 1 ? Number(buf.readBigUInt64BE(i + 28)) : buf.readUInt32BE(i + 20);
  return scale ? dur / scale : 0;
}

export async function publishTikTok2(env: Env, video: Buffer, caption: string): Promise<PublishResult[]> {
  if (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off") return [{ platform: "tiktok2" as Platform, ok: false, error: "no second TikTok channel" }];
  // FOOTVORA's hard rule (owner, 6 Dec): videos over 1 minute only, never a picture or a short clip.
  const secs = Buffer.isBuffer(video) ? mp4Seconds(video) : 0;
  if (secs <= 60) return [{ platform: "tiktok2" as Platform, ok: false, error: `FOOTVORA takes only videos over 1 minute (this one: ${secs.toFixed(1)} s)` }];
  try {
    const url = await hostVideo(env, video);
    return [{ platform: "tiktok2" as Platform, ok: true, id: `video:${await postToTikTok(env, { video: url }, caption, env.TIKTOK2_CHANNEL)}` }];
  } catch (e) {
    return [{ platform: "tiktok2" as Platform, ok: false, error: String(e).slice(0, 300) }];
  }
}

/**
 * A public link to the video for Buffer (TikTok). First a GitHub release file of this (public) repository, so TikTok
 * no longer depends on Facebook (on 6 Dec Facebook limited the Page's uploads and every TikTok video failed with it);
 * Facebook (unpublished upload) only when GitHub is not available.
 */
async function hostVideo(env: Env, video: Buffer): Promise<string> {
  try { return await hostOnGitHub(video); }
  catch (e) { console.warn("video link on GitHub failed, trying Facebook:", String(e).slice(0, 200)); }
  return hostOnFacebook(env, video);
}

const GH = "https://api.github.com";
async function hostOnGitHub(video: Buffer): Promise<string> {
  const token = process.env.GITHUB_TOKEN, repo = process.env.GITHUB_REPOSITORY;
  if (!token || !repo) throw new Error("no GitHub token");
  const h = { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" };
  let rel = await fetch(`${GH}/repos/${repo}/releases/tags/media`, { headers: h });
  if (rel.status === 404) {
    rel = await fetch(`${GH}/repos/${repo}/releases`, { method: "POST", headers: h, body: JSON.stringify({ tag_name: "media", name: "media (videos for TikTok, deleted after 2 days)", body: "Files used only as links for Buffer/TikTok.", prerelease: true }) });
  }
  if (!rel.ok) throw new Error(`release: ${rel.status} ${(await rel.text()).slice(0, 150)}`);
  const r = (await rel.json()) as { id: number; assets?: { id: number; created_at: string }[] };
  // Old files away (2 days), so the release stays small.
  for (const a of (r.assets ?? []).filter((a) => Date.now() - Date.parse(a.created_at) > 2 * 86400e3).slice(0, 10))
    await fetch(`${GH}/repos/${repo}/releases/assets/${a.id}`, { method: "DELETE", headers: h }).catch(() => {});
  const name = `v-${Date.now()}-${Math.random().toString(36).slice(2, 8)}.mp4`;
  const up = await fetch(`https://uploads.github.com/repos/${repo}/releases/${r.id}/assets?name=${name}`, {
    method: "POST", headers: { ...h, "Content-Type": "video/mp4" }, body: new Uint8Array(video),
  });
  if (!up.ok) throw new Error(`upload: ${up.status} ${(await up.text()).slice(0, 150)}`);
  return ((await up.json()) as { browser_download_url: string }).browser_download_url;
}

/** Uploads the video to the Facebook Page unpublished (not shown on the Page), only to get a public link for Buffer. */
async function hostOnFacebook(env: Env, video: Buffer): Promise<string> {
  const form = new FormData();
  form.append("source", new Blob([new Uint8Array(video)], { type: "video/mp4" }), "video.mp4");
  form.append("published", "false");
  form.append("no_story", "true");
  const r = await graph(env, `/${await pageId(env)}/videos`, form);
  await sleep(15000);
  for (let i = 0; i < 16; i++) {
    if (i) await sleep(10000);
    const s = await graph(env, `/${r.id}`, { fields: "source,status" }, "GET");
    if (s.status?.video_status === "error") throw new Error("Facebook could not process the video");
    if (s.source && s.status?.video_status === "ready") return s.source;
  }
  throw new Error("no public video link in time");
}
