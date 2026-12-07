// "Goal replay" Reel (~8 s): our own animated 3D pitch (no broadcast footage), the two club crests, the pass and the
// shot, with kick sounds, a crowd roar on the goal and an energetic US-English voice-over (OpenAI text-to-speech).
// API-Football gives only scorer, assister and minute, so the positions are an illustration (said on screen).
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { Match, MatchEvent } from "../types";
import { FFMPEG } from "./video";
import { musicWav, hashSeed } from "./music";
import { teamCode } from "./breakdown";

export const GOAL3D_SECONDS = 8;
const esc = (s: string) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const up = (s: string) => esc(s).toUpperCase();

/** The voice-over lines (about 7 seconds read fast). */
export function goal3dScript(e: MatchEvent): string {
  const scorer = e.player?.name ?? "the striker", assist = e.assist?.name;
  return assist
    ? `Watch the movement from ${scorer}! ${assist} spots the run, threads the needle, and that's clinical! Rate this assist from one to ten!`
    : `Watch the movement from ${scorer}! One chance, one touch, and that's clinical! Follow Yalla 90 for instant goal breakdowns!`;
}

export function goal3dHtml(m: Match, e: MatchEvent, crests: { home?: string; away?: string }, logo?: string): string {
  const T = GOAL3D_SECONDS, scorerHome = e.team !== "away";
  const att = scorerHome ? m.home : m.away, def = scorerHome ? m.away : m.home;
  const attCrest = scorerHome ? crests.home : crests.away, defCrest = scorerHome ? crests.away : crests.home;
  const chip = (src: string | undefined, cls: string) => `<div class="p ${cls}">${src ? `<img src="${src}">` : ""}</div>`;
  const crest = (src: string | undefined) => (src ? `<img class="cr" src="${src}">` : "");
  const assist = e.assist?.name;
  return `<!doctype html><html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#05100a;font-family:Arial,Helvetica,sans-serif;font-weight:900;color:#fff}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 35%,#0f3a22 0%,#05100a 70%)}
.brand{position:absolute;top:60px;left:60px;display:flex;align-items:center;gap:14px;font-size:34px}.brand img{height:70px}.brand b{color:#7ce21a}
.top{position:absolute;top:170px;left:0;right:0;text-align:center}
.tag{display:inline-block;background:#7ce21a;color:#05100a;font-size:36px;padding:10px 28px;border-radius:8px;letter-spacing:2px}
.score{margin-top:26px;display:flex;align-items:center;justify-content:center;gap:22px;font-size:58px}
.score .cr{width:96px;height:96px;object-fit:contain;filter:drop-shadow(0 4px 10px #000)}
.score b{color:#7ce21a}
.min{margin-top:12px;font-size:32px;color:#b8d8c4}
.stage{position:absolute;left:0;right:0;top:520px;height:1000px;perspective:1400px;perspective-origin:50% 0%}
.cam{position:absolute;left:50%;top:40px;width:760px;height:1100px;margin-left:-380px;transform-style:preserve-3d;transform-origin:50% 18%;animation:cam ${T}s ease-in-out forwards}
@keyframes cam{0%{transform:translateY(-60px) rotateX(55deg) rotateZ(-10deg) scale(1.05)}30%{transform:translateY(60px) rotateX(57deg) rotateZ(-2deg) scale(1.45)}50%{transform:translateY(130px) rotateX(60deg) rotateZ(0deg) scale(1.7)}100%{transform:translateY(150px) rotateX(60deg) rotateZ(-3deg) scale(1.78)}}
.pitch{position:absolute;inset:0;background:repeating-linear-gradient(0deg,#1c7a3c 0 110px,#1a6f37 110px 220px);border:6px solid #e8fff0;box-shadow:0 0 120px rgba(124,226,26,.25)}
.line{position:absolute;border:5px solid rgba(232,255,240,.9)}
.half{left:-6px;right:-6px;top:544px;height:0;border-width:5px 0 0 0}
.circle{left:280px;top:450px;width:200px;height:200px;border-radius:50%}
.box{left:160px;top:-6px;width:440px;height:180px;border-top:0}
.six{left:280px;top:-6px;width:200px;height:70px;border-top:0}
.goal{position:absolute;left:310px;top:-46px;width:140px;height:40px;border:5px solid #fff;border-bottom:0;background:repeating-linear-gradient(90deg,rgba(255,255,255,.35) 0 4px,transparent 4px 16px)}
.p{position:absolute;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;background:#fff;border:4px solid #7ce21a;display:flex;align-items:center;justify-content:center;box-shadow:0 0 14px rgba(0,0,0,.6)}
.p.d{border-color:#e9e9e9;background:#2a2a2a}
.p img{width:32px;height:32px;object-fit:contain;transform:rotateX(-58deg)}
.nm{position:absolute;left:50%;bottom:56px;transform:translateX(-50%) rotateX(-58deg);transform-origin:50% 100%;white-space:nowrap;font-size:22px;background:rgba(5,16,10,.88);padding:6px 12px;border-radius:6px;border-left:6px solid #7ce21a}
.ball{position:absolute;width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#fff,#bbb);box-shadow:0 0 18px #fff;animation:ball ${T}s linear forwards}
.trail{position:absolute;inset:0}.trail path{fill:none;stroke:#7ce21a;stroke-width:7;stroke-dasharray:14 12;opacity:0}
#as{animation:as ${T}s ease-in-out forwards}@keyframes as{0%{left:560px;top:470px}15%{left:570px;top:330px}100%{left:555px;top:300px}}
#sc{animation:sc ${T}s ease-in-out forwards}@keyframes sc{0%{left:240px;top:470px}30%{left:340px;top:215px}38%{left:350px;top:170px}100%{left:350px;top:160px}}
.d1{animation:d1 ${T}s ease-in-out forwards}@keyframes d1{0%{left:420px;top:330px}35%{left:440px;top:250px}100%{left:430px;top:220px}}
.d2{animation:d2 ${T}s ease-in-out forwards}@keyframes d2{0%{left:200px;top:300px}35%{left:300px;top:190px}100%{left:300px;top:180px}}
.gk{animation:gk ${T}s ease-in-out forwards}@keyframes gk{0%,38%{left:380px;top:40px}44%,100%{left:445px;top:36px}}
@keyframes ball{0%,15%{left:570px;top:330px}30%{left:340px;top:215px}38%{left:350px;top:170px}42.5%{left:345px;top:-30px}100%{left:345px;top:-30px}}
.t1{animation:t1 ${T}s linear forwards}@keyframes t1{0%,15%{opacity:0}17%,100%{opacity:1}}
.t2{animation:t2 ${T}s linear forwards}@keyframes t2{0%,38%{opacity:0}40%,100%{opacity:1}}
.flash{position:absolute;inset:0;background:#7ce21a;opacity:0;animation:fl ${T}s linear forwards}@keyframes fl{0%,42.5%{opacity:0}43.5%{opacity:.6}50%,100%{opacity:0}}
.cap{position:absolute;left:60px;right:60px;top:1500px;text-align:center;opacity:0;text-shadow:0 4px 20px #000;background:linear-gradient(180deg,transparent,rgba(5,16,10,.88) 25%,rgba(5,16,10,.88) 75%,transparent);padding:30px 0}
.c1{animation:c1 ${T}s linear forwards}@keyframes c1{0%,14%{opacity:0}17%,36%{opacity:1}39%,100%{opacity:0}}
.c2{animation:c2 ${T}s linear forwards}@keyframes c2{0%,43%{opacity:0;transform:scale(.7)}47%{opacity:1;transform:scale(1.08)}50%,72%{opacity:1;transform:scale(1)}75%,100%{opacity:0}}
.c3{animation:c3 ${T}s linear forwards}@keyframes c3{0%,75%{opacity:0;transform:translateY(30px)}79%,100%{opacity:1;transform:none}}
.cap .big{font-size:120px;color:#7ce21a;line-height:1}.cap .who{font-size:60px;margin-top:14px}.cap .sub{font-size:36px;color:#b8d8c4;margin-top:12px}
.note{position:absolute;bottom:70px;left:0;right:0;text-align:center;font:600 24px Arial,sans-serif;color:rgba(255,255,255,.55)}
</style></head><body>
<div class="bg"></div>
<div class="brand">${logo ? `<img src="${logo}">` : ""}YALLA <b>90</b></div>
<div class="top"><div class="tag">GOAL REPLAY</div>
<div class="score">${crest(crests.home)}<span>${esc(teamCode(m.home))} <b>${m.homeGoals ?? ""}</b> – <b>${m.awayGoals ?? ""}</b> ${esc(teamCode(m.away))}</span>${crest(crests.away)}</div>
<div class="min">${e.minute}' · ${up(m.leagueName ?? "")}</div></div>
<div class="stage"><div class="cam">
 <div class="pitch"><div class="line half"></div><div class="line circle"></div><div class="line box"></div><div class="line six"></div>
  <svg class="trail" viewBox="0 0 760 1100" width="760" height="1100"><path class="t1" d="M570 330 Q460 230 340 215"/><path class="t2" d="M350 170 L345 -30"/></svg></div>
 <div class="goal"></div>
 ${chip(defCrest, "d d1")}${chip(defCrest, "d d2")}${chip(defCrest, "d gk")}
 <div class="p" id="as">${attCrest ? `<img src="${attCrest}">` : ""}${assist ? `<div class="nm">${up(assist)}</div>` : ""}</div>
 <div class="p" id="sc">${attCrest ? `<img src="${attCrest}">` : ""}<div class="nm">${up(e.player?.name ?? "")}</div></div>
 <div class="ball"></div>
</div></div>
<div class="flash"></div>
${assist ? `<div class="cap c1"><div class="sub">THE ASSIST</div><div class="who">${up(assist)}</div></div>` : ""}
<div class="cap c2"><div class="big">GOAL!</div><div class="who">${up(e.player?.name ?? "")}</div><div class="sub">${esc(att.name)} vs ${esc(def.name)}${assist ? ` · Assist: ${esc(assist)}` : ""}</div></div>
<div class="cap c3"><div class="who">${assist ? "RATE THIS ASSIST 1–10 👇" : "FOLLOW FOR MORE 👇"}</div></div>
<div class="note">Animated illustration · positions approximate</div>
</body></html>`;
}

function ff(args: string[]): Promise<void> {
  return new Promise((ok, bad) => {
    const p = spawn(FFMPEG, ["-y", "-loglevel", "error", ...args]);
    let err = ""; p.stderr.on("data", (d) => { err += d; });
    p.on("error", bad); p.on("close", (c) => (c === 0 ? ok() : bad(new Error(`ffmpeg ${c}: ${err.slice(0, 300)}`))));
  });
}

/** US-English voice-over from OpenAI text-to-speech (WAV), or undefined when there is no key. */
export async function voiceOver(text: string): Promise<Buffer | undefined> {
  const key = process.env.OPENAI_API_KEY;
  if (!key) return undefined;
  for (const model of [process.env.OPENAI_TTS_MODEL || "gpt-4o-mini-tts", "tts-1"]) {
    const res = await fetch("https://api.openai.com/v1/audio/speech", {
      method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({ model, voice: process.env.OPENAI_TTS_VOICE || "ash", input: text, response_format: "wav", speed: 1.15,
        ...(model.startsWith("gpt") ? { instructions: "Energetic American football (soccer) commentator, hyped, fast, punchy, clear." } : {}) }),
    });
    if (res.ok) return Buffer.from(await res.arrayBuffer());
    console.warn(`tts ${model}: ${res.status} ${(await res.text()).slice(0, 200)}`);
  }
  return undefined;
}

/** Sound track: music low, kicks on the pass and the shot, crowd roar on the goal, voice on top (fit to the length). */
export async function goal3dAudio(text: string, seed: string, seconds = GOAL3D_SECONDS): Promise<Buffer> {
  const dir = await mkdtemp(join(tmpdir(), "g3d-"));
  try {
    await writeFile(join(dir, "music.wav"), musicWav(seconds, hashSeed(seed), "goal", "a"));
    const voice = await voiceOver(text).catch((e) => { console.warn("voice-over failed:", String(e).slice(0, 200)); return undefined; });
    let vIn: string[] = [], vChain = "";
    if (voice) {
      await writeFile(join(dir, "voice.wav"), voice);
      // Fit the voice into the video: speed up (at most 1.3x) when it runs longer than the video minus 0.4 s.
      const dur = await wavSeconds(join(dir, "voice.wav"));
      const tempo = Math.min(1.3, Math.max(1, dur / (seconds - 0.4)));
      vIn = ["-i", join(dir, "voice.wav")];
      vChain = `[5:a]atempo=${tempo.toFixed(3)},adelay=150|150,volume=1.6[v];`;
    }
    const kick = (at: number) => `sine=f=70:d=0.14,afade=t=out:st=0.02:d=0.12,volume=3,adelay=${Math.round(at * 1000)}|${Math.round(at * 1000)}`;
    const goalAt = seconds * 0.425;
    await ff(["-i", join(dir, "music.wav"),
      "-f", "lavfi", "-i", kick(seconds * 0.15),
      "-f", "lavfi", "-i", kick(seconds * 0.38),
      "-f", "lavfi", "-i", `anoisesrc=d=${(seconds - goalAt).toFixed(2)}:c=pink:a=0.9,bandpass=f=900:w=1400,afade=t=in:d=0.25,afade=t=out:st=${(seconds - goalAt - 2.2).toFixed(2)}:d=2.2,adelay=${Math.round(goalAt * 1000)}|${Math.round(goalAt * 1000)}`,
      "-f", "lavfi", "-i", `anoisesrc=d=${seconds}:c=brown:a=0.08,lowpass=f=600`,
      ...vIn,
      "-filter_complex", `${vChain}[0:a]volume=0.35[m];[1:a]aformat=channel_layouts=stereo[k1];[2:a]aformat=channel_layouts=stereo[k2];[3:a]aformat=channel_layouts=stereo,volume=0.9[c];[4:a]aformat=channel_layouts=stereo[amb];`
        + `[m][k1][k2][c][amb]${voice ? "[v]" : ""}amix=inputs=${voice ? 6 : 5}:normalize=0:duration=first,alimiter=limit=0.95[out]`,
      "-map", "[out]", "-ar", "48000", "-ac", "2", "-t", String(seconds), join(dir, "mix.wav")]);
    return await readFile(join(dir, "mix.wav"));
  } finally { await rm(dir, { recursive: true, force: true }); }
}

async function wavSeconds(file: string): Promise<number> {
  const b = await readFile(file);
  const rate = b.readUInt32LE(28); // byte rate
  const i = b.indexOf("data");
  const size = i >= 0 ? b.readUInt32LE(i + 4) : b.length - 44;
  return rate ? Math.min(size, b.length - i - 8) / rate : 0;
}
