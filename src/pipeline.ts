import { clubTier, matchRank, wantsVideo } from "./clubs-rank";
// Turns queued posts into finished posts: graphic -> quality check -> captions -> publish.
import { dayStart } from "./day";
import type { Env } from "./env";
import type { LeaderRow, Lineup, Match, MatchEvent, StandingRow, Team } from "./types";
import { backdrop, brandLogo, playerPhoto, playerPhotoCredit, teamByName, teamLogo, variantOf } from "./graphics/assets";
import { footvora, FOOTVORA_THEME } from "./graphics/footvora";
import { alert } from "./alerts";
import { getState, setState } from "./state";
import { resultsTemplate, fixturesTemplate, fulltimeTemplate, goalTemplate, leadersTemplate, lineupsTemplate, newsTemplate, standingsTemplate, pollTemplate, applyTheme, applyEdits, type Assets } from "./graphics/templates";
import { newsRoundupVideo, newsRoundupVideoB, resultsRoundupVideo, resultsRoundupVideoB, type RoundupMatch } from "./graphics/roundups";
import { quizVideo, type QuizData } from "./graphics/quiz";
import { quizRoundsVideo, compareVideo, topicVideo, type QuizRoundsData, type CompareData, type TopicData } from "./graphics/players";
import { questionVideo, type QuestionData } from "./graphics/question";
import { previewVideo } from "./graphics/preview";
import { bigMatchVideo } from "./graphics/bigmatch";
import { potmVideo } from "./graphics/potm";
import { fixturesVideo, fulltimeVideo, leadersVideo, lineupsVideo, newsVideo, standingsVideo, type VideoPage } from "./graphics/videos";
import { renderPng, saveImage } from "./graphics/render";
import { goalVideoHtml, HOOK_SKIP, recordVideo, VIDEO_SECONDS } from "./graphics/video";
import { musicWav, hashSeed } from "./graphics/music";
import { matchStats, quotaUsedUp, type MatchStats } from "./sources/football";
import { apiFootballId } from "./live/lineups";
import { checkImage } from "./ai/designer";
import { englishCaption, instagramCaption, joinCaption, writeCaptions } from "./ai/writer";
import { publish, publishTikTok2, metaUsage, metaUsageAt } from "./publish/social";
import { enqueue } from "./queue";
import { takes, accountPlan } from "./plan";
import { dailyCap, pausedUntil, recordSent, usage } from "./publish/tiktok-guard";
import type { PostKind } from "./types";
import { sourceLabel, tierOf } from "./graphics/brand";
import { narratedVideo } from "./graphics/narrated";
import { compareNarrated, newsNarrated, resultsNarrated, type NarratedMatch } from "./graphics/narrated-kinds";
import { compareCategories } from "./graphics/players";

interface PostRow { id: number; key: string; kind: string; data: string; context: string; attempts: number; template_id: number | null; publish_at?: string; created_at?: string }

const MAX_PER_RUN = 3; // posts finished per minute

export async function processQueue(env: Env) {
  const { results } = await env.DB.prepare(
    "SELECT id, key, kind, data, context, attempts, template_id, publish_at::text AS publish_at, created_at::text AS created_at FROM posts WHERE status = 'queued' AND publish_at <= now() ORDER BY CASE kind WHEN 'goal' THEN 0 WHEN 'fulltime' THEN 1 ELSE 2 END, id LIMIT ?",
  ).bind(MAX_PER_RUN).all<PostRow>();
  for (const p of results) await processPost(env, p);
  await publishReady(env);
}

/** Posts approved in the dashboard (status "approved"), and, when publishing is on, posts made while it was off ("ready"). */
async function publishReady(env: Env) {
  const statuses = env.AUTO_PUBLISH === "true" ? "('approved','ready')" : "('approved')";
  const { results } = await env.DB.prepare(
    `SELECT id, key, kind, data, context, created_at::text AS created_at, image_key, video_key, caption_ku, caption_ar, caption_en, hashtags FROM posts WHERE status IN ${statuses} AND image_key IS NOT NULL AND created_at > now() - interval '3 days' ORDER BY id LIMIT ?`,
  ).bind(MAX_PER_RUN).all<{ id: number; key: string; kind: string; data: string; context: string; created_at: string; image_key: string; video_key: string | null; caption_ku: string; caption_ar: string; caption_en: string; hashtags: string | null }>();
  for (const p of results) {
    const claim = await env.DB.prepare("UPDATE posts SET status = 'publishing', updated_at = now() WHERE id = ? AND status IN ('ready','approved')").bind(p.id).run();
    if (!claim.meta.changes) continue;
    try {
      if (p.key?.startsWith("tt2:")) {
        const v = p.video_key ? await env.MEDIA.get(p.video_key) : null;
        if (!v) throw new Error("video no longer stored");
        const caption = englishCaption({ ku: p.caption_ku, ar: p.caption_ar, en: p.caption_en, hashtags: (p.hashtags ?? "").split(" ").filter(Boolean) });
        if (Date.now() - Date.parse(p.created_at) > 8 * 3600e3) { await setStatus(env, p.id, "stopped", { error: "second TikTok: too old" }); continue; }
        const gate = await tt2Gate(env, null);
        if (gate === "later") { await setStatus(env, p.id, "ready"); continue; }
        if (gate !== "ok") { await setStatus(env, p.id, "stopped", { error: `second TikTok: ${gate}` }); continue; }
        const results = await publishTikTok2(env, v.body, caption);
        const ok = results.some((r) => r.ok);
        if (ok) await recordSent(env, "tt2", p.id, results[0].id ?? "");
        await setStatus(env, p.id, ok ? "published" : "failed", { results: JSON.stringify(results), error: ok ? null : results[0]?.error ?? "failed" });
        if (ok) await dropVideo(env, p.id, p.video_key);
        continue;
      }
      const img = await env.MEDIA.get(p.image_key);
      if (!img) throw new Error("image no longer stored");
      const caption = joinCaption({ ku: p.caption_ku, ar: p.caption_ar, en: p.caption_en, hashtags: (p.hashtags ?? "").split(" ").filter(Boolean) });
      const vid = p.video_key ? await env.MEDIA.get(p.video_key) : null;
      if (await tiktokSpacingWait(env, p.kind, JSON.parse(p.data), p.created_at)) continue; // stays ready, next tick
      let igWas: "ok" | "wait" | "cap" = "ok";
      const results = await publish(env, img.body, caption, vid?.body, { only: JSON.parse(p.data).only, fbReel: await reelAllowed(env, p.kind), tiktok: await tiktokAllowed(env, p.kind, JSON.parse(p.data), p.created_at), fb: await fbAllowed(env, p.kind, JSON.parse(p.data)), ig: (igWas = await igState(env, p.kind, JSON.parse(p.data))) === "ok", videoOnly: videoOnly(p.kind, JSON.parse(p.data)), igCaption: instagramCaption({ ku: p.caption_ku, ar: p.caption_ar, en: p.caption_en, hashtags: (p.hashtags ?? "").split(" ").filter(Boolean) }), ...(await igFormats(env, p.kind, JSON.parse(p.data))) });
      const ok = results.some((r) => r.ok);
      await recordMain(env, p.id, results);
      await tiktokLater(env, p, results);
      const later = await missedLater(env, p, results, igWas).catch((e) => { console.warn("missed platform later:", String(e)); return false; });
      await igBlocked(env, results);
      await setStatus(env, p.id, ok ? "published" : later ? "stopped" : results.length ? "failed" : "stopped", { results: JSON.stringify(results), error: ok ? null : later ? LATER : results.length ? "all platforms failed" : "daily limits reached on every platform" });
      if (ok) await dropVideo(env, p.id, p.video_key);
      if (ok) await copyToTikTok2(env, p, results);
    } catch (e) {
      await setStatus(env, p.id, "failed", { error: `publish: ${String(e)}`.slice(0, 500) });
    }
  }
}

async function setStatus(env: Env, id: number, status: string, extra: Record<string, unknown> = {}) {
  const cols = Object.keys(extra);
  await env.DB.prepare(`UPDATE posts SET status = ?, updated_at = now()${cols.map((c) => `, ${c} = ?`).join("")} WHERE id = ?`)
    .bind(status, ...cols.map((c) => extra[c] as string | number | null), id).run();
}

async function processPost(env: Env, p: PostRow) {
  const tt2 = p.key.startsWith("tt2:");
  // Second TikTok account: 20 minutes between its posts; try again a little later.
  if (tt2 && !takes(env, "tiktok2", p.kind)) { await setStatus(env, p.id, "stopped", { error: "FOOTVORA: this kind is not chosen for FOOTVORA (dashboard, Accounts)" }); return; }
  if (tt2) {
    const gate = await tt2Gate(env, p.publish_at);
    if (gate === "later") { await env.DB.prepare("UPDATE posts SET publish_at = now() + interval '10 minutes' WHERE id = ? AND status = 'queued'").bind(p.id).run(); return; }
    if (gate !== "ok") { await setStatus(env, p.id, "stopped", { error: `second TikTok: ${gate}` }); return; }
  }
  // A late copy for one platform: only while still fresh, and only when that platform can take it now.
  const copy = !tt2 && /:(ig|fb)$/.test(p.key) ? JSON.parse(p.data) : null;
  if (copy?.only?.length === 1) {
    if (!stillFresh(p.kind, copy, p.created_at ?? new Date())) { await setStatus(env, p.id, "stopped", { error: "late copy: no longer fresh" }); return; }
    if (copy.only[0] === "instagram") {
      const s = await igState(env, p.kind, copy);
      if (s === "wait") { await env.DB.prepare("UPDATE posts SET publish_at = now() + interval '8 minutes' WHERE id = ? AND status = 'queued'").bind(p.id).run(); return; }
      if (s === "cap") { await setStatus(env, p.id, "stopped", { error: "late copy: Instagram's daily number is used" }); return; }
    }
    // A long video for Facebook while Facebook's video pause is on: wait for the end of the pause (it would only fail).
    const fbUntil = Date.parse((await getState(env, "fb_video_paused_until")) ?? "") || 0;
    if (copy.only[0] === "facebook" && videoOnly(p.kind, copy) && fbUntil > Date.now()) {
      if (fbUntil - Date.parse(p.created_at ?? "") > 8 * 3600e3) { await setStatus(env, p.id, "stopped", { error: "late copy: Facebook's video pause lasts longer than the video stays fresh" }); return; }
      await env.DB.prepare("UPDATE posts SET publish_at = ? WHERE id = ? AND status = 'queued'").bind(new Date(fbUntil + 5 * 60e3).toISOString(), p.id).run();
      return;
    }
  }
  // Claim it so a parallel run cannot take the same post.
  const claim = await env.DB.prepare("UPDATE posts SET status = 'rendering', updated_at = now(), attempts = attempts + 1 WHERE id = ? AND status = 'queued'").bind(p.id).run();
  if (!claim.meta.changes) return;
  let stage = "start";
  const t0 = Date.now();
  // Progress is written to the post row (column "error" while rendering) and the run log, so a slow step is visible.
  const mark = async (name: string) => {
    stage = name;
    (globalThis as any).yallaProgress?.(`post ${p.id}: ${name}`);
    const line = `post ${p.id} (${p.kind}): ${name} at ${Math.round((Date.now() - t0) / 1000)} s`;
    console.log(line);
    await env.DB.prepare("UPDATE posts SET error = ? WHERE id = ? AND status = 'rendering'").bind(`[progress] ${line}`, p.id).run();
  };
  try {
    const data = JSON.parse(p.data);
    let usePhoto = true;
    let png: ArrayBuffer | null = null;
    let note = "";
    for (let round = 0; round < 2; round++) {
      await mark("images");
      const theme = await (tt2 ? tt2Theme(env) : themeFor(env, p.kind, p.template_id));
      const raw = await buildHtml(env, p.kind, data, usePhoto, p.key);
      const html = applyEdits(tt2 ? footvora(applyTheme(raw, theme ?? ALT_THEME)) : theme ? applyTheme(raw, theme) : raw, theme, `${p.kind}:i`);
      await mark("render");
      png = await renderPng(env, html);
      await mark("quality check (Gemini)");
      // A copy for one platform (":ig", ":fb", ":tiktok"): the original already passed the check.
      const qa = /:(ig|fb|tiktok)$/.test(p.key) ? { ok: true as const, note: "copy of a checked post", problems: [] as string[], fix: undefined } : await checkImage(env, png, p.context);
      if (qa.ok) { note = qa.note ?? ""; break; }
      note = qa.problems.join("; ");
      if (qa.fix === "drop_photo" && usePhoto) { usePhoto = false; png = null; continue; }
      png = null;
      break;
    }
    if (!png) {
      await setStatus(env, p.id, "failed", { error: `quality check failed: ${note}` });
      return;
    }
    const imageKey = await saveImage(env, p.key, png);
    // Captions are written while the video is being recorded (saves 10-60 s per post).
    const captions = writeCaptions(env, p.kind, p.context);
    captions.catch(() => {}); // awaited below; this only stops an early failure from crashing the run
    // Every post also gets an animated video (Reels / TikTok). If it fails, the image is used.
    let video: Buffer | undefined, videoKey: string | null = null;
    if (tt2 || wantsVideo(env, p.kind, data)) {
      await mark("video");
      try {
        const theme = await (tt2 ? tt2Theme(env) : themeFor(env, p.kind, p.template_id));
        const v = await buildVideo(env, p.kind, data, usePhoto, p.key);
        // Hook: start after the opening green wipe, so the first frame already shows the post. Plus our own music.
        const secs = Math.round(v.seconds);
        const music = v.audio ?? (env.VIDEO_MUSIC === "off" ? undefined : musicWav(secs, hashSeed(p.key), p.kind === "goal" ? "goal" : "normal", tt2 ? "b" : "a"));
        const vhtml = v.final ? v.html : applyEdits(tt2 ? footvora(applyTheme(v.html, theme ?? ALT_THEME)) : theme ? applyTheme(v.html, theme) : v.html, theme, `${p.kind}:v`);
        video = await recordVideo(vhtml, secs, v.fps ?? 30, 1080, 1920, { skip: v.final ? 0 : HOOK_SKIP, music });
        videoKey = `video/${p.key.replace(/[^a-zA-Z0-9_-]/g, "_")}.mp4`;
        await env.MEDIA.put(videoKey, video, { httpMetadata: { contentType: "video/mp4" } });
      } catch (e) {
        // Rule (owner, 6 Dec): a post meant as a video is never sent as a picture. The post is made again from the
        // start (up to 3 tries); after that it fails and the owner is told.
        throw new Error(`video failed (never posted as a picture): ${String(e).slice(0, 300)}`);
      }
    }
    await mark("captions (Gemini)");
    const cap = await captions;
    if (p.kind === "quiz") for (const r of data.rounds ?? [data]) hideAnswer(cap, r.player?.name ?? "");
    await mark("publish");
    // Goal filter: a goal with a doubtful score, or found too late, is kept for the dashboard instead of auto-publishing.
    const problem = p.kind === "goal" && !tt2 ? await goalProblem(env, p.id, p.key, data) : null;
    if (problem) {
      await setStatus(env, p.id, "held", { image_key: imageKey, caption_ku: cap.ku, caption_ar: cap.ar, caption_en: cap.en, hashtags: cap.hashtags.join(" "), quality_note: problem, error: null, video_key: videoKey });
      return;
    }
    await setStatus(env, p.id, "ready", { image_key: imageKey, caption_ku: cap.ku, caption_ar: cap.ar, caption_en: cap.en, hashtags: cap.hashtags.join(" "), quality_note: note || null, error: null, video_key: videoKey });

    if (env.AUTO_PUBLISH === "true") {
      // Re-read status: the dashboard may have stopped it meanwhile.
      const cur = await env.DB.prepare("SELECT status FROM posts WHERE id = ?").bind(p.id).first<{ status: string }>();
      if (cur?.status !== "ready") return;
      if (tt2) {
        if (!video) { await setStatus(env, p.id, "failed", { error: "second TikTok account needs the video, and the video failed" }); return; }
        if ((await tt2Gate(env, p.publish_at)) !== "ok") { await setStatus(env, p.id, "ready", { error: "waiting for the second TikTok's limits" }); return; }
        const results = await publishTikTok2(env, video, englishCaption(cap));
        const ok = results.some((r) => r.ok);
        if (ok) await recordSent(env, "tt2", p.id, results[0].id ?? "");
        await setStatus(env, p.id, ok ? "published" : "failed", { results: JSON.stringify(results), error: ok ? null : results[0]?.error ?? "failed" });
        if (ok) await dropVideo(env, p.id, videoKey);
        return;
      }
      if (await tiktokSpacingWait(env, p.kind, data, new Date().toISOString())) { await setStatus(env, p.id, "ready", { error: "waiting for TikTok spacing (25 minutes)" }); return; }
      let igWas: "ok" | "wait" | "cap" = "ok";
      const results = await publish(env, Buffer.from(png), joinCaption(cap), video, { only: data.only, fbReel: await reelAllowed(env, p.kind), tiktok: await tiktokAllowed(env, p.kind, data, new Date().toISOString()), fb: await fbAllowed(env, p.kind, data), ig: (igWas = await igState(env, p.kind, data)) === "ok", videoOnly: videoOnly(p.kind, data), igCaption: instagramCaption(cap), ...(await igFormats(env, p.kind, data)) });
      const ok = results.some((r) => r.ok);
      await recordMain(env, p.id, results);
      await tiktokLater(env, p, results);
      const later = await missedLater(env, p, results, igWas).catch((e) => { console.warn("missed platform later:", String(e)); return false; });
      await igBlocked(env, results);
      if (!ok && copy && p.attempts + 1 < 3 && results.some((r) => /request limit|too many|temporar|timeout|processing/i.test(r.error ?? ""))) {
        // A late copy that hit a passing limit again: another go in an hour (stopped by the freshness check when too old).
        await setStatus(env, p.id, "queued", { results: JSON.stringify(results), error: `again later: ${results[0]?.error ?? ""}`.slice(0, 300) });
        await env.DB.prepare("UPDATE posts SET publish_at = now() + interval '60 minutes' WHERE id = ?").bind(p.id).run();
        return;
      }
      await setStatus(env, p.id, ok ? "published" : later ? "stopped" : results.length ? "failed" : "stopped", { results: JSON.stringify(results), error: ok ? null : later ? LATER : results.length ? "all platforms failed" : "daily limits reached on every platform" });
      if (ok) await dropVideo(env, p.id, videoKey);
      if (ok) await copyToTikTok2(env, p, results);
    }
  } catch (e) {
    const retry = p.attempts + 1 < 3;
    await setStatus(env, p.id, retry ? "queued" : "failed", { error: `${stage}: ${String(e)}`.slice(0, 500) });
    if (!retry && stage === "video") await alert(env, `video:${p.id}`, `Post #${p.id} (${p.kind}): the video failed 3 times, so it was not posted: ${String(e).slice(0, 200)}`, 6).catch(() => {});
  }
}

/**
 * Checks a goal post against the other goal posts of the same match. Returns the reason to hold it, or null.
 * - the scoring side must have at least 1 goal in the score;
 * - no other goal post of this match may show the same score;
 * - scores must go up with the minute (an earlier goal cannot show a higher total);
 * - a goal found more than 20 minutes after it happened is held (out of date for the feed).
 */
async function goalProblem(env: Env, id: number, key: string, data: any): Promise<string | null> {
  const m = data?.match, ev = data?.event;
  if (!m || !ev) return null;
  const h = Number(m.homeGoals), a = Number(m.awayGoals);
  if (!Number.isFinite(h) || !Number.isFinite(a)) return "score missing";
  if ((ev.team === "away" ? a : h) < 1) return `score ${h}-${a} does not count this goal for the scoring side`;
  const matchId = String(m.id ?? ev.matchId ?? "");
  const { results } = await env.DB.prepare(
    "SELECT id, data FROM posts WHERE kind = 'goal' AND id <> ? AND key LIKE ? AND status NOT IN ('stopped','failed') AND created_at > now() - interval '1 day'",
  ).bind(id, `goal:${matchId}:%`).all<{ id: number; data: string }>();
  for (const o of results) {
    try {
      const d = JSON.parse(o.data);
      const oh = Number(d.match?.homeGoals), oa = Number(d.match?.awayGoals), om = Number(d.event?.minute ?? 0);
      if (oh === h && oa === a) return `same score ${h}-${a} as post #${o.id}`;
      const min = Number(ev.minute ?? 0);
      if (om < min && oh + oa >= h + a) return `post #${o.id} (minute ${om}) already shows ${oh}-${oa}`;
      if (om > min && oh + oa <= h + a) return `post #${o.id} (minute ${om}) shows ${oh}-${oa}, not later than this one`;
    } catch { /* ignore unreadable rows */ }
  }
  const kick = Date.parse(m.kickoff);
  const minute = Number(ev.minute ?? 0);
  if (Number.isFinite(kick) && minute > 0) {
    const happened = kick + (minute + (minute > 45 ? 17 : 0)) * 60e3;
    const late = (Date.now() - happened) / 60e3;
    if (late > 20) return `found ${Math.round(late)} minutes after the goal: check before posting`;
  }
  void key;
  return null;
}

/** The template chosen for this post, else the newest active template for its kind, else the built-in design. */
/** The two accounts never share designs: FOOTVORA templates (theme._skin = "footvora") are only for the second TikTok account. */
const isFootvora = (t: unknown) => (t as { _skin?: string } | null)?._skin === "footvora";
async function themeFor(env: Env, kind: string, templateId: number | null): Promise<unknown | null> {
  const row = templateId
    ? await env.DB.prepare("SELECT theme FROM templates WHERE id = ?").bind(templateId).first<{ theme: string }>()
    : await env.DB.prepare("SELECT theme FROM templates WHERE active AND theme NOT LIKE '%\"_skin\":\"footvora\"%' AND (kinds = 'all' OR ',' || kinds || ',' LIKE ?) ORDER BY updated_at DESC LIMIT 1").bind(`%,${kind},%`).first<{ theme: string }>();
  if (!row) return null;
  try { const t = JSON.parse(row.theme); return isFootvora(t) ? null : t; } catch { return null; }
}

/**
 * Instagram: the same plan as Facebook (the API's hard limit is 100 posts in 24 hours, and near it Instagram blocks the
 * account with "User is performing too many actions"): at most IG_PER_DAY posts in 24 hours (default 40), plus up to
 * 6 more kept for the long videos, the quiz and the fixtures. After a block: 3 hours' rest.
 */
/** Instagram now? "ok"; "wait" = paused by Meta or too soon after the last post (try again later); "cap" = the day's number is used. */
export type IgFormat = "reel" | "post" | "story";
/** Instagram content mix (owner, 7 Dec; numbers on the dashboard, Accounts > Instagram):
 * Reels = the animated videos (comparison, quiz, roundups, topic, big match), always real video;
 * Posts = news (with the person's photo) and big matches only; Stories = everything else (other results, goals,
 * line-ups, tables...) plus a story of every new post. A post that finds the posts full becomes a story. */
export function igWantedFormat(env: Env, kind: string, data?: any): IgFormat {
  if (videoOnly(kind, data)) return "reel";
  const big = Boolean(data?.match?.home?.name) && matchRank(env, data.match) >= 20;
  if (kind === "news" || (["fulltime", "preview"].includes(kind) && big)) return "post";
  return "story";
}
export async function igUsedToday(env: Env): Promise<Record<IgFormat, number> & { last: number }> {
  const r = await env.DB.prepare(
    "SELECT COUNT(*) FILTER (WHERE e->>'id' LIKE 'reel:%')::int AS reel, COUNT(*) FILTER (WHERE e->>'id' LIKE 'story:%')::int AS story, "
    + "COUNT(*) FILTER (WHERE e->>'id' NOT LIKE 'reel:%' AND e->>'id' NOT LIKE 'story:%')::int AS post, MAX(p.updated_at) AS last "
    + "FROM posts p, jsonb_array_elements(p.results::jsonb) e WHERE p.updated_at > ? AND p.results LIKE '[%' AND e->>'platform' = 'instagram' AND e->>'ok' = 'true'",
  ).bind(dayStart(env)).first<{ reel: number; story: number; post: number; last: string | Date | null }>();
  return { reel: r?.reel ?? 0, post: r?.post ?? 0, story: r?.story ?? 0, last: r?.last ? new Date(r.last).getTime() : 0 };
}
export function igLimits(env: Env): Record<IgFormat, number> {
  const p = accountPlan(env).instagram;
  return { reel: p.reels ?? 3, post: p.posts ?? 5, story: p.stories ?? 10 };
}
/** Which Instagram format this post gets now, or null when its place for today is used up. */
export async function igFormat(env: Env, kind: string, data?: any): Promise<IgFormat | null> {
  const want = igWantedFormat(env, kind, data), used = await igUsedToday(env), lim = igLimits(env);
  if (used[want] < lim[want]) return want;
  if (want === "post" && used.story < lim.story) return "story";
  return null;
}

/** The format for publish(), and whether a new post also goes to the stories (when stories have room). */
async function igFormats(env: Env, kind: string, data: any): Promise<{ igFormat?: IgFormat; igStoryToo?: boolean }> {
  const f = await igFormat(env, kind, data);
  if (!f) return {};
  const used = await igUsedToday(env);
  return { igFormat: f, igStoryToo: f === "post" && used.story < igLimits(env).story };
}

export async function igState(env: Env, kind: string, data?: any): Promise<"ok" | "wait" | "cap"> {
  if (!takes(env, "instagram", kind)) return "cap"; // not chosen for Instagram (dashboard, Accounts)
  const until = await getState(env, "ig_paused_until");
  if (until && Date.parse(until) > Date.now()) return "wait";
  // Meta's hourly budget for the app nearly used (seen on the last answer, under 20 minutes ago): wait instead of failing.
  if (metaUsage >= 90 && Date.now() - metaUsageAt < 20 * 60e3) return "wait";
  // Never in bursts (5 Dec block came after many posts close together): 6 minutes between Instagram posts.
  const used = await igUsedToday(env);
  if (used.last && Date.now() - used.last < 6 * 60e3) return "wait";
  return (await igFormat(env, kind, data)) ? "ok" : "cap";
}
async function igAllowed(env: Env, kind: string, data?: any): Promise<boolean> {
  return (await igState(env, kind, data)) === "ok";
}
async function igBlocked(env: Env, results: { platform: string; ok: boolean; error?: string }[]) {
  // Facebook's anti-spam limit on the Page's videos ("We limit how often you can post", 6-7 Dec): no video uploads
  // for 12 hours (each try makes it last longer); pictures go on as usual.
  if (results.some((x) => x.platform === "facebook" && !x.ok && /limit how often you can post/i.test(x.error ?? ""))) {
    await setState(env, "fb_video_paused_until", new Date(Date.now() + 12 * 3600e3).toISOString());
    console.warn("facebook: video uploads paused 12 hours (Facebook spam limit)");
  }
  const r = results.find((x) => x.platform === "instagram" && !x.ok && /too many actions|action is blocked|rate limit|request limit/i.test(x.error ?? ""));
  if (!r) return;
  // Code 4 / 2207051 ("We restrict certain activity to protect our community", shown as "Application request limit
  // reached"): Instagram's anti-spam restriction on the account, not a call limit. Every new try makes it last
  // longer, so Instagram rests 12 hours. Meta's hourly call limit for the app: 1 hour; other blocks: 3 hours.
  const spam = /2207051/.test(r.error ?? "");
  const until = new Date(Date.now() + (spam ? 12 : /request limit/i.test(r.error ?? "") ? 1 : 3) * 3600e3).toISOString();
  await setState(env, "ig_paused_until", until);
  await alert(env, "ig_block", `Instagram is limiting the account (too many posts). Instagram paused until ${until}; Facebook and TikTok go on.`, 6).catch(() => {});
}

/**
 * Facebook schedule. Videos: Facebook takes 30 API reels a Page in a moving 24 hours (Reels Publishing API limit),
 * shared out by importance: long videos up to 30; results/previews/player of the match/quiz/fixtures/standings/
 * top scorers/lineups up to 28;
 * goals up to 12 of their own (total under 26); news up to 8 of its own (total under 26); the rest up to 14.
 * After that a post goes to Facebook as a picture.
 * All posts: Facebook gives no number for pictures, but many posts a day from an API look like spam and lower
 * the reach of every post, so the Page takes at most FB_PER_DAY posts in 24 hours (default 40).
 * The long videos, the quiz and the fixtures always get a place (up to 6 more).
 */
const LONG_KINDS = new Set(["news_roundup", "results_roundup", "breakdown"]);
/** Long videos: never posted as a still picture when the video fails (the 3-round quiz, the comparison, the roundups). */
const videoOnly = (kind: string, data: any) => LONG_KINDS.has(kind) || kind === "breakdown" || kind === "compare" || kind === "bigmatch" || kind === "topic" || (kind === "quiz" && Boolean(data?.rounds));

/**
 * Still worth posting? Used for a late copy on one platform. Goals never (minutes old is already late);
 * match posts before kick-off only (polls, previews, lineups); full time / player of the match 3 hours;
 * news 6 hours; the long daily videos and the rest 8 hours.
 */
export function stillFresh(kind: string, data: any, createdAt: string | Date): boolean {
  const age = Date.now() - new Date(createdAt).getTime();
  if (kind === "goal") return false;
  if (["poll", "preview", "lineups"].includes(kind)) return Boolean(data?.match?.kickoff) && Date.parse(data.match.kickoff) > Date.now() + 5 * 60e3;
  if (["fulltime", "potm"].includes(kind)) return age < 3 * 3600e3;
  if (kind === "news") return age < 6 * 3600e3;
  return age < 8 * 3600e3;
}

/**
 * A post that missed Instagram (Meta's hourly limit, a processing error, the 6-minute gap, a pause) or failed on
 * Facebook gets a copy for just that platform, sent later while it is still fresh (checked again before sending).
 * A platform left out because its daily number was used is not copied.
 */
/** Returns true when a copy for later was queued (the post is then not a failure yet). */
export async function missedLater(env: Env, p: { key: string; kind: string; data: string; context: string }, results: { platform: string; ok: boolean }[], igWas: "ok" | "wait" | "cap"): Promise<boolean> {
  const data = JSON.parse(p.data);
  if (data.only || p.key.startsWith("tt2:") || p.kind === "goal") return false;
  let queued = false;
  const ig = results.find((r) => r.platform === "instagram");
  const until = Date.parse((await getState(env, "ig_paused_until")) ?? "") || 0;
  if (until < Date.now() + 2 * 3600e3 && ((ig && !ig.ok) || (!ig && igWas === "wait"))) {
    await enqueue(env, p.kind as PostKind, `${p.key}:ig`, { ...data, only: ["instagram"] }, p.context, new Date(Math.max(Date.now() + 15 * 60e3, until + 2 * 60e3)));
    queued = true;
  }
  // A long video (never sent as a picture) that missed Facebook only because of the Facebook video pause goes there
  // when the pause ends, while it is still fresh (6 hours). 7 Dec: the news roundup tried again 20 minutes later,
  // inside the 12-hour pause, and failed twice.
  const fbVideoUntil = Date.parse((await getState(env, "fb_video_paused_until")) ?? "") || 0;
  if (videoOnly(p.kind, data) && !results.some((r) => r.platform === "facebook" && r.ok) && takes(env, "facebook", p.kind)
    && fbVideoUntil > Date.now() && fbVideoUntil < Date.now() + 6 * 3600e3) {
    // 20 minutes between them, so Facebook does not limit the videos again.
    const waiting = Number((await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE key LIKE '%:fb' AND status = 'queued' AND publish_at > ?").bind(new Date(fbVideoUntil).toISOString()).first<{ n: number }>())?.n ?? 0);
    await enqueue(env, p.kind as PostKind, `${p.key}:fb`, { ...data, only: ["facebook"] }, p.context, new Date(fbVideoUntil + 5 * 60e3 + 20 * 60e3 * waiting));
    queued = true;
  } else if (results.some((r) => r.platform === "facebook" && !r.ok) && !(videoOnly(p.kind, data) && fbVideoUntil > Date.now())) {
    await enqueue(env, p.kind as PostKind, `${p.key}:fb`, { ...data, only: ["facebook"] }, p.context, new Date(Date.now() + 20 * 60e3));
    queued = true;
  }
  return queued;
}
const FB_ALWAYS = new Set([...LONG_KINDS, "quiz", "compare", "fixtures"]);
const fbCount = (env: Env, kind: string, like: string) => env.DB.prepare(`SELECT COUNT(*)::int AS n, COUNT(*) FILTER (WHERE kind = ?)::int AS k FROM posts WHERE updated_at > ? AND results LIKE '${like}'`).bind(kind, dayStart(env)).first<{ n: number; k: number }>();
async function reelAllowed(env: Env, kind = ""): Promise<boolean> {
  if (Date.parse((await getState(env, "fb_video_paused_until")) ?? "") > Date.now()) return false;
  const r = await fbCount(env, kind, '%"platform":"facebook","ok":true,"id":"reel:%');
  const n = r?.n ?? 0, k = r?.k ?? 0;
  if (LONG_KINDS.has(kind)) return n < 30;
  if (["fulltime", "preview", "potm", "quiz", "compare", "fixtures", "standings", "scorers", "assists", "lineups"].includes(kind)) return n < 28;
  if (kind === "news") return n < 26 && k < 10;
  if (kind === "goal") return n < 26 && k < 12;
  return n < 14;
}
/** Posts that always get a place: the roundups, quiz, fixtures, and every post of a tier-1 club's match. */
function priority(env: Env, kind: string, data: any): boolean {
  return FB_ALWAYS.has(kind) || (Boolean(data?.match?.home?.name) && matchRank(env, data.match) >= 20);
}
async function fbAllowed(env: Env, kind = "", data?: any): Promise<boolean> {
  if (!takes(env, "facebook", kind)) return false; // not chosen for Facebook (dashboard, Accounts)
  const cap = Math.max(10, Math.min(80, Number(env.FB_PER_DAY) || 40));
  // Owner's rule (6 Dec): the dashboard number is never passed, not even for tier-1 clubs or the daily videos.
  const r = await fbCount(env, kind, '%"platform":"facebook","ok":true%');
  if ((r?.n ?? 0) >= cap) return false;
  // The last places of the number are kept for tier-1 clubs and the daily videos.
  if (!priority(env, kind, data) && (r?.n ?? 0) >= cap - Math.min(5, Math.floor(cap / 4))) return false;
  if (kind === "news") return (r?.k ?? 0) < (Number(env.NEWS_PER_DAY) || 20);
  return true;
}

/** A published video is not needed any more (keeps the free database small). */
async function dropVideo(env: Env, id: number, key: string | null) {
  if (!key) return;
  await env.DB.prepare("DELETE FROM files WHERE key = ?").bind(key).run();
  await env.DB.prepare("UPDATE posts SET video_key = NULL WHERE id = ?").bind(id).run();
}

/** The animated version of a post (same data and images as the picture). */
export async function buildVideo(env: Env, kind: string, d: any, usePhoto: boolean, seed: string): Promise<VideoPage> {
  const logo = await brandLogo(env);
  const base = async (crestTeams: Team[], bg: Parameters<typeof backdrop>[2], word?: string): Promise<Assets> => ({
    logo, crests: await crests(env, crestTeams), variant: variantOf(seed), word,
    backdrop: await backdrop(env, seed, bg).catch((e) => { console.warn("backdrop failed:", String(e)); return undefined; }),
  });
  // Yalla 90's long videos are narrated (voice-over, captions in time with it, moving visuals): TikTok's Creator
  // Rewards refused "slides" (owner approved the new format, 8 Dec). FOOTVORA keeps its own videos. If the voice
  // cannot be made (after its own retries), the video is made the old way so the post still goes out, and the owner
  // is told.
  if (NARRATED.has(kind) && !seed.startsWith("tt2:") && process.env.NARRATED_VIDEOS !== "off") {
    try { return await narratedFor(env, kind, d, seed, logo); } catch (e) {
      console.warn(`narrated ${kind} failed, old video instead:`, String(e).slice(0, 300));
      await alert(env, `narrated:${kind}`, `The ${kind.replace("_", " ")} video was made without the voice-over today (${String(e).slice(0, 160)}). It was still posted.`, 12).catch(() => {});
    }
  }
  switch (kind) {
    case "breakdown": {
      const { breakdownVideo } = await import("./graphics/breakdown");
      const { FV_LOGO_URI } = await import("./graphics/footvora");
      const fv = seed.startsWith("tt2:");
      return breakdownVideo(env, d, fv, async (m) => { const c = await crests(env, [m.home, m.away]); return { home: c[m.home.id], away: c[m.away.id] }; }, fv ? FV_LOGO_URI : logo);
    }
    case "goal": {
      const m: Match = d.match, e: MatchEvent = d.event;
      const side = e.type === "own_goal" ? (e.team === "home" ? m.away : m.home) : e.team === "home" ? m.home : m.away;
      const a = await base([m.home, m.away], { player: e.type === "own_goal" ? undefined : e.player, playerTeam: side.name, teams: [side.name], alwaysPlayer: true }, side.name);
      return { html: goalVideoHtml(m, e, a), seconds: VIDEO_SECONDS };
    }
    case "fulltime": {
      const m: Match = d.match, goals: MatchEvent[] = d.goals;
      // noPlayer: a club/stadium photo instead of a player (set by hand when the player photo was wrong).
      const star = d.noPlayer ? null : topScorerOfWinner(m, goals);
      const winner = m.homeGoals > m.awayGoals ? m.home : m.awayGoals > m.homeGoals ? m.away : null;
      const a = await base([m.home, m.away], { player: star?.player, playerTeam: star ? (star.team === "home" ? m.home.name : m.away.name) : undefined, teams: winner ? [winner.name] : [m.home.name, m.away.name] }, winner?.name ?? "DRAW");
      let stats: MatchStats | null = d.stats ?? null;
      if (!stats && !(await quotaUsedUp(env))) {
        const id = await apiFootballId(env, m).catch(() => null);
        if (id) stats = await matchStats(env, id).catch((e) => { console.warn("match stats failed:", String(e)); return null; });
      }
      return fulltimeVideo(m, goals, d.potm, a, stats ?? undefined);
    }
    case "fixtures": {
      const ms: Match[] = d.matches;
      const label = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(d.date + "T12:00:00Z"));
      return fixturesVideo(label, ms, env.TIMEZONE, await base(ms.flatMap((m) => [m.home, m.away]), { teams: ms.slice(0, 4).map((m) => m.home.name) }, "MATCHDAY"));
    }
    case "standings": {
      const rows: StandingRow[] = d.rows;
      return standingsVideo(d.leagueName ?? d.league, rows, await base(rows.slice(0, 10).map((r) => r.team), { teams: rows.slice(0, 3).map((r) => r.team.name) }, d.leagueName ?? "TABLE"));
    }
    case "scorers":
    case "assists": {
      const rows: LeaderRow[] = d.rows;
      const a = await base([], { player: rows[0]?.player, playerTeam: rows[0]?.team.name, teams: rows[0] ? [rows[0].team.name] : [] }, rows[0]?.player.name.split(" ").pop());
      if (usePhoto && rows[0]) a.photo = await playerPhoto(env, rows[0].player, rows[0].team.name);
      if (a.photo && a.backdrop?.src === a.photo) a.backdrop = undefined; // shown in the #1 card already
      return leadersVideo(d.leagueName ?? d.league, kind === "scorers" ? "TOP SCORERS" : "TOP ASSISTS", rows, a);
    }
    case "potm": {
      const m: Match = d.match, best = d.players[0];
      const a = await base([m.home, m.away, ...d.players.map((p: any) => p.team)], { teams: [best.team.name] }, best.player.name.split(" ").pop());
      if (usePhoto) a.photo = await playerPhoto(env, best.player, best.team.name);
      return potmVideo(m, d.players, a);
    }
    case "preview": {
      const m: Match = d.match;
      return previewVideo(m, d.prediction, env.TIMEZONE, await base([m.home, m.away], { teams: [m.home.name, m.away.name] }, `${m.home.short} VS ${m.away.short}`));
    }
    case "topic": {
      const t: TopicData = d;
      const a = await base(t.subject ? [t.subject] : [], { teams: t.subject ? [t.subject.name] : [] }, t.subject?.short ?? "TOPIC");
      return topicVideo(t, a);
    }
    case "question": {
      const q: QuestionData = d;
      const a = await base(q.club ? [q.club] : [], { teams: q.club ? [q.club.name] : [] }, q.club?.short ?? "?");
      return questionVideo(q, a);
    }
    case "bigmatch": {
      const m: Match = d.match;
      return bigMatchVideo(d, env.TIMEZONE, await base([m.home, m.away], { teams: [m.home.name, m.away.name] }, `${m.home.short} VS ${m.away.short}`));
    }
    case "quiz": {
      if (d.rounds) {
        const q: QuizRoundsData = d;
        const a = await base(q.rounds.map((r) => r.team), {}, "QUIZ");
        a.photos = await Promise.all(q.rounds.map((r) => playerPhotoCredit(env, r.player, r.team.name)));
        a.backdrop = undefined; // nothing behind that could give an answer away
        return quizRoundsVideo(q, a);
      }
      const q: QuizData = d;
      const a = await base([q.team], { teams: [q.leagueName] }, "QUIZ");
      a.photo = await playerPhoto(env, q.player, q.team.name);
      a.backdrop = undefined; // the photo is the silhouette: no background photo that could give the answer away
      return quizVideo(q, a);
    }
    case "compare": {
      const c: CompareData = d;
      const a = await base([c.a.team, c.b.team], {}, "VS");
      a.photos = [await playerPhotoCredit(env, c.a.player, c.a.team.name), await playerPhotoCredit(env, c.b.player, c.b.team.name)];
      a.backdrop = undefined;
      return compareVideo(c, a);
    }
    case "news": {
      // The person of the story (player or coach) big; else the club's crest over a club/stadium photo.
      const club = await teamByName(env, d.club ?? "");
      const a = await base(club ? [club] : [], { teams: d.club ? [d.club] : [] }, d.club || "NEWS");
      if (d.player) {
        const p = await playerPhotoCredit(env, { name: d.player }, d.club ?? "");
        // The person full screen as the background (same look as before, with the photo credit).
        if (p) { a.backdrop = { src: p.src, credit: p.credit, player: true }; return newsVideo(d.headline, d.source, a, undefined, tierOf(d.tier)); }
      }
      return newsVideo(d.headline, d.source, a, club ? a.crests[club.id] : undefined, tierOf(d.tier));
    }
    case "lineups": {
      const m: Match = d.match, ls: Lineup[] = d.lineups;
      return lineupsVideo(m, ls, env.TIMEZONE, await base(ls.map((l) => l.team), { teams: [m.home.name, m.away.name] }, `${m.home.short} VS ${m.away.short}`));
    }
    case "results_roundup": {
      const items: RoundupMatch[] = d.items;
      const label = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(d.date + "T12:00:00Z"));
      // Each match scene gets the photo of its star (top scorer of the winner, else first scorer), else a club photo.
      for (const [i, it] of items.entries()) {
        const star = topScorerOfWinner(it.match, it.goals) ?? it.goals.find((g) => g.type !== "own_goal");
        const team = star ? (star.team === "home" ? it.match.home : it.match.away) : it.match.homeGoals >= it.match.awayGoals ? it.match.home : it.match.away;
        (it as any).photo = await backdrop(env, `${seed}:m${i}`, { player: star?.player, playerTeam: team.name, teams: [team.name], alwaysPlayer: true }).catch(() => undefined);
      }
      return (seed.startsWith("tt2:") ? resultsRoundupVideoB : resultsRoundupVideo)(label, items, { logo, crests: await crests(env, items.flatMap((x) => [x.match.home, x.match.away])), variant: variantOf(seed) });
    }
    case "news_roundup": {
      const label = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(d.date + "T12:00:00Z"));
      // Every story gets its own photo (player or club), each picked like a single post's background.
      const stories = [];
      for (const [i, s] of (d.stories as any[]).entries()) {
        const photo = await backdrop(env, `${seed}:${i}`, { player: s.player ? { name: s.player } : undefined, playerTeam: s.club ?? "", teams: s.club ? [s.club] : [] }).catch(() => undefined);
        stories.push({ headline: s.headline, summary: s.summary, source: s.source, photo });
      }
      return (seed.startsWith("tt2:") ? newsRoundupVideoB : newsRoundupVideo)(label, stories, { logo, crests: {}, variant: variantOf(seed) });
    }
    default:
      throw new Error(`no video for ${kind}`);
  }
}

const LATER = "no platform could take it now (paused); copies are queued for when they can";
const NARRATED = new Set(["results_roundup", "news_roundup", "compare"]);
const dateLabel = (env: Env, day: string) => new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(day + "T12:00:00Z"));

async function narratedFor(env: Env, kind: string, d: any, seed: string, logo: string): Promise<VideoPage> {
  switch (kind) {
    case "results_roundup": {
      const items: NarratedMatch[] = (d.items as RoundupMatch[]).map((x) => ({ match: x.match, goals: x.goals ?? [] }));
      // Match numbers (possession, shots, xG) for the 4 told in detail: 1 API-Football request each, when there is quota.
      for (const it of items.slice(0, 4)) {
        if (await quotaUsedUp(env)) break;
        const id = await apiFootballId(env, it.match).catch(() => null);
        if (id) it.stats = await matchStats(env, id).catch(() => null);
      }
      const c = await crests(env, items.flatMap((x) => [x.match.home, x.match.away]));
      return narratedVideo(await resultsNarrated(env, items, c, dateLabel(env, d.date)), logo, seed);
    }
    case "news_roundup": {
      const stories = [];
      for (const [i, s] of (d.stories as any[]).slice(0, 4).entries()) {
        const photo = await backdrop(env, `${seed}:${i}`, { player: s.player ? { name: s.player } : undefined, playerTeam: s.club ?? "", teams: s.club ? [s.club] : [], alwaysPlayer: true }).catch(() => undefined);
        stories.push({ headline: s.headline, summary: s.summary, source: s.source, photo });
      }
      return narratedVideo(await newsNarrated(env, stories, dateLabel(env, d.date), sourceLabel), logo, seed);
    }
    case "compare": {
      const c: CompareData = d;
      const photos = [await playerPhotoCredit(env, c.a.player, c.a.team.name), await playerPhotoCredit(env, c.b.player, c.b.team.name)];
      return narratedVideo(await compareNarrated(env, { a: c.a, b: c.b, photos, crests: await crests(env, [c.a.team, c.b.team]), cats: compareCategories(c) }), logo, seed);
    }
  }
  throw new Error(`no narrated video for ${kind}`);
}

export async function crests(env: Env, teams: Team[]) {
  const out: Record<string, string | undefined> = {};
  for (const t of teams) out[t.id] = await teamLogo(env, t);
  return out;
}

export async function buildHtml(env: Env, kind: string, d: any, usePhoto: boolean, seed = ""): Promise<string> {
  const logo = await brandLogo(env);
  // Club or stadium photo, pattern and big word behind posts that have no player photo (same choice as the video).
  const back = async (teams: string[], word?: string) => ({ variant: variantOf(seed), word,
    backdrop: await backdrop(env, seed, { teams }).catch(() => undefined) });
  switch (kind) {
    case "breakdown": {
      // Picture / cover: the last frame (the match numbers), without voice or character calls.
      const B = await import("./graphics/breakdown");
      const m: Match = d.match, events = B.breakdownEvents(m, d.goals);
      const c = await crests(env, [m.home, m.away]);
      const page = B.breakdownHtml({ match: m, events, hook: "", lines: [], outro: "", question: "Who was the man of the match?" }, { home: c[m.home.id], away: c[m.away.id] }, logo, {}, seed.startsWith("tt2:"));
      return page.replace("</head>", "<style>*{animation-delay:-64.5s!important;animation-play-state:paused!important}</style></head>");
    }
    case "goal": {
      const m: Match = d.match, e: MatchEvent = d.event;
      const a: Assets = { logo, crests: await crests(env, [m.home, m.away]) };
      if (usePhoto) a.photo = await playerPhoto(env, e.player, e.team === "home" ? m.home.name : m.away.name);
      if (!a.photo) Object.assign(a, await back([e.team === "home" ? m.home.name : m.away.name]));
      return goalTemplate(m, e, a);
    }
    case "fulltime": {
      const m: Match = d.match, goals: MatchEvent[] = d.goals;
      const a: Assets = { logo, crests: await crests(env, [m.home, m.away]) };
      const star = d.noPlayer ? null : topScorerOfWinner(m, goals);
      if (usePhoto && star) a.photo = await playerPhoto(env, star.player, star.team === "home" ? m.home.name : m.away.name);
      if (!a.photo) Object.assign(a, await back([m.home.name, m.away.name]));
      return fulltimeTemplate(m, goals, d.potm, a);
    }
    case "fixtures": {
      const ms: Match[] = d.matches;
      const label = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(d.date + "T12:00:00Z"));
      return fixturesTemplate(label, ms, env.TIMEZONE, { logo, crests: {}, ...(await back(ms.slice(0, 4).map((m) => m.home.name), "MATCHDAY")) });
    }
    case "standings": {
      const rows: StandingRow[] = d.rows;
      return standingsTemplate(rows[0] ? d.leagueName ?? d.league : "", rows, { logo, crests: await crests(env, rows.slice(0, 10).map((r) => r.team)), ...(await back(rows.slice(0, 3).map((r) => r.team.name), d.leagueName)) });
    }
    case "scorers":
    case "assists": {
      const rows: LeaderRow[] = d.rows;
      const a: Assets = { logo, crests: {} };
      if (usePhoto && rows[0]) a.photo = await playerPhoto(env, rows[0].player, rows[0].team.name);
      if (!a.photo) Object.assign(a, await back(rows[0] ? [rows[0].team.name] : [], rows[0]?.player.name.split(" ").pop()));
      return leadersTemplate(d.leagueName ?? d.league, kind === "scorers" ? "TOP SCORERS" : "TOP ASSISTS", rows, a);
    }
    case "potm": {
      const m: Match = d.match, best = d.players[0];
      const a: Assets = { logo, crests: await crests(env, [m.home, m.away, best.team]), ...(await back([best.team.name], best.player.name.split(" ").pop())) };
      if (usePhoto) a.photo = await playerPhoto(env, best.player, best.team.name);
      return potmVideo(m, d.players, a, true).html;
    }
    case "topic": {
      const t: TopicData = d;
      const a: Assets = { logo, crests: t.subject ? await crests(env, [t.subject]) : {}, ...(await back(t.subject ? [t.subject.name] : [], t.subject?.short)) };
      return topicVideo(t, a, true).html;
    }
    case "question": {
      // Picture post / cover: the video's last frame.
      const q: QuestionData = d;
      const a: Assets = { logo, crests: q.club ? await crests(env, [q.club]) : {}, ...(await back(q.club ? [q.club.name] : [], q.club?.short)) };
      return questionVideo(q, a).html.replace("</head>", "<style>*{animation-delay:-60s!important;animation-play-state:paused!important}.qc{top:200px}.qq{top:520px}.qo{top:930px}.qa{top:1190px}.foot{display:none}</style></head>");
    }
    case "preview":
    case "bigmatch": {
      const m: Match = d.match;
      return previewVideo(m, d.prediction, env.TIMEZONE, { logo, crests: await crests(env, [m.home, m.away]), ...(await back([m.home.name, m.away.name])) }, true).html;
    }
    case "poll": {
      const m: Match = d.match;
      return pollTemplate(m, env.TIMEZONE, { logo, crests: await crests(env, [m.home, m.away]), ...(await back([m.home.name, m.away.name])) });
    }
    case "compare": {
      const c: CompareData = d;
      const a: Assets = { logo, crests: await crests(env, [c.a.team, c.b.team]), variant: variantOf(seed),
        photos: [await playerPhotoCredit(env, c.a.player, c.a.team.name), await playerPhotoCredit(env, c.b.player, c.b.team.name)] };
      return compareVideo(c, a, true).html;
    }
    case "quiz": {
      if (d.rounds) {
        const q: QuizRoundsData = d;
        const a: Assets = { logo, crests: {}, variant: variantOf(seed), photos: await Promise.all(q.rounds.map((r) => playerPhotoCredit(env, r.player, r.team.name))) };
        return quizRoundsVideo(q, a, true).html;
      }
      const q: QuizData = d;
      const a: Assets = { logo, crests: await crests(env, [q.team]), variant: variantOf(seed) };
      a.photo = await playerPhoto(env, q.player, q.team.name);
      return quizVideo(q, a, true).html;
    }
    case "news": {
      const club = await teamByName(env, d.club ?? "");
      const a: Assets = { logo, crests: club ? await crests(env, [club]) : {} };
      if (usePhoto && d.player) { const p = await playerPhotoCredit(env, { name: d.player }, d.club ?? ""); if (p) { a.photo = p.src; a.photos = [p]; } }
      if (!a.photo) Object.assign(a, await back(d.club ? [d.club] : [], d.club));
      return newsTemplate(d.headline, d.source, a, club ? a.crests[club.id] : undefined, tierOf(d.tier));
    }
    case "lineups": {
      const m: Match = d.match, ls: Lineup[] = d.lineups;
      return lineupsTemplate(m, ls, env.TIMEZONE, { logo, crests: await crests(env, ls.map((l) => l.team)), ...(await back([m.home.name, m.away.name])) });
    }
    case "results_roundup": {
      const label = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: env.TIMEZONE }).format(new Date(d.date + "T12:00:00Z"));
      return resultsTemplate(label, (d.items as RoundupMatch[]).map((x) => x.match), { logo, crests: {}, ...(await back([], "RESULTS")) });
    }
    case "news_roundup":
      return newsTemplate(`Today's top ${d.stories.length} stories`, "Yalla 90", { logo, crests: {}, ...(await back(d.stories[0]?.club ? [d.stories[0].club] : [], "TOP NEWS")) });
    default:
      throw new Error(`unknown post kind ${kind}`);
  }
}

function topScorerOfWinner(m: Match, goals: MatchEvent[]) {
  const side = m.homeGoals > m.awayGoals ? "home" : m.awayGoals > m.homeGoals ? "away" : null;
  const pool = goals.filter((g) => g.type !== "own_goal" && (!side || g.team === side));
  const count = new Map<string, { n: number; g: MatchEvent }>();
  for (const g of pool) count.set(g.player.name, { n: (count.get(g.player.name)?.n ?? 0) + 1, g });
  return [...count.values()].sort((a, b) => b.n - a.n)[0]?.g;
}

/** Quiz captions must not give the answer away: drop the player's name from the texts and hashtags. */
function hideAnswer(cap: { ku: string; ar: string; en: string; hashtags: string[] }, name: string) {
  const parts = name.split(/\s+/).filter((w) => w.length >= 3).map((w) => w.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase());
  if (!parts.length) return;
  const plain = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const re = new RegExp(parts.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "gi");
  for (const k of ["ku", "ar", "en"] as const) cap[k] = plain(cap[k]).match(re) ? cap[k].normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(re, "???").normalize("NFC") : cap[k];
  cap.hashtags = cap.hashtags.filter((h) => !parts.some((w) => plain(h).includes(w)));
  if (!cap.hashtags.some((h) => /yalla90/i.test(h))) cap.hashtags.unshift("#Yalla90");
}

// TikTok blocks a channel for 24 hours when too many posts come through the API. TikTok only gets
// the daily quiz, the two long roundups (results, news) and goals of big matches (a club we follow plays),
// at most TIKTOK_PER_DAY a day (default 8), 1 hour apart. 3 places a day are kept for the quiz and the roundups.
/**
 * Yalla 90 TikTok: the kinds chosen in the dashboard (Accounts; default: goals and full time of the big clubs' matches,
 * results roundup, news roundup, comparison) and its number per day. Long videos always get their place; the short
 * ones share what is left (default 12 - 3 = 9). Goals and full time only for big clubs' matches. Videos only.
 */
const TIKTOK_LONG = (kind: string, data: any) => videoOnly(kind, data);
/** A TikTok-only post held back only by the 25-minute spacing waits (stays ready) instead of being stopped (6 Dec: the
 * news roundup was lost this way, 24.8 minutes after the Juventus video). */
async function tiktokSpacingWait(env: Env, kind: string, data: any, createdAt: string): Promise<boolean> {
  const only: string[] | undefined = data?.only;
  if (!only || only.length !== 1 || only[0] !== "tiktok") return false;
  if (await tiktokAllowed(env, kind, data, createdAt)) return false;
  if ((await pausedUntil(env, "main")) || !takes(env, "tiktok", kind)) return false;
  const long = TIKTOK_LONG(kind, data);
  if (Date.now() - Date.parse(createdAt) > (kind === "goal" ? 30 : long ? 120 : 60) * 60e3) return false;
  const u = await usage(env, "main");
  return !u.spaced && u.n < dailyCap(env, "main");
}

async function tiktokAllowed(env: Env, kind: string, data: any, createdAt: string): Promise<boolean> {
  if (await pausedUntil(env, "main")) return false;
  if (!takes(env, "tiktok", kind)) return false;
  const long = TIKTOK_LONG(kind, data);
  if ((kind === "goal" || kind === "fulltime") && !(data?.match && matchRank(env, data.match) >= 20)) return false;
  // Never a backlog of old posts: a goal only while fresh (30 minutes), other short posts 1 hour, the long videos 2 hours.
  if (Date.now() - Date.parse(createdAt) > (kind === "goal" ? 30 : long ? 120 : 60) * 60e3) return false;
  const u = await usage(env, "main");
  if (!u.spaced) return false;
  const cap = dailyCap(env, "main");
  if (long) return u.n < cap; // a long video always gets its place, inside the dashboard number
  const longChosen = accountPlan(env).tiktok.kinds.filter((k) => TIKTOK_LONG(k, k === "quiz" ? { rounds: [1] } : {})).length;
  return u.short < Math.max(0, cap - longChosen) && u.n < cap;
}

/** The quiz and the roundups always go to TikTok: when TikTok was skipped only because a post went out there a few
 * minutes before (1-hour rule), a TikTok-only copy is queued for 65 minutes later instead of losing it. */
async function tiktokLater(env: Env, p: { key: string; kind: string; data: string; context: string }, results: { platform: string }[]) {
  if (!takes(env, "tiktok", p.kind) || !TIKTOK_LONG(p.kind, JSON.parse(p.data)) || p.key.startsWith("tt2:") || results.some((r) => r.platform === "tiktok")) return;
  const data = JSON.parse(p.data);
  if (data.only || !env.PLATFORMS.split(",").map((x) => x.trim()).includes("tiktok") || (await pausedUntil(env, "main"))) return;
  if ((await usage(env, "main")).n >= dailyCap(env, "main")) return;
  await enqueue(env, p.kind as PostKind, `${p.key}:tiktok`, { ...data, only: ["tiktok"] }, p.context, new Date(Date.now() + 65 * 60e3));
}

async function recordMain(env: Env, postId: number, results: { platform: string; ok: boolean; id?: string }[]) {
  const t = results.find((r) => r.platform === "tiktok" && r.ok);
  if (t) await recordSent(env, "main", postId, t.id ?? "");
}

// ---------- second TikTok account ----------
// Chosen kinds are made a second time with another design and a fresh caption,
// up to TIKTOK2_PER_DAY a day (default 12), 20 minutes apart.
// Videos the main TikTok also posted (the roundups) go there TIKTOK2_DELAY_HOURS later (default 4).
// The second account is its own brand, FOOTVORA (see graphics/footvora.ts).
export const ALT_THEME = FOOTVORA_THEME;
// What the second account gets: the day's fixtures, the two long roundups (always, 3 places kept for them),
// match previews, player of the match and full-time videos (in the places left). No goals or quiz; one news video a day (the first tier-1 club story).
const TT2_TOP = new Set(["fixtures", "results_roundup", "news_roundup"]);
// Daily long videos that go to both TikTok accounts, the second one 4 hours after the main one.
// (The quiz and the comparison are not copied: FOOTVORA gets its own, with other players, at other times; see jobs.ts.)
const BOTH_TIKTOKS = new Set(["results_roundup", "news_roundup"]);
const TT2_KINDS = new Set([...TT2_TOP, "preview", "potm", "fulltime", "news"]);

async function tt2Theme(env: Env): Promise<unknown> {
  const id = Number(env.TIKTOK2_TEMPLATE);
  if (id) {
    const row = await env.DB.prepare("SELECT theme FROM templates WHERE id = ?").bind(id).first<{ theme: string }>();
    try { if (row) { const t = JSON.parse(row.theme); if (isFootvora(t)) return t; } } catch { /* fall back */ }
  }
  return ALT_THEME;
}

/** "ok", "later" (spacing), or why the post must not go to the second TikTok at all. */
async function tt2Gate(env: Env, publishAt: string | null | undefined): Promise<string> {
  if (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off") return "switched off";
  if (await pausedUntil(env, "tt2")) return "paused (TikTok refused posts)";
  if (publishAt && Date.now() - Date.parse(publishAt) > 3 * 3600e3) return "too old";
  const u = await usage(env, "tt2");
  if (u.n >= dailyCap(env, "tt2")) return "daily limit reached";
  return u.spaced ? "ok" : "later";
}

async function copyToTikTok2(env: Env, p: { key: string; kind: string; data: string; context: string }, results: { platform: string; ok: boolean }[]) {
  // FOOTVORA plan (owner, 6 Dec): only its own 4 daily videos (comparison, topic, results, quiz); no copies of Yalla 90 posts.
  if (env.TT2_COPIES !== "on") return;
  try {
    if (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off" || p.key.startsWith("tt2:")) return;
    if (!TT2_KINDS.has(p.kind) || JSON.parse(p.data).only) return; // a redo for chosen platforms never goes to TikTok 2
    const onMain = results.some((r) => r.platform === "tiktok" && r.ok);
    // Rule: only the two long roundups go to both accounts (4 hours apart); anything else the main TikTok posted never goes to the second one.
    if (onMain && !BOTH_TIKTOKS.has(p.kind)) return;
    if (await pausedUntil(env, "tt2")) return;
    // Its few daily slots go to matches people watch: tier-1 clubs of the club ranking (not simply the first matches to end).
    const dm = JSON.parse(p.data)?.match;
    if (p.kind === "news") {
      // One news video a day: the first story about a tier-1 club (news is picked most important first).
      const club = String(JSON.parse(p.data)?.club ?? "");
      if (!club || clubTier(env, club) !== 2) return;
      const today = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE }).format(new Date());
      const had = await env.DB.prepare("SELECT 1 FROM posts WHERE key LIKE 'tt2:news:%' AND status NOT IN ('failed','stopped') AND to_char(created_at AT TIME ZONE ?, 'YYYY-MM-DD') = ?").bind(env.TIMEZONE, today).first();
      if (had) return;
    } else if (!TT2_TOP.has(p.kind) && !(dm && matchRank(env, dm) >= 20)) return; // club ranking: tier-1 clubs only
    const cap = dailyCap(env, "tt2");
    const r = await env.DB.prepare("SELECT COUNT(*)::int AS n FROM posts WHERE key LIKE 'tt2:%' AND status NOT IN ('failed','stopped') AND created_at > now() - interval '24 hours'").first<{ n: number }>();
    const n = r?.n ?? 0;
    if (TT2_TOP.has(p.kind) ? n >= cap : n >= Math.max(0, cap - 3)) return;
    // Everything else goes there later (TIKTOK2_DELAY_HOURS, default 4), but always at least 30 minutes before
    // kick-off for posts about a match that has not started (previews, lineups, fixtures).
    const data = JSON.parse(p.data);
    // The two roundups: exactly 4 hours after the main account. Everything else here is not on the main account: right away.
    let delay = BOTH_TIKTOKS.has(p.kind) ? 4 * 3600e3 : 0;
    const kicks = [data?.match?.kickoff, ...((data?.matches ?? []) as { kickoff?: string }[]).map((m) => m.kickoff)].map((k) => Date.parse(k ?? "")).filter((t) => t > Date.now());
    if (kicks.length) delay = Math.max(0, Math.min(delay, Math.min(...kicks) - 30 * 60e3 - Date.now()));
    await enqueue(env, p.kind as PostKind, `tt2:${p.key}`, data,
      p.context + "\n(Second TikTok account: write a fresh caption with different wording from the main account.)", new Date(Date.now() + delay));
  } catch (e) { console.warn("tiktok2 copy:", String(e).slice(0, 200)); }
}
