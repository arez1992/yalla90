// "Match breakdown" (~65 s, for TikTok's Creator Rewards: over 1 minute, our own animation): a hook question, every
// goal on our animated pitch with the running score, cards, a celebrating cartoon in the corner on each goal, then
// the match numbers and a comment question. US-English voice-over (OpenAI TTS), kicks and crowd on each goal.
// Kits are plain colours (no club or sponsor logos on the players); the crests appear only in the score header.
// API-Football gives no positions: every movement is an illustration (said on screen).
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { Env } from "../env";
import type { Match, MatchEvent } from "../types";
import { FFMPEG } from "./video";
import { musicWav, hashSeed } from "./music";
import { voiceOver } from "./goal3d";
import { openaiFirstJson } from "../ai/gemini";

export interface BdEvent { minute: number; kind: "goal" | "penalty" | "own_goal" | "red" | "yellow"; side: "home" | "away"; player: string; assist?: string }
export interface Breakdown { match: Match; events: BdEvent[]; hook: string; lines: string[]; outro: string; question: string }

const HOOK = 5, OUTRO = 10;
export const KIT = { home: "#e23b3b", away: "#1e9e57" } as const; // no kit colours in the data: a neutral red / green pair
export const breakdownSeconds = () => 65;
const esc = (s: string) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const up = (s: string) => esc(s).toUpperCase();

const PARTICLES = new Set(["da", "de", "do", "dos", "das", "del", "della", "di", "van", "von", "der", "den", "la", "le", "el", "al", "bin", "ben", "jr", "jr.", "junior", "júnior", "filho", "neto"]);
/** The name a player is known by, short enough for a pitch label: "Giuliano Simeone Baldini" → "Simeone",
 *  "Antony Matheus dos Santos" → "Antony", "G. Simeone" → "Simeone", "Vinícius José Paixão de Oliveira Júnior" → "Vinícius". */
export function knownName(full: string): string {
  const raw = (full || "").replace(/\s+/g, " ").trim();
  if (!raw) return "";
  const t = raw.split(" ").filter((w) => !/^[A-Z]\.$/.test(w));
  if (!t.length) return raw;
  if (t.length === 1) return t[0];
  // Portuguese/Brazilian style full names (with da/dos/de or 4+ parts): known by the first name.
  if (t.some((w) => PARTICLES.has(w.toLowerCase())) || t.length >= 4) return t[0];
  if (t.length === 3) return t[1]; // Spanish double surname: first surname.
  return t[t.length - 1];
}

/** Goals (from the full-time post's goal list when given) and cards (API-Football's raw events, when there). */
export function breakdownEvents(m: Match, goals?: MatchEvent[]): BdEvent[] {
  const out: BdEvent[] = [];
  const fromList = Boolean(goals?.length);
  for (const g of goals ?? []) {
    if (g.type === "red_card") { out.push({ minute: g.minute, kind: "red", side: g.team, player: g.player?.name ?? "" }); continue; }
    out.push({ minute: g.minute, kind: g.type === "own_goal" ? "own_goal" : g.type === "penalty" ? "penalty" : "goal", side: g.team, player: g.player?.name ?? "", assist: g.assist?.name || undefined });
  }
  for (const e of (m.rawEvents ?? []) as any[]) {
    if (fromList && e.type === "Goal") continue;
    if (fromList && e.type === "Card" && /red/i.test(e.detail ?? "") && out.some((x) => x.kind === "red" && x.player === e.player?.name)) continue;
    const side = String(e.team?.id) === String(m.home.id) ? "home" : "away";
    const min = Number(e.time?.elapsed ?? 0) + Number(e.time?.extra ?? 0);
    if (e.type === "Goal" && !/missed/i.test(e.detail ?? "")) {
      const og = /own/i.test(e.detail ?? "");
      out.push({ minute: min, kind: og ? "own_goal" : /penalty/i.test(e.detail ?? "") ? "penalty" : "goal", side, player: e.player?.name ?? "", assist: og ? undefined : e.assist?.name || undefined });
    } else if (e.type === "Card" && /red/i.test(e.detail ?? "")) out.push({ minute: min, kind: "red", side, player: e.player?.name ?? "" });
    else if (e.type === "Card" && /yellow/i.test(e.detail ?? "")) out.push({ minute: min, kind: "yellow", side, player: e.player?.name ?? "" });
  }
  // API-Football gives an own goal under the team that benefits. If the sides still do not add up to the final score,
  // the source gave the scorer's team instead: flip the own goals (8 Dec: Sevilla 6-1 Malaga came out as 7-0).
  const score = (flip: boolean) => {
    let h = 0, a = 0;
    for (const e of out) if (e.kind === "goal" || e.kind === "penalty" || e.kind === "own_goal") ((e.kind === "own_goal" && flip) ? e.side !== "home" : e.side === "home") ? h++ : a++;
    return h === m.homeGoals && a === m.awayGoals;
  };
  if (!score(false) && score(true)) for (const e of out) if (e.kind === "own_goal") e.side = e.side === "home" ? "away" : "home";
  return out.sort((a, b) => a.minute - b.minute);
}

/** The voice-over: an AI-written hook and one short line per goal (fallback: plain templates). */
export async function breakdownScript(env: Env, m: Match, events: BdEvent[]): Promise<Pick<Breakdown, "hook" | "lines" | "outro" | "question">> {
  const goals = events.filter((e) => e.kind !== "red" && e.kind !== "yellow");
  const team = (s: "home" | "away") => (s === "home" ? m.home.name : m.away.name);
  const per = Math.max(3.5, (breakdownSeconds() - HOOK - OUTRO) / Math.max(1, goals.length));
  const words = Math.max(6, Math.min(22, Math.floor(per * 2.6)));
  const facts = goals.map((g, i) => `${i + 1}. ${g.minute}' ${team(g.side)} ${g.kind === "own_goal" ? "own goal by " + g.player : g.kind === "penalty" ? "penalty by " + g.player : g.player}${g.assist ? ` (assist ${g.assist})` : ""}`).join("\n");
  const cards = events.filter((e) => e.kind === "red").map((e) => `${e.minute}' red card ${e.player} (${team(e.side)})`).join("\n");
  try {
    const r = await openaiFirstJson<{ hook: string; lines: string[]; outro: string; question: string }>(env,
      `You write the voice-over of a 65-second animated football match breakdown for TikTok, in energetic US English, like a hyped commentator. Use only the facts given; never invent tactics, positions or quotes.`,
      [{ text: `Match: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name} (${m.leagueName}).\nGoals in order:\n${facts}\n${cards ? "Red cards:\n" + cards : ""}\n\nReturn JSON: "hook" = one sharp statement of 4 to 7 words with a twist or contrast, not a question, that makes people need to see how it happened (examples of the style: "Atletico led twice... and still lost." / "11 goals. 1 winner." / "Down to ten men. Still won."); it is shown right after the final score; "lines" = exactly ${goals.length} lines, one per goal in order, each at most ${words} words, naming the scorer and the new score; "outro" = one line (max 12 words) wrapping up; "question" = a short comment question for viewers (max 8 words).` }],
      { type: "OBJECT", properties: { hook: { type: "STRING" }, lines: { type: "ARRAY", items: { type: "STRING" } }, outro: { type: "STRING" }, question: { type: "STRING" } }, required: ["hook", "lines", "outro", "question"] });
    if (r.lines?.length === goals.length && r.hook) return r;
  } catch (e) { console.warn("breakdown script:", String(e).slice(0, 200)); }
  let h = 0, a = 0;
  return {
    hook: m.homeGoals === m.awayGoals ? `${m.homeGoals + m.awayGoals} goals. No winner.` : `${m.homeGoals + m.awayGoals} goals. One winner.`,
    lines: goals.map((g) => { g.side === "home" ? h++ : a++; return `${g.minute} minutes: ${g.player} scores! It's ${h}-${a}.`; }),
    outro: `Full time: ${m.home.name} ${m.homeGoals}, ${m.away.name} ${m.awayGoals}.`,
    question: "Who was the man of the match?",
  };
}

/** A generic cartoon footballer celebrating, made by OpenAI (gpt-image) or else Gemini, in a plain kit colour:
 * never a real player's likeness, no crest, no sponsor, no number. PNG data URI, or undefined (then the SVG cartoon). */
export async function celebrationCharacter(env: Env, colour: string, label: string): Promise<string | undefined> {
  // Made once per kit colour and kept (files table), so each video costs no image call.
  const key = `char/${colour.replace("#", "")}.png`;
  const kept = await env.MEDIA.get(key).catch(() => null);
  if (kept) return `data:image/png;base64,${kept.body.toString("base64")}`;
  const made = await makeCharacter(env, colour, label);
  if (made) await env.MEDIA.put(key, Buffer.from(made.split(",")[1], "base64"), { httpMetadata: { contentType: "image/png" } }).catch(() => {});
  return made;
}
async function makeCharacter(env: Env, colour: string, label: string): Promise<string | undefined> {
  const prompt = `A single generic cartoon football (soccer) player celebrating a goal with both arms raised, joyful, full body, stylised 3D animated-movie look, plain ${label} (${colour}) shirt and white shorts, no logos, no crest, no sponsor, no number, no text, not resembling any real person, transparent background, centred.`;
  if (process.env.OPENAI_API_KEY) {
    // Newest model first; a model without transparent backgrounds gets our own dark background instead.
    const models = [process.env.OPENAI_IMAGE_MODEL, "gpt-image-2.6", "gpt-image-2", "gpt-image-1.5"].filter(Boolean) as string[];
    for (const model of models) for (const transparent of [true, false]) {
      try {
        const res = await fetch("https://api.openai.com/v1/images/generations", { method: "POST", headers: { Authorization: `Bearer ${process.env.OPENAI_API_KEY}`, "Content-Type": "application/json" },
          body: JSON.stringify({ model, prompt: transparent ? prompt : prompt.replace("transparent background", "plain solid very dark green (#05100a) background"), size: "1024x1536", ...(transparent ? { background: "transparent" } : {}), output_format: "png", n: 1 }) });
        const j: any = await res.json();
        if (j?.data?.[0]?.b64_json) return `data:image/png;base64,${j.data[0].b64_json}`;
        console.warn(`character (openai ${model}${transparent ? ", transparent" : ""}):`, JSON.stringify(j?.error ?? j).slice(0, 200));
        if (/does not exist|not found|model/i.test(JSON.stringify(j?.error ?? "")) && !/background/i.test(JSON.stringify(j?.error ?? ""))) break; // next model
      } catch (e) { console.warn("character (openai):", String(e).slice(0, 200)); }
    }
  }
  if (env.GEMINI_API_KEY) {
    try {
      const model = process.env.GEMINI_IMAGE_MODEL || "gemini-2.5-flash-image";
      const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${env.GEMINI_API_KEY}`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contents: [{ parts: [{ text: prompt.replace("transparent background", "plain pure white background") }] }] }) });
      const j: any = await res.json();
      const part = j?.candidates?.[0]?.content?.parts?.find((p: any) => p.inlineData?.data);
      if (part) return `data:${part.inlineData.mimeType || "image/png"};base64,${part.inlineData.data}`;
      console.warn("character (gemini):", JSON.stringify(j?.error ?? j).slice(0, 200));
    } catch (e) { console.warn("character (gemini):", String(e).slice(0, 200)); }
  }
  return undefined;
}

/** Cartoon player (plain kit colour, no logos) for the corner pop-up. */
const toon = (kit: string) => `<svg viewBox="0 0 120 170" width="210" height="300"><g stroke="#05100a" stroke-width="4" stroke-linejoin="round">
<circle cx="60" cy="30" r="22" fill="#f1c9a5"/><path d="M38 22q22-22 44 0" fill="#3a2a1e"/>
<path d="M30 62h60l-6 52H36z" fill="${kit}"/><path class="arm l" d="M32 66L8 20" stroke-width="12" stroke="${kit}"/><path class="arm r" d="M88 66l24-46" stroke-width="12" stroke="${kit}"/>
<path d="M40 114l-6 46M80 114l6 46" stroke-width="12" stroke="#f1f1f1"/></g><circle cx="52" cy="28" r="3" fill="#05100a"/><circle cx="68" cy="28" r="3" fill="#05100a"/><path d="M48 38q12 12 24 0" fill="#05100a"/></svg>`;

export function breakdownHtml(b: Breakdown, crests: { home?: string; away?: string }, logo?: string, chars: { home?: string; away?: string } = {}, fv = false): string {
  return fv ? footvoraStyle(breakdownPage(b, crests, logo, chars, "FOOT <b>VORA</b>")) : breakdownPage(b, crests, logo, chars, "YALLA <b>90</b>");
}
/** FOOTVORA's own look: red accent, near-black background, square red tag (its brand, not Yalla 90's green). */
function footvoraStyle(html: string): string {
  return html.replace(/#7ce21a/gi, "#e3141c").replace(/124,226,26/g, "227,20,28").replace(/#05100a/gi, "#0b0b0d").replace(/#0f3a22/gi, "#2a0b0d").replace(/#b8d8c4/gi, "#d9d9d9")
    .replace(".tag{display:inline-block;background:#e3141c;color:#0b0b0d;", ".tag{display:inline-block;background:#e3141c;color:#fff;border-radius:0!important;transform:skewX(-8deg);")
    .replace(/#1c7a3c/g, "#2b2b30").replace(/#1a6f37/g, "#26262a");
}
function breakdownPage(b: Breakdown, crests: { home?: string; away?: string }, logo: string | undefined, chars: { home?: string; away?: string }, brand: string): string {
  const T = breakdownSeconds(), m = b.match;
  const goals = b.events.filter((e) => e.kind !== "red" && e.kind !== "yellow");
  const per = (T - HOOK - OUTRO) / Math.max(1, goals.length);
  const pc = (s: number) => ((s / T) * 100).toFixed(3) + "%";
  const kit = KIT;
  const crest = (src?: string) => (src ? `<img class="cr" src="${src}">` : "");
  let h = 0, a = 0, css = "", scenes = "", ticks = "";
  goals.forEach((g, i) => {
    const s0 = HOOK + i * per, s1 = s0 + per;
    g.side === "home" ? h++ : a++;
    const seed = hashSeed(`${m.id}:${i}`), lane = [160, 380, 600][seed % 3], pen = g.kind === "penalty";
    const ax = pen ? 380 : 760 - lane, sx = pen ? 380 : 260 + (seed % 240), sy = pen ? 130 : 150 + (seed % 60);
    const tPass = s0 + per * 0.18, tRecv = s0 + per * 0.42, tShot = s0 + per * 0.5, tGoal = s0 + per * 0.6;
    const k = (n: string, frames: string) => { css += `@keyframes ${n}{${frames}}\n.${n}{animation:${n} ${T}s linear forwards}\n`; };
    k(`sc${i}`, `0%,${pc(s0)}{opacity:0}${pc(s0 + 0.3)},${pc(s1 - 0.3)}{opacity:1}${pc(s1)},100%{opacity:0}`);
    k(`b${i}`, `0%,${pc(tPass)}{left:${ax}px;top:${pen ? 150 : 360}px}${pc(tRecv)}{left:${sx}px;top:${sy + 40}px}${pc(tShot)}{left:${sx}px;top:${sy}px}${pc(tGoal)},100%{left:${370 + (seed % 30)}px;top:-30px}`);
    k(`a${i}`, `0%,${pc(s0)}{left:${ax}px;top:${pen ? 520 : 520}px}${pc(tPass)},100%{left:${ax}px;top:${pen ? 150 : 360}px}`);
    k(`s${i}`, `0%,${pc(s0)}{left:${sx - 80}px;top:${sy + 260}px}${pc(tRecv)},100%{left:${sx}px;top:${sy + 40}px}`);
    k(`fl${i}`, `0%,${pc(tGoal)}{opacity:0}${pc(tGoal + 0.08)}{opacity:.55}${pc(tGoal + 0.6)},100%{opacity:0}`);
    k(`pop${i}`, `0%,${pc(tGoal)}{transform:translateY(900px) rotate(-8deg)}${pc(tGoal + 0.35)}{transform:translateY(-20px) rotate(4deg)}${pc(tGoal + 0.6)}{transform:translateY(0) rotate(-3deg)}${pc(Math.min(s1 - 0.3, tGoal + 2.4))}{transform:translateY(0) rotate(3deg)}${pc(Math.min(s1, tGoal + 2.8))},100%{transform:translateY(900px)}`);
    k(`gt${i}`, `0%,${pc(tGoal)}{opacity:0;transform:scale(.7)}${pc(tGoal + 0.25)}{opacity:1;transform:scale(1.08)}${pc(tGoal + 0.45)},${pc(s1 - 0.25)}{opacity:1;transform:none}${pc(s1)},100%{opacity:0}`);
    k(`sb${i}`, `0%,${pc(tGoal)}{opacity:0}${pc(tGoal + 0.1)},100%{opacity:1}`);
    // Labels lean inwards near the touchlines so they never run off the frame.
    const side = (x: number) => (x > 470 ? " nr" : x < 290 ? " nl" : "");
    const att = g.side, def = g.side === "home" ? "away" : "home";
    scenes += `<div class="scene sc${i}"><div class="cam"><div class="pitch"><div class="line half"></div><div class="line circle"></div><div class="line box"></div><div class="line six"></div>${pen ? `<div class="spot"></div>` : ""}</div><div class="goalf"></div>
      <div class="p d" style="left:${(sx + 90) % 700}px;top:${sy + 30}px;background:${kit[def]}"></div><div class="p d" style="left:${(sx + 380) % 700}px;top:${sy + 120}px;background:${kit[def]}"></div><div class="p d" style="left:375px;top:36px;background:#f5c518"></div>
      ${pen || !g.assist ? "" : `<div class="p a${i}" style="background:${kit[att]}"><div class="nm${side(ax)}">${up(knownName(g.assist))}</div></div>`}
      <div class="p s${i}" style="background:${kit[att]}"><div class="nm${side(sx)}">${up(knownName(g.player))}</div></div><div class="ball b${i}"></div></div>
      <div class="flash fl${i}"></div>
      <div class="gt gt${i}"><div class="big">${g.kind === "own_goal" ? "OWN GOAL" : pen ? "PENALTY!" : "GOAL!"}</div><div class="who">${up(knownName(g.player))} ${g.minute}'</div>${g.assist ? `<div class="sub">Assist: ${esc(knownName(g.assist))}</div>` : ""}</div>
      <div class="pop pop${i}">${chars[att] ? `<img class="char" src="${chars[att]}">` : toon(kit[att])}</div></div>`;
    ticks += `<span class="sb sb${i}" data-h="${h}" data-a="${a}">${h} – ${a}</span>`;
    // Cards shown during this goal's scene when they happened between the previous goal and this one.
  });
  const cards = b.events.filter((e) => e.kind === "red" || e.kind === "yellow");
  const cardHtml = cards.map((c, j) => {
    const gi = Math.max(0, goals.findIndex((g) => g.minute >= c.minute)); const idx = gi < 0 ? goals.length - 1 : gi;
    const at = HOOK + idx * per + 0.2;
    css += `@keyframes cd${j}{0%,${pc(at)}{opacity:0;transform:translateX(-120%)}${pc(at + 0.3)},${pc(at + per * 0.9)}{opacity:1;transform:none}${pc(at + per)},100%{opacity:0}}.cd${j}{animation:cd${j} ${T}s linear forwards}\n`;
    return `<div class="card cd${j}"><i class="${c.kind}"></i>${c.minute}' ${up(knownName(c.player))}</div>`;
  }).join("");
  const yc = (s: string) => cards.filter((c) => c.kind === "yellow" && c.side === s).length, rc = (s: string) => cards.filter((c) => c.kind === "red" && c.side === s).length;
  return `<!doctype html><html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:#05100a;font-family:Arial,Helvetica,sans-serif;font-weight:900;color:#fff}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 35%,#0f3a22 0%,#05100a 70%)}
.brand{position:absolute;top:60px;left:60px;display:flex;align-items:center;gap:14px;font-size:34px;z-index:5}.brand img{height:70px}.brand b{color:#7ce21a}
.head{position:absolute;top:170px;left:0;right:0;text-align:center;z-index:5}
.tag{display:inline-block;background:#7ce21a;color:#05100a;font-size:34px;padding:10px 26px;border-radius:8px;letter-spacing:2px}
.score{margin-top:24px;display:flex;align-items:center;justify-content:center;gap:22px;font-size:54px}.cr{width:92px;height:92px;object-fit:contain;filter:drop-shadow(0 4px 10px #000)}
.board{position:relative;display:inline-block;min-width:170px;height:66px}.sb{position:absolute;left:0;right:0;opacity:0;color:#7ce21a}.sb0z{opacity:1}
.min{margin-top:10px;font-size:30px;color:#b8d8c4}
.scene{position:absolute;left:0;right:0;top:0;bottom:0;opacity:0;perspective:1400px;perspective-origin:50% 560px}
.cam{position:absolute;left:50%;top:560px;width:760px;height:1100px;margin-left:-380px;transform-style:preserve-3d;transform-origin:50% 18%;transform:translateY(80px) rotateX(58deg) scale(1.5)}
.pitch{position:absolute;inset:0;background:repeating-linear-gradient(0deg,#1c7a3c 0 110px,#1a6f37 110px 220px);border:6px solid #e8fff0}
.line{position:absolute;border:5px solid rgba(232,255,240,.9)}.half{left:-6px;right:-6px;top:544px;height:0;border-width:5px 0 0 0}.circle{left:280px;top:450px;width:200px;height:200px;border-radius:50%}.box{left:160px;top:-6px;width:440px;height:180px;border-top:0}.six{left:280px;top:-6px;width:200px;height:70px;border-top:0}.spot{position:absolute;left:375px;top:125px;width:10px;height:10px;border-radius:50%;background:#fff}
.goalf{position:absolute;left:310px;top:-46px;width:140px;height:40px;border:5px solid #fff;border-bottom:0;background:repeating-linear-gradient(90deg,rgba(255,255,255,.35) 0 4px,transparent 4px 16px)}
.p{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:4px solid #fff;box-shadow:0 0 14px rgba(0,0,0,.6)}
.nm{position:absolute;left:50%;bottom:54px;transform:translateX(-50%) rotateX(-58deg);transform-origin:50% 100%;white-space:nowrap;font-size:22px;background:rgba(5,16,10,.88);padding:6px 12px;border-radius:6px;border-left:6px solid #7ce21a;max-width:300px;overflow:hidden;text-overflow:ellipsis}.nm.nr{left:auto;right:-8px;transform:rotateX(-58deg)}.nm.nl{left:-8px;transform:rotateX(-58deg)}
.ball{position:absolute;width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#fff,#bbb);box-shadow:0 0 18px #fff}
.flash{position:absolute;inset:0;background:#7ce21a;opacity:0}
.gt{position:absolute;z-index:3;left:60px;right:60px;top:1480px;text-align:center;opacity:0;text-shadow:0 4px 20px #000;background:linear-gradient(180deg,transparent,rgba(5,16,10,.9) 25%,rgba(5,16,10,.9) 75%,transparent);padding:28px 0}
.gt .big{font-size:110px;color:#7ce21a;line-height:1}.gt .who{font-size:56px;margin-top:12px}.gt .sub{font-size:34px;color:#b8d8c4;margin-top:10px}
.pop{position:absolute;left:50%;width:200px;margin-left:-100px;bottom:445px;text-align:center;transform:translateY(900px);z-index:2}.pop .char{height:270px;border-radius:22px;filter:drop-shadow(0 10px 20px rgba(0,0,0,.6))}.pop svg{width:160px;height:230px}.pop .arm{transform-box:fill-box}
.card{position:absolute;left:40px;top:470px;display:flex;align-items:center;gap:14px;font-size:30px;background:rgba(5,16,10,.9);padding:12px 20px;border-radius:10px;opacity:0;z-index:6}.card i{width:30px;height:42px;border-radius:4px}.card .yellow{background:#f5c518}.card .red{background:#e0262f}
.hook,.outro{position:absolute;left:70px;right:70px;opacity:0;text-align:center}
/* Hook (owner, 7 Dec): the ending first. Second 0: both crests slam in face to face with the final score and a
   shake (crowd roar on the sound); then the sharp line; then "REWIND" into the first goal. No silent, no fade-in. */
.hook{top:600px;opacity:1;animation:hk ${T}s linear forwards}@keyframes hk{0%,${pc(HOOK - 0.35)}{opacity:1}${pc(HOOK)},100%{opacity:0}}
.fo{display:flex;align-items:center;justify-content:center;gap:30px;animation:shake ${T}s linear forwards}
.fo img,.fo .ph{width:230px;height:230px;object-fit:contain;filter:drop-shadow(0 10px 30px rgba(0,0,0,.7))}.fo .ph{display:flex;align-items:center;justify-content:center;font-size:90px;border:6px solid #7ce21a;border-radius:50%}
.fo .l{animation:inl ${T}s cubic-bezier(.2,1.6,.4,1) forwards}.fo .r{animation:inr ${T}s cubic-bezier(.2,1.6,.4,1) forwards}
@keyframes inl{0%{transform:translateX(-600px) rotate(-30deg)}${pc(0.28)},100%{transform:none}}@keyframes inr{0%{transform:translateX(600px) rotate(30deg)}${pc(0.28)},100%{transform:none}}
.fs{font-size:170px;line-height:1;color:#7ce21a;text-shadow:0 0 40px rgba(124,226,26,.6);animation:pop ${T}s linear forwards}
@keyframes pop{0%{transform:scale(2.4)}${pc(0.25)}{transform:scale(.92)}${pc(0.4)},100%{transform:scale(1)}}
@keyframes shake{0%,${pc(0.25)}{transform:none}${pc(0.3)}{transform:translate(-14px,8px)}${pc(0.35)}{transform:translate(12px,-10px)}${pc(0.4)}{transform:translate(-8px,6px)}${pc(0.45)}{transform:translate(6px,-4px)}${pc(0.5)},100%{transform:none}}
.ft{margin-top:26px;font-size:40px;letter-spacing:6px;color:#b8d8c4}
.hook .q{margin-top:70px;font-size:84px;line-height:1.08;opacity:0;animation:ql ${T}s linear forwards}@keyframes ql{0%,${pc(1.1)}{opacity:0;transform:translateY(40px) scale(.9)}${pc(1.35)},100%{opacity:1;transform:none}}.hook .q b{color:#7ce21a}
.rw{margin-top:60px;display:inline-block;background:#7ce21a;color:#05100a;font-size:46px;padding:12px 30px;border-radius:10px;opacity:0;animation:rw ${T}s linear forwards}@keyframes rw{0%,${pc(HOOK - 1.1)}{opacity:0;transform:scale(.6)}${pc(HOOK - 0.9)},100%{opacity:1;transform:none}}
.head .score{animation:hs ${T}s linear forwards}@keyframes hs{0%,${pc(HOOK - 0.2)}{opacity:0}${pc(HOOK)},100%{opacity:1}}
.outro{top:560px;animation:ou ${T}s linear forwards}@keyframes ou{0%,${pc(T - OUTRO)}{opacity:0;transform:translateY(40px)}${pc(T - OUTRO + 0.5)},100%{opacity:1;transform:none}}
.stats{margin:0 auto;width:860px;background:rgba(5,16,10,.88);border:3px solid #7ce21a;border-radius:24px;padding:36px 40px}
.row{display:flex;justify-content:space-between;align-items:center;font-size:46px;padding:16px 0;border-bottom:2px solid rgba(255,255,255,.12)}.row span{color:#b8d8c4;font-size:32px}
.ask{margin-top:50px;font-size:62px;line-height:1.15}.ask b{color:#7ce21a}
.note{position:absolute;bottom:70px;left:0;right:0;text-align:center;font:600 24px Arial,sans-serif;color:rgba(255,255,255,.55);z-index:6;animation:nt ${T}s linear forwards}@keyframes nt{0%,${pc(T - OUTRO)}{opacity:1}${pc(T - OUTRO + 0.3)},100%{opacity:0}}
${css}</style></head><body><div class="bg"></div>
<div class="brand">${logo ? `<img src="${logo}">` : ""}${brand}</div>
<div class="head"><div class="tag">MATCH BREAKDOWN</div>
<div class="score">${crest(crests.home)}<span>${esc(teamCode(m.home))}</span><span class="board"><span class="sb sb0z">0 – 0</span>${ticks}</span><span>${esc(teamCode(m.away))}</span>${crest(crests.away)}</div>
<div class="min">${up(m.leagueName ?? "")}${m.round ? " · " + up(m.round) : ""}</div></div>
<div class="hook"><div class="fo">${crests.home ? `<img class="l" src="${crests.home}">` : `<div class="ph l">${esc(teamCode(m.home)).slice(0, 3)}</div>`}<div class="fs">${m.homeGoals}–${m.awayGoals}</div>${crests.away ? `<img class="r" src="${crests.away}">` : `<div class="ph r">${esc(teamCode(m.away)).slice(0, 3)}</div>`}</div>
<div class="ft">FULL TIME</div><div class="q">${esc(b.hook).replace(/(\.\.\.|…)\s*(.+)$/, "$1<br><b>$2</b>")}</div><div class="rw">⏪ REWIND</div></div>
${scenes}${cardHtml}
<div class="outro"><div class="stats">
<div class="row">${m.homeGoals}<span>GOALS</span>${m.awayGoals}</div>
<div class="row">${goals.filter((g) => g.side === "home" && g.assist).length}<span>ASSISTED GOALS</span>${goals.filter((g) => g.side === "away" && g.assist).length}</div>
<div class="row">${goals.filter((g) => g.side === "home" && g.minute > 45).length}<span>2ND-HALF GOALS</span>${goals.filter((g) => g.side === "away" && g.minute > 45).length}</div>
<div class="row">${yc("home")}<span>YELLOW CARDS</span>${yc("away")}</div>
<div class="row" style="border:0">${rc("home")}<span>RED CARDS</span>${rc("away")}</div></div>
<div class="ask">${esc(b.question)}<br><b>COMMENT BELOW 👇</b></div></div>
<div class="note">Animated illustration · positions approximate</div>
<style>.sb0z{animation:z0 ${T}s linear forwards}@keyframes z0{0%,${goals.length ? pc(HOOK + per * 0.6) : "100%"}{opacity:1}${goals.length ? pc(HOOK + per * 0.6 + 0.1) : "100%"},100%{opacity:0}}
${goals.map((_, i) => `.sb${i}{animation:sbx${i} ${T}s linear forwards}@keyframes sbx${i}{0%,${pc(HOOK + i * per + per * 0.6)}{opacity:0}${pc(HOOK + i * per + per * 0.6 + 0.1)},${i + 1 < goals.length ? pc(HOOK + (i + 1) * per + per * 0.6) : "100%"}{opacity:1}${i + 1 < goals.length ? pc(HOOK + (i + 1) * per + per * 0.6 + 0.1) + ",100%{opacity:0}" : ""}}`).join("\n")}</style>
</body></html>`;
}

function ffmpeg(args: string[]): Promise<void> {
  return new Promise((ok, bad) => {
    const p = spawn(FFMPEG, ["-y", "-loglevel", "error", ...args]);
    let err = ""; p.stderr.on("data", (d) => { err += d; });
    p.on("error", bad); p.on("close", (c) => (c === 0 ? ok() : bad(new Error(`ffmpeg ${c}: ${err.slice(0, 300)}`))));
  });
}
async function wavSeconds(file: string): Promise<number> {
  const b = await readFile(file); const rate = b.readUInt32LE(28), i = b.indexOf("data");
  return rate ? Math.min(b.readUInt32LE(i + 4), b.length - i - 8) / rate : 0;
}

/** Sound: music bed, a voice line at the start of each part (sped up to fit), kicks and a crowd roar on every goal. */
export async function breakdownAudio(b: Breakdown, seed: string): Promise<Buffer> {
  const T = breakdownSeconds();
  const goals = b.events.filter((e) => e.kind !== "red" && e.kind !== "yellow");
  const per = (T - HOOK - OUTRO) / Math.max(1, goals.length);
  const dir = await mkdtemp(join(tmpdir(), "bd-"));
  try {
    await writeFile(join(dir, "music.wav"), musicWav(T, hashSeed(seed), "normal", "a"));
    const parts: { text: string; at: number; room: number }[] = [
      { text: `${b.match.homeGoals}–${b.match.awayGoals}! ${b.hook}`, at: 0.35, room: HOOK - 0.5 },
      ...b.lines.map((t, i) => ({ text: t, at: HOOK + i * per + 0.1, room: per - 0.25 })),
      { text: `${b.outro} ${b.question} Comment below!`, at: T - OUTRO + 0.3, room: OUTRO - 0.6 },
    ];
    const inputs: string[] = ["-i", join(dir, "music.wav")], chains: string[] = ["[0:a]volume=0.28[m]"], mix = ["[m]"];
    let n = 1;
    for (const [i, p] of parts.entries()) {
      const v = await voiceOver(p.text).catch(() => undefined);
      if (!v) continue;
      const f = join(dir, `v${i}.wav`); await writeFile(f, v);
      const tempo = Math.min(1.45, Math.max(1, (await wavSeconds(f)) / p.room));
      inputs.push("-i", f); const ms = Math.round(p.at * 1000);
      chains.push(`[${n}:a]atempo=${tempo.toFixed(3)},atrim=0:${p.room.toFixed(2)},aformat=channel_layouts=stereo,adelay=${ms}|${ms},volume=1.7[v${n}]`); mix.push(`[v${n}]`); n++;
    }
    // Second 0: an impact hit and the crowd (the final score slams in), so the video never starts silent.
    inputs.push("-f", "lavfi", "-i", "sine=f=48:d=0.7");
    chains.push(`[${n}:a]afade=t=out:st=0.05:d=0.65,volume=5,aformat=channel_layouts=stereo[k${n}]`); mix.push(`[k${n}]`); n++;
    inputs.push("-f", "lavfi", "-i", "anoisesrc=d=3.2:c=pink:a=0.9");
    chains.push(`[${n}:a]bandpass=f=900:w=1400,afade=t=out:st=1.6:d=1.6,volume=0.9,aformat=channel_layouts=stereo[c${n}]`); mix.push(`[c${n}]`); n++;
    goals.forEach((_, i) => {
      const s0 = HOOK + i * per;
      for (const t of [s0 + per * 0.18, s0 + per * 0.5]) {
        const ms = Math.round(t * 1000);
        inputs.push("-f", "lavfi", "-i", `sine=f=70:d=0.14`);
        chains.push(`[${n}:a]afade=t=out:st=0.02:d=0.12,volume=3,aformat=channel_layouts=stereo,adelay=${ms}|${ms}[k${n}]`); mix.push(`[k${n}]`); n++;
      }
      const g = Math.round((s0 + per * 0.6) * 1000), d = Math.min(3, per * 0.8);
      inputs.push("-f", "lavfi", "-i", `anoisesrc=d=${d.toFixed(2)}:c=pink:a=0.9`);
      chains.push(`[${n}:a]bandpass=f=900:w=1400,afade=t=in:d=0.2,afade=t=out:st=${(d - 1.2).toFixed(2)}:d=1.2,volume=0.8,aformat=channel_layouts=stereo,adelay=${g}|${g}[c${n}]`); mix.push(`[c${n}]`); n++;
    });
    await ffmpeg([...inputs, "-filter_complex", `${chains.join(";")};${mix.join("")}amix=inputs=${mix.length}:normalize=0:duration=first,alimiter=limit=0.95[out]`,
      "-map", "[out]", "-ar", "48000", "-ac", "2", "-t", String(T), join(dir, "mix.wav")]);
    return await readFile(join(dir, "mix.wav"));
  } finally { await rm(dir, { recursive: true, force: true }); }
}

/** Everything the video needs, from a full-time post's data ({ match, goals }). */
export async function breakdownVideo(env: Env, d: { match: Match; goals?: MatchEvent[] }, fv: boolean, crestOf: (m: Match) => Promise<{ home?: string; away?: string }>, logo: string):
  Promise<{ html: string; seconds: number; audio: Buffer; final: true }> {
  const m = d.match, events = breakdownEvents(m, d.goals);
  if (!events.some((e) => e.kind !== "red" && e.kind !== "yellow")) throw new Error("breakdown: no goals");
  const b: Breakdown = { match: m, events, ...(await breakdownScript(env, m, events)) };
  const [ch, ca] = await Promise.all([celebrationCharacter(env, KIT.home, "red"), celebrationCharacter(env, KIT.away, "green")]);
  return { html: breakdownHtml(b, await crestOf(m), logo, { home: ch, away: ca }, fv), seconds: breakdownSeconds(), audio: await breakdownAudio(b, `${m.id}${fv ? ":fv" : ""}`), final: true };
}

/** 3-letter club code fans know (API "short" gives "REA" for Real Betis, read as Real Madrid). */
const CODES: Record<string, string> = { "real madrid": "RMA", "real betis": "BET", "real sociedad": "RSO", "atletico madrid": "ATM", "athletic club": "ATH",
  "manchester united": "MUN", "manchester city": "MCI", "tottenham": "TOT", "newcastle": "NEW", "aston villa": "AVL", "inter": "INT", "ac milan": "MIL",
  "as roma": "ROM", "bayern munich": "BAY", "bayern münchen": "BAY", "borussia dortmund": "BVB", "paris saint germain": "PSG", "rb leipzig": "RBL", "bayer leverkusen": "LEV" };
export function teamCode(t: { name: string; short?: string }): string {
  const plain = t.name.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  if (CODES[plain]) return CODES[plain];
  const words = plain.replace(/[^a-z ]/g, " ").split(/\s+/).filter(Boolean);
  const lead = new Set(["real", "fc", "ac", "as", "ss", "sc", "cf", "rc", "cd", "ud", "sd", "club", "sporting", "atletico", "athletic", "borussia", "olympique", "rb", "vfb", "vfl", "1."]);
  const main = words.find((w) => !lead.has(w)) ?? words[0] ?? "";
  if (t.short && t.short.length === 3 && !lead.has(words[0] ?? "")) return t.short.toUpperCase();
  return main.slice(0, 3).toUpperCase();
}
