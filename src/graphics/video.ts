// Animated goal video (1080x1920, for Reels and TikTok): our own motion graphic, no broadcast footage.
// The page is animated with CSS; the recorder pauses every animation and steps time frame by frame,
// so the video is smooth whatever the machine's speed. Frames go to ffmpeg (preinstalled on GitHub runners).
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createRequire } from "node:module";

// ffmpeg comes with the npm package "ffmpeg-static" (no system install needed); a system ffmpeg is the fallback.
export const FFMPEG: string = (() => { try { return createRequire(import.meta.url)("ffmpeg-static") || "ffmpeg"; } catch { return "ffmpeg"; } })();
import { chromium } from "playwright-core";
import type { Match, MatchEvent } from "../types";
import type { Assets } from "./templates";
import { backLayer } from "./videos";
import { crestFallback } from "./brand";

const clean = (s: unknown) => {
  let t = String(s ?? "").replace(/&(apos|#0?39|quot|amp|lt|gt);/g, (_, e) => ({ apos: "'", "#39": "'", "#039": "'", quot: '"', amp: "&", lt: "<", gt: ">" } as Record<string, string>)[e] ?? _);
  // Names that arrive as UTF-8 read as Latin-1 ("MaksimoviÄ‡" -> "Maksimović").
  if (/[ÃÄÅÆÐÑ][\u0080-\u00BF\u0152-\u2122]/.test(t)) {
    const cp: Record<string, number> = {"\u20ac":128,"\u201a":130,"\u0192":131,"\u201e":132,"\u2026":133,"\u2020":134,"\u2021":135,"\u02c6":136,"\u2030":137,"\u0160":138,"\u2039":139,"\u0152":140,"\u017d":142,"\u2018":145,"\u2019":146,"\u201c":147,"\u201d":148,"\u2022":149,"\u2013":150,"\u2014":151,"\u02dc":152,"\u2122":153,"\u0161":154,"\u203a":155,"\u0153":156,"\u017e":158,"\u0178":159};
    const bytes = [...t].map((c) => cp[c] ?? c.charCodeAt(0));
    if (bytes.every((b) => b < 256)) { const u = new TextDecoder("utf-8", { fatal: true }); try { t = u.decode(new Uint8Array(bytes)); } catch { /* keep */ } }
  }
  return t;
};
const esc = (s: unknown) => clean(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

export const VIDEO_SECONDS = 9;

export function goalVideoHtml(m: Match, e: MatchEvent, a: Assets): string {
  const label = e.type === "own_goal" ? "OWN GOAL" : e.type === "penalty" ? "PENALTY" : "GOAL!";
  const scorerSide = e.type === "own_goal" ? (e.team === "home" ? "away" : "home") : e.team;
  const before = { h: m.homeGoals - (scorerSide === "home" ? 1 : 0), a: m.awayGoals - (scorerSide === "away" ? 1 : 0) };
  const team = scorerSide === "home" ? m.home : m.away;
  const emblem = a.crests[team.id] ?? a.logo;
  const tn = (n: string) => { const w = Math.max(...n.split(/\s+/).map((x) => x.length)); return `<span class="tn${w > 11 ? " xs" : n.length > 12 || w > 8 ? " s" : ""}">${esc(n)}</span>`; };
  const crest = (id: string, short: string) => `<div class="crest">${a.crests[id] ? `<img src="${a.crests[id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc(short)}">`}</div>`;
  const name = e.player.name.toUpperCase();
  return `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,700;0,800;1,900&family=Barlow:wght@600;700&display=block" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}
.stage{position:absolute;inset:0;overflow:hidden;animation:shake .5s 1.05s both}
.bg{position:absolute;inset:-200px;animation:drift 9s linear both}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}
.glow{position:absolute;left:50%;top:640px;width:1500px;height:1500px;margin:-750px 0 0 -750px;border-radius:50%;background:radial-gradient(circle,rgba(124,226,26,.45),transparent 60%);animation:pulse 9s ease-out both}
.rays{position:absolute;left:50%;top:640px;width:2400px;height:2400px;margin:-1200px 0 0 -1200px;background:repeating-conic-gradient(rgba(124,226,26,.10) 0 6deg,transparent 6deg 18deg);animation:spin 9s linear both, fadeIn .6s .9s both;mask:radial-gradient(circle,#000 20%,transparent 60%)}
.flash{position:absolute;inset:0;background:#7CE21A;animation:flash .55s .95s both}
.wipe{position:absolute;inset:0;background:#7CE21A;transform-origin:left;animation:wipe .9s cubic-bezier(.7,0,.3,1) both}
.top{position:absolute;top:70px;left:70px;right:70px;display:flex;justify-content:space-between;align-items:center;animation:down .6s 1.3s both}
.top img{width:150px;height:150px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:800;font-size:38px;letter-spacing:4px;color:#7CE21A}.league .b{font-weight:600;font-size:30px;color:#d5dccf}
.emblem{position:absolute;left:50%;top:330px;width:560px;height:560px;margin-left:-280px;object-fit:contain;filter:drop-shadow(0 0 80px rgba(124,226,26,.5));animation:emblem 1s 1.1s cubic-bezier(.2,1.4,.4,1) both}
.pcard{position:absolute;left:50%;top:245px;width:700px;height:700px;margin-left:-350px;animation:emblem 1s 1.1s cubic-bezier(.2,1.4,.4,1) both}
.pcard .ph{width:100%;height:100%;object-fit:cover;object-position:50% 18%;border-radius:30px;border:6px solid #7CE21A;box-shadow:0 0 90px rgba(124,226,26,.55),0 30px 60px rgba(0,0,0,.6);filter:saturate(1.1) contrast(1.06)}
.pcard .badge{position:absolute;right:-30px;top:-30px;width:180px;height:180px;object-fit:contain;filter:drop-shadow(0 8px 20px rgba(0,0,0,.7))}
.goal{position:absolute;left:0;right:0;top:880px;text-align:center;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:${label === "GOAL!" ? 330 : 230}px;line-height:.85;color:#7CE21A;letter-spacing:-6px;text-shadow:0 12px 0 rgba(0,0,0,.35);animation:slam .7s .85s cubic-bezier(.2,1.6,.4,1) both}
/* The word keeps moving to the end: a heartbeat pulse with a glow (1.3 s a beat, starts once it has landed). */
.goal .beat{display:inline-block;animation:beat 1.3s 1.6s ease-in-out infinite}
@keyframes beat{0%,100%{transform:scale(1) rotate(0);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 0 transparent}
18%{transform:scale(1.09) rotate(-1.5deg);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 60px currentColor}
36%{transform:scale(.98) rotate(.8deg)}55%{transform:scale(1.05) rotate(-.6deg);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 36px currentColor}}
.name{position:absolute;left:60px;right:60px;top:1180px;text-align:center;white-space:nowrap;font-family:'Barlow Condensed';font-weight:800;font-size:${name.length > 18 ? 104 : 132}px;line-height:.95;overflow:hidden}
.name span{display:inline-block;animation:rise .6s 1.9s cubic-bezier(.2,.9,.3,1) both}
.meta{position:absolute;left:0;right:0;top:1340px;display:flex;justify-content:center;align-items:center;gap:22px;animation:fadeUp .5s 2.4s both}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:54px;padding:4px 28px;border-radius:12px}
.assist{font-weight:600;font-size:38px;color:#d5dccf}
.bar{position:absolute;left:60px;right:60px;top:1470px;display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.92);border:3px solid rgba(124,226,26,.75);border-radius:22px;padding:18px 24px;animation:barIn .7s 2.9s cubic-bezier(.2,1,.3,1) both}
.team{display:flex;align-items:center;gap:16px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;width:340px;line-height:1}
.team.r{justify-content:flex-end;text-align:right}
.tn{min-width:0;overflow:hidden;overflow-wrap:anywhere}.tn.s{font-size:36px}.tn.xs{font-size:26px}
.crest{flex:none;width:150px;height:150px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:36px;overflow:hidden}
.crest img{width:86%;height:86%;object-fit:contain}
.score{position:relative;font-family:'Barlow Condensed';font-weight:800;font-size:120px;line-height:1;white-space:nowrap;width:230px;height:120px;text-align:center}
.score div{position:absolute;inset:0}.score span{color:#7CE21A;padding:0 12px}
.old{animation:out .35s 3.9s both}.new{animation:in .45s 3.95s cubic-bezier(.2,1.6,.4,1) both}
.foot{position:absolute;left:70px;right:70px;bottom:80px;display:flex;justify-content:space-between;align-items:center;border-top:3px solid rgba(124,226,26,.5);padding-top:26px;animation:fadeUp .5s 3.3s both}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:48px;letter-spacing:3px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:32px;color:#C9D1C4;font-style:italic}
.spark{position:absolute;width:14px;height:14px;border-radius:50%;background:#7CE21A;animation:spark 1.6s ease-out both}
@keyframes wipe{0%{transform:scaleX(0)}45%{transform:scaleX(1);transform-origin:left}55%{transform:scaleX(1);transform-origin:right}100%{transform:scaleX(0);transform-origin:right}}
@keyframes flash{0%{opacity:.85}100%{opacity:0}}
@keyframes slam{0%{transform:scale(3.2);opacity:0}100%{transform:scale(1);opacity:1}}
@keyframes shake{0%,100%{transform:none}20%{transform:translate(-14px,8px)}40%{transform:translate(12px,-10px)}60%{transform:translate(-8px,6px)}80%{transform:translate(5px,-3px)}}
@keyframes emblem{0%{transform:scale(.2) rotate(-25deg);opacity:0}100%{transform:none;opacity:1}}
@keyframes rise{0%{transform:translateY(110%)}100%{transform:none}}
@keyframes fadeUp{0%{transform:translateY(40px);opacity:0}100%{transform:none;opacity:1}}
@keyframes down{0%{transform:translateY(-60px);opacity:0}100%{transform:none;opacity:1}}
@keyframes barIn{0%{transform:translateY(200px) scale(.9);opacity:0}100%{transform:none;opacity:1}}
@keyframes out{0%{transform:none;opacity:1}100%{transform:translateY(-60px);opacity:0}}
@keyframes in{0%{transform:translateY(60px) scale(1.4);opacity:0}100%{transform:none;opacity:1}}
@keyframes drift{0%{transform:translateX(0)}100%{transform:translateX(220px)}}
@keyframes spin{0%{transform:rotate(0)}100%{transform:rotate(40deg)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}
@keyframes pulse{0%{opacity:0;transform:scale(.4)}12%{opacity:0}16%{opacity:1;transform:scale(1.1)}30%{transform:scale(1)}100%{opacity:.8;transform:scale(1)}}
@keyframes spark{0%{transform:translate(0,0) scale(1);opacity:1}100%{transform:translate(var(--x),var(--y)) scale(.2);opacity:0}}
</style></head><body data-video><div class="stage">
<div class="bg"></div>${backLayer(a)}<div class="rays"></div><div class="glow"></div>
${Array.from({ length: 28 }, (_, i) => { const ang = (i / 28) * Math.PI * 2, d = 380 + (i % 5) * 90; return `<div class="spark" style="left:540px;top:1000px;--x:${Math.round(Math.cos(ang) * d)}px;--y:${Math.round(Math.sin(ang) * d)}px;animation-delay:${(0.95 + (i % 4) * 0.04).toFixed(2)}s"></div>`; }).join("")}
<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${esc(m.leagueName.toUpperCase())}</div><div class="b">${esc(m.round ?? "")}</div></div></div>
${a.backdrop?.player ? `<div class="pcard"><img class="ph" src="${a.backdrop.src}" alt=""><img class="badge" src="${emblem}" alt=""></div>` : `<img class="emblem" src="${emblem}" alt="">`}
<div class="goal"><span class="beat">${label}</span></div>
<div class="name"><span>${esc(name)}</span></div>
<div class="meta"><div class="pill">${e.minute}'</div>${e.assist ? `<div class="assist">Assist: ${esc(e.assist.name)}</div>` : ""}</div>
<div class="bar"><div class="team">${crest(m.home.id, m.home.short)}${tn(m.home.name)}</div>
<div class="score"><div class="old">${before.h}<span>–</span>${before.a}</div><div class="new">${m.homeGoals}<span>–</span>${m.awayGoals}</div></div>
<div class="team r">${tn(m.away.name)}${crest(m.away.id, m.away.short)}</div></div>
<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>
<div class="flash"></div>
</div><div class="wipe"></div>
<script>
// Long names or wide fonts: shrink the name until it fits on one line.
document.fonts.ready.then(() => { const n = document.querySelector(".name"), sp = n.querySelector("span");
  let size = parseFloat(getComputedStyle(n).fontSize); while (sp.scrollWidth > n.clientWidth && size > 50) { size -= 4; n.style.fontSize = size + "px"; } });
</script></body></html>`;
}

/** Records an animated page to MP4 (H.264, 30 fps, with a silent audio track so every platform accepts it). */
/**
 * Safe zone for Reels and TikTok: their buttons (right side), the caption and username (bottom) and the top bar
 * cover parts of the video. The logo bar and footer move inside the safe area, and the rest of the content is
 * scaled into the space between them; backgrounds stay full screen.
 *   top 220 px, bottom 430 px, left 60 px, right 150 px (1080x1920), the strictest of TikTok and Instagram.
 */
export const SAFE = { top: 220, bottom: 430, left: 60, right: 150, scale: 0.82, x: 70, y: 150 };
export function safeZone(html: string): string {
  if (!html.includes("data-video") || html.includes('data-safe')) return html;
  const css = `<style>
.safe{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:0 0;transform:translate(${SAFE.x}px,${SAFE.y}px) scale(${SAFE.scale})}
.top{top:${SAFE.top}px!important;left:${SAFE.left}px!important;right:${SAFE.right}px!important}
.top img{width:120px!important;height:120px!important}
.foot{bottom:${SAFE.bottom}px!important;left:${SAFE.left}px!important;right:${SAFE.right}px!important;padding-top:14px!important}${html.includes("data-footvora") ? "" : "\nbody[data-video] .foot{display:none!important}"}
.credit{bottom:${SAFE.bottom - 34}px!important;right:${SAFE.right}px!important;left:${SAFE.left}px!important;max-width:none!important;font-size:16px!important}
</style>`;
  const js = `<script data-safe>(function(){var BG={bg:1,bgph:1,grade:1,bgsh:1,orb:1,bigword:1,parts:1,vig:1,grain:1,sweep:1,glow:1,rays:1,spark:1,wipe:1,flash:1,credit:1,top:1,foot:1};
var root=document.querySelector(".stage")||document.body;var kids=[];
for(var i=0;i<root.children.length;i++){var el=root.children[i];if(el.tagName==="SCRIPT"||el.tagName==="STYLE")continue;var bg=false;for(var j=0;j<el.classList.length;j++)if(BG[el.classList[j]])bg=true;if(!bg)kids.push(el);}
if(!kids.length)return;var w=document.createElement("div");w.className="safe";root.insertBefore(w,kids[0]);kids.forEach(function(k){w.appendChild(k);});})();</script>`;
  return html.replace("</head>", css + "</head>").replace(/<\/body>/, js + "</body>");
}

/**
 * Strong opening (the hook): viewers decide in the first second. Everything the first scene shows (title, score,
 * crest, photo, numbers) slams in during the first ~0.6 s instead of building up over 2-3 s, the green/red wipe is
 * gone, and the whole picture lands with a short zoom punch. Later scenes keep their timing.
 * Runs in the page before recording; `HOOK_END` is how far into the video the first scene's build-up reaches.
 */
const HOOK_END = 4.5, HOOK_SQUEEZE = 0.16, HOOK_START = 0.05;
export const HOOK_SKIP = 0.28; // start of the recording: the first frame already has motion and the main content arriving
export const HOOK_CSS = `<style>.wipe,.flash{display:none!important}
.safe{animation:hookPunch .5s cubic-bezier(.15,.85,.35,1.15) both}
@keyframes hookPunch{0%{transform:translate(${SAFE.x - 0.14 * SAFE.scale * 540}px,${SAFE.y - 0.14 * SAFE.scale * 960}px) scale(${(SAFE.scale * 1.14).toFixed(4)});filter:brightness(1.6)}100%{transform:translate(${SAFE.x}px,${SAFE.y}px) scale(${SAFE.scale});filter:none}}</style>`;
export const HOOK_JS = `(function(){
  for (const an of document.getAnimations()) {
    const ef = an.effect;
    if (!ef || an.animationName === "hookPunch") continue;
    const t = ef.getTiming(), delay = Number(t.delay) || 0, dur = Number(t.duration) || 0;
    if (delay <= 0 && dur > 2000) continue; // background loops
    if (delay / 1000 > ${HOOK_END}) continue; // later scenes keep their timing
    ef.updateTiming({ delay: ${HOOK_START * 1000} + delay * ${HOOK_SQUEEZE}, duration: dur > 1200 ? dur : Math.min(dur, 380) });
  }
})()`;

/**
 * Records the page as an MP4. A page with its own clock (window.render(t), the narrated videos) is drawn by it for each frame. `skip` starts the animation timeline later (so the first frame already shows the
 * main thing: the hook), and `music` is a WAV file used as the sound track (silent without it).
 */
export async function recordVideo(html: string, seconds = VIDEO_SECONDS, fps = 30, width = 1080, height = 1920, opts: { skip?: number; music?: Buffer } = {}): Promise<Buffer> {
  html = safeZone(html).replace("</head>", HOOK_CSS + "</head>");
  const browser = await chromium.launch({ args: ["--no-sandbox"], executablePath: process.env.CHROME_PATH || undefined });
  try {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.setContent(html, { waitUntil: "networkidle", timeout: 30000 });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(100); // let the name fit itself
    await page.evaluate(HOOK_JS);
    const dir = await mkdtemp(join(tmpdir(), "y90v-"));
    const file = join(dir, "out.mp4");
    let audio = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"];
    if (opts.music) {
      const { writeFile } = await import("node:fs/promises");
      await writeFile(join(dir, "music.wav"), opts.music);
      audio = ["-i", join(dir, "music.wav")];
    }
    const ff = spawn(FFMPEG, ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-",
      ...audio, "-shortest",
      "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "6000k", "-bufsize", "12000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", file]);
    let err = "";
    ff.stderr.on("data", (d) => { err += d; });
    // A missing or crashing ffmpeg must not stop the whole run: turn it into an error the post can recover from.
    let failed: Error | null = null;
    const done = new Promise<void>((ok, bad) => {
      ff.on("error", (e) => { failed = e; bad(new Error(`ffmpeg could not start: ${e.message}`)); });
      ff.on("close", (code) => (code === 0 ? ok() : bad(new Error(`ffmpeg ${code}: ${err}`))));
    });
    done.catch(() => {});
    ff.stdin.on("error", (e) => { failed = failed ?? e; });
    for (let f = 0; f < seconds * fps; f++) {
      const t = ((opts.skip ?? 0) + f / fps) * 1000;
      await page.evaluate((ms) => { const r = (window as any).render; if (typeof r === "function") r(ms / 1000); for (const an of document.getAnimations()) { an.pause(); an.currentTime = ms; } }, t);
      if (failed) break;
      const jpg = await page.screenshot({ type: "jpeg", quality: 95 });
      if (!ff.stdin.write(jpg)) await new Promise((r) => ff.stdin.once("drain", r));
    }
    ff.stdin.end();
    await done;
    const mp4 = await readFile(file);
    await rm(dir, { recursive: true, force: true });
    return mp4;
  } finally {
    await browser.close();
  }
}

/** Cover picture for a video: the frame at `atMs` (when everything is on screen), as a 1080x1920 JPEG. */
export const COVER_MS = 5000;
export async function coverFrame(mp4: Buffer, atMs = COVER_MS): Promise<Buffer> {
  const dir = await mkdtemp(join(tmpdir(), "y90c-"));
  try {
    const inFile = join(dir, "v.mp4"), outFile = join(dir, "c.jpg");
    const { writeFile } = await import("node:fs/promises");
    await writeFile(inFile, mp4);
    await new Promise<void>((ok, bad) => {
      const ff = spawn(FFMPEG, ["-y", "-loglevel", "error", "-ss", (atMs / 1000).toFixed(2), "-i", inFile, "-frames:v", "1", "-q:v", "2", outFile]);
      ff.on("error", bad);
      ff.on("close", (code) => (code === 0 ? ok() : bad(new Error(`ffmpeg cover ${code}`))));
    });
    return await readFile(outFile);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}
