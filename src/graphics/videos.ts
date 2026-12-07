// Animated videos (1080x1920, Reels / TikTok) for every post kind except goals (see video.ts).
// Same colours and fonts as the image templates, so a dashboard theme (applyTheme) restyles them too.
import type { LeaderRow, Lineup, Match, MatchEvent, StandingRow, Team } from "../types";
import type { Assets } from "./templates";
import { fitName } from "./templates";
import type { MatchStats } from "../sources/football";
import { crestFallback, sourceLabel, type NewsTier } from "./brand";
import { TIER_CLASS, TIER_CSS_VIDEO, TIER_PILL, TIER_TOP } from "./templates";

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
export const esc = (s: unknown) => clean(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
const up = (s: string) => esc(String(s ?? "").toUpperCase());
const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;

export interface VideoPage { html: string; seconds: number; fps?: number; audio?: Buffer; final?: boolean } // final: own sound and brand, used as made

const CSS = `*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}
.bg{position:absolute;inset:-200px;background:repeating-linear-gradient(115deg,rgba(124,226,26,.07) 0 90px,transparent 90px 200px);animation:drift 14s linear both}
.glow{position:absolute;left:50%;top:420px;width:1600px;height:1200px;margin:-600px 0 0 -800px;border-radius:50%;background:radial-gradient(ellipse,rgba(124,226,26,.28),transparent 62%);animation:fadeIn 1s .5s both}
.wipe{position:absolute;inset:0;background:#7CE21A;z-index:50;transform-origin:left;animation:wipe .9s cubic-bezier(.7,0,.3,1) both}
.top{position:absolute;top:70px;left:70px;right:70px;display:flex;justify-content:space-between;align-items:center;animation:down .6s .6s both}
.top img{width:140px;height:140px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:800;font-size:38px;letter-spacing:4px;color:#7CE21A}.league .b{font-weight:600;font-size:30px;color:#d5dccf}
.title{position:absolute;left:70px;right:70px;top:270px;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:150px;line-height:.9;animation:slam .6s .8s cubic-bezier(.2,1.5,.4,1) both}
.title span{color:#7CE21A}
.foot{position:absolute;left:70px;right:70px;bottom:70px;display:flex;justify-content:space-between;align-items:center;border-top:3px solid rgba(124,226,26,.5);padding-top:24px;animation:fadeUp .5s 1s both}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:46px;letter-spacing:3px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:30px;color:#C9D1C4;font-style:italic}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:44px;padding:4px 22px;border-radius:10px;display:inline-block}
.crest{flex:none;width:84px;height:84px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:30px;overflow:hidden}
.crest img{width:82%;height:82%;object-fit:contain;filter:drop-shadow(0 4px 10px rgba(0,0,0,.45))}
.in{animation:fadeUp .5s both}.inR{animation:slideR .5s cubic-bezier(.2,1,.3,1) both}.pop{animation:pop .45s cubic-bezier(.2,1.6,.4,1) both}
@keyframes wipe{0%{transform:scaleX(0)}45%{transform:scaleX(1);transform-origin:left}55%{transform:scaleX(1);transform-origin:right}100%{transform:scaleX(0);transform-origin:right}}
@keyframes slam{0%{transform:scale(2.6);opacity:0}100%{transform:none;opacity:1}}
@keyframes fadeUp{0%{transform:translateY(50px);opacity:0}100%{transform:none;opacity:1}}
@keyframes slideR{0%{transform:translateX(-120px);opacity:0}100%{transform:none;opacity:1}}
@keyframes pop{0%{transform:scale(0);opacity:0}100%{transform:none;opacity:1}}
@keyframes down{0%{transform:translateY(-60px);opacity:0}100%{transform:none;opacity:1}}
@keyframes drift{0%{transform:translateX(0)}100%{transform:translateX(260px)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}`;

// Background: a pattern (5 kinds, chosen per post) and, when found, a free-licensed photo with its credit.
const PATTERNS = [
  "repeating-linear-gradient(115deg,rgba(124,226,26,.07) 0 90px,transparent 90px 200px)",
  "repeating-linear-gradient(45deg,rgba(124,226,26,.07) 0 50px,transparent 50px 130px)",
  "linear-gradient(rgba(124,226,26,.07) 2px,transparent 2px) 0 0/90px 90px,linear-gradient(90deg,rgba(124,226,26,.07) 2px,transparent 2px) 0 0/90px 90px",
  "repeating-radial-gradient(circle at 50% 30%,rgba(124,226,26,.08) 0 3px,transparent 3px 70px)",
  "repeating-linear-gradient(90deg,rgba(124,226,26,.06) 0 120px,transparent 120px 240px)",
];
const GRAIN = `url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")`;

/**
 * Everything behind the content: pattern, colour-graded photo (or moving light orbs), a huge outlined word,
 * floating particles, a light sweep, vignette and film grain. Deterministic, so every frame is reproducible.
 */
export function backLayer(a: Assets): string {
  const v = a.variant ?? 0;
  const parts = Array.from({ length: 26 }, (_, i) => {
    const x = (i * 37 + v * 13) % 100, size = 4 + ((i * 7) % 9), dur = 7 + (i % 5) * 1.5, delay = -((i * 1.3) % dur);
    return `<i style="left:${x}%;width:${size}px;height:${size}px;animation-duration:${dur}s;animation-delay:${delay.toFixed(1)}s;opacity:${(0.25 + (i % 4) * 0.15).toFixed(2)}"></i>`;
  }).join("");
  const word = a.word ? `<div class="bigword c">${esc(a.word.toUpperCase())}</div>` : "";
  const photo = a.backdrop
    ? `<img class="bgph" src="${a.backdrop.src}" alt=""><div class="grade"></div><div class="bgsh"></div>`
    : `<div class="orb o1"></div><div class="orb o2"></div>`;
  return `<style>.bg{background:${PATTERNS[v % PATTERNS.length]}}
.bgph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 25%;filter:saturate(1.15) contrast(1.1);animation:zoom 14s linear both,fadeIn 1.2s .6s both}
.grade{position:absolute;inset:0;background:linear-gradient(160deg,rgba(124,226,26,.35),rgba(10,13,10,.2) 55%);mix-blend-mode:color;animation:fadeIn 1.2s .6s both}
.bgsh{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.45) 0%,rgba(10,13,10,.62) 30%,rgba(10,13,10,.88) 62%,#0A0D0A 100%)}
.orb{position:absolute;border-radius:50%;filter:blur(90px);opacity:.55}
.o1{width:820px;height:820px;left:-260px;top:120px;background:rgba(124,226,26,.55);animation:orb1 14s ease-in-out infinite alternate}
.o2{width:700px;height:700px;right:-240px;top:1000px;background:rgba(124,226,26,.32);animation:orb2 12s ease-in-out infinite alternate}
.bigword{position:absolute;left:0;top:${[1180, 260, 980, 1420, 640][v % 5]}px;white-space:nowrap;font-weight:900;font-style:italic;font-size:420px;line-height:1;color:transparent;-webkit-text-stroke:3px rgba(124,226,26,.22);animation:wordDrift 14s linear both}
.parts i{position:absolute;bottom:-30px;border-radius:50%;background:#7CE21A;box-shadow:0 0 12px rgba(124,226,26,.9);animation-name:floatUp;animation-timing-function:linear;animation-iteration-count:infinite}
.sweep{position:absolute;top:-20%;left:-60%;width:40%;height:140%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.13),transparent);transform:skewX(-20deg);animation:sweep 1.3s 1.1s ease-in-out both,sweep2 1.6s 5.5s ease-in-out both;z-index:4;pointer-events:none}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(0,0,0,.55) 100%);pointer-events:none}
.grain{position:absolute;inset:0;background-image:${GRAIN};opacity:.07;mix-blend-mode:overlay;z-index:4;pointer-events:none}
.credit{position:absolute;right:70px;bottom:28px;font-size:18px;color:rgba(255,255,255,.55);z-index:5;max-width:900px;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@keyframes orb1{0%{transform:translate(0,0)}100%{transform:translate(240px,180px)}}
@keyframes orb2{0%{transform:translate(0,0)}100%{transform:translate(-220px,-260px)}}
@keyframes wordDrift{0%{transform:translateX(5%)}100%{transform:translateX(-35%)}}
@keyframes floatUp{0%{transform:translateY(0)}100%{transform:translateY(-2000px)}}
@keyframes sweep{0%{left:-60%}100%{left:130%}}
@keyframes sweep2{0%{left:-60%}100%{left:130%}}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}</style>
${photo}${word}<div class="parts">${parts}</div><div class="vig"></div><div class="grain"></div><div class="sweep"></div>${a.backdrop ? `<div class="credit">Photo: ${esc(a.backdrop.credit)}</div>` : ""}`;
}

export function page(a: Assets, top1: string, top2: string, body: string, css = "", seconds = 10): VideoPage {
  return {
    seconds,
    html: `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,700;0,800;1,900&family=Barlow:wght@600;700&display=block" rel="stylesheet">
<style>${CSS}${css}</style></head><body data-video>
<div class="bg"></div>${backLayer(a)}<div class="glow"></div>
<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${up(top1)}</div><div class="b">${esc(top2)}</div></div></div>
${body}
<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>
<div class="wipe"></div></body></html>`,
  };
}

export const crest = (a: Assets, t: Team, style = "") => `<div class="crest" style="${style}">${a.crests[t.id] ? `<img src="${a.crests[t.id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc(t.short)}">`}</div>`;

// ---------- matches of the day ----------
export function fixturesVideo(dateLabel: string, matches: Match[], tz: string, a: Assets): VideoPage {
  const time = (iso: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
  // All of the day's matches in one video: grouped by league (leagues in kick-off order), shown a page at a time.
  // A page holds what fits between the title and the footer (inside the Reels/TikTok safe zone), so nothing overlaps.
  const sorted = [...matches].sort((x, y) => x.kickoff.localeCompare(y.kickoff));
  const byLeague = new Map<string, Match[]>();
  for (const m of sorted) byLeague.set(m.leagueName, [...(byLeague.get(m.leagueName) ?? []), m]);
  const ROOM = 960, HEAD = 58, GAP = 12;
  const rowH = (m: Match) => (Math.max(m.home.name.length, m.away.name.length) > 15 ? 122 : 92) + GAP;
  type Line = { head?: string; m?: Match };
  const pages: Line[][] = [];
  let cur: Line[] = [], used = 0;
  const flush = () => { if (cur.length) pages.push(cur); cur = []; used = 0; };
  for (const [lg, ms] of byLeague) {
    for (let j = 0; j < ms.length; j++) {
      const needHead = j === 0 || cur.length === 0;
      const h = rowH(ms[j]) + (needHead ? HEAD : 0);
      if (used + h > ROOM && cur.length) flush();
      if (j === 0 || cur.length === 0) { cur.push({ head: j === 0 ? lg : `${lg} (cont.)` }); used += HEAD; }
      cur.push({ m: ms[j] }); used += rowH(ms[j]);
    }
  }
  flush();
  const PER = Math.max(5.5, Math.min(8, 3.5 + 0.45 * Math.max(...pages.map((pg) => pg.filter((l) => l.m).length))));
  const START = 1.3;
  const body = pages.map((pg, pi) => {
    const t0 = START + pi * PER, t1 = pi === pages.length - 1 ? 999 : t0 + PER;
    let k = 0;
    const lines = pg.map((l) => {
      const delay = d(t0 + 0.15 + k++ * 0.12);
      if (l.head) return `<div class="lg in" style="${delay}">${up(l.head)}</div>`;
      const m = l.m!;
      return `<div class="row inR" style="${delay}"><div class="t r">${esc(m.home.name)}${crest(a, m.home, "width:76px;height:76px")}</div><div class="pill">${time(m.kickoff)}</div><div class="t">${crest(a, m.away, "width:76px;height:76px")}${esc(m.away.name)}</div></div>`;
    }).join("");
    const counter = pages.length > 1 ? `<div class="pg">${pi + 1}/${pages.length}</div>` : "";
    return `<div class="list" style="${pi === pages.length - 1 ? `animation:sceneIn .5s ${t0.toFixed(2)}s both` : `animation:sceneIn .5s ${t0.toFixed(2)}s both,sceneOut .45s ${(t1 - 0.45).toFixed(2)}s forwards`}">${counter}${lines}</div>`;
  }).join("");
  const seconds = Math.min(90, START + pages.length * PER + 2);
  return page(a, "MATCH DAY", `${dateLabel} · ${sorted.length} matches`, `<div class="title">TODAY'S<br><span>MATCHES</span></div>${body}`,
  `.list{position:absolute;left:60px;right:60px;top:600px;display:flex;flex-direction:column;gap:${GAP}px}
.pg{position:absolute;right:0;top:-62px;font-family:'Barlow Condensed';font-weight:800;font-size:40px;color:#7CE21A}
.lg{font-family:'Barlow Condensed';font-weight:700;font-size:32px;letter-spacing:4px;color:#7CE21A;height:46px;line-height:46px}
.row{display:grid;grid-template-columns:1fr 160px 1fr;align-items:center;gap:16px;background:rgba(255,255,255,.07);border-radius:14px;padding:14px 20px;min-height:64px}
.row .pill{text-align:center;font-size:38px}.t{display:flex;align-items:center;gap:14px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;line-height:1}.t.r{justify-content:flex-end;text-align:right}
.t .crest img{width:82%;height:82%}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}`, seconds);
}

// ---------- full time ----------
export function fulltimeVideo(m: Match, goals: MatchEvent[], potm: string | undefined, a: Assets, stats?: MatchStats): VideoPage {
  // With stats: scorers first, then (from 6.5 s) a match-stats panel in the same place.
  const ST = 6.5;
  const fmt = (x: number) => (Number.isInteger(x) ? String(x) : x.toFixed(1));
  const statRow = (label: string, v: [number, number], i: number, pct = false) => {
    const sum = v[0] + v[1] || 1, l = Math.round((v[0] / sum) * 100);
    return `<div class="st in" style="${d(ST + 0.3 + i * 0.18)}"><div class="sv">${fmt(v[0])}${pct ? "%" : ""}</div><div class="sm"><div class="sl">${label}</div><div class="sb"><i style="width:${l}%"></i><b style="width:${100 - l}%"></b></div></div><div class="sv r">${fmt(v[1])}${pct ? "%" : ""}</div></div>`;
  };
  const statsHtml = stats ? `<div class="stats" style="animation:fadeIn .4s ${ST.toFixed(2)}s both">${[
    statRow("POSSESSION", stats.possession, 0, true), statRow("SHOTS", stats.shots, 1), statRow("ON TARGET", stats.onTarget, 2),
    stats.xg ? statRow("EXPECTED GOALS (xG)", stats.xg, 3) : statRow("CORNERS", stats.corners, 3)].join("")}</div>` : "";
  const out = stats ? `style="animation:fadeOut .4s ${(ST - 0.5).toFixed(2)}s forwards"` : "";
  const list = (side: "home" | "away", base: number) => goals.filter((g) => g.team === side).map((g, i) =>
    `<div class="in" style="${d(base + i * 0.2)}">${esc(g.player.name)} <span style="color:#7CE21A">${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</span></div>`).join("");
  const winner = m.homeGoals > m.awayGoals ? m.home : m.awayGoals > m.homeGoals ? m.away : null;
  const emblem = (winner && a.crests[winner.id]) || a.logo;
  return page(a, m.leagueName, m.venue ?? m.round ?? "", `
<img class="emblem" src="${emblem}" alt="">
<div class="ft"><span class="c">FULL TIME</span></div>
<div class="bar"><div class="team">${crest(a, m.home)}${fitName(m.home.name)}</div><div class="score c">${m.homeGoals}<span>–</span>${m.awayGoals}</div><div class="team r">${fitName(m.away.name)}${crest(a, m.away)}</div></div>
<div class="first" ${out}><div class="goals"><div>${list("home", 3.2)}</div><div style="text-align:right">${list("away", 3.3)}</div></div>
${potm ? `<div class="potm in" style="${d(4.6)}"><div>PLAYER OF THE MATCH</div><div class="c">${up(potm)}</div></div>` : ""}</div>${statsHtml}`,
  `.emblem{position:absolute;left:50%;top:290px;width:460px;height:460px;margin-left:-230px;object-fit:contain;filter:drop-shadow(0 0 70px rgba(124,226,26,.45));animation:pop .8s 1s cubic-bezier(.2,1.4,.4,1) both}
.ft{position:absolute;left:0;right:0;top:800px;text-align:center;animation:slam .6s 1.6s cubic-bezier(.2,1.5,.4,1) both}
.ft span{display:inline-block;background:#7CE21A;color:#0A0D0A;font-style:italic;font-weight:900;font-size:130px;line-height:1;padding:6px 40px;border-radius:16px}
.bar{position:absolute;left:60px;right:60px;top:1010px;display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.92);border:3px solid rgba(124,226,26,.75);border-radius:22px;padding:22px 30px;animation:fadeUp .6s 2.3s both}
.team{display:flex;align-items:center;gap:16px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;width:330px;line-height:1}.team.r{justify-content:flex-end;text-align:right}
.score{font-weight:800;font-size:124px;line-height:1;white-space:nowrap}.score span{color:#7CE21A;padding:0 12px}
.goals{position:absolute;left:80px;right:80px;top:1220px;display:grid;grid-template-columns:1fr 1fr;gap:24px;font-size:36px;font-weight:600}.goals>div{display:flex;flex-direction:column;gap:12px}
.potm{position:absolute;left:0;right:0;top:1560px;text-align:center}.potm div:first-child{font-weight:700;font-size:26px;letter-spacing:4px;color:#7CE21A}.potm .c{font-weight:800;font-size:64px}
.stats{position:absolute;left:70px;right:70px;top:1200px;display:flex;flex-direction:column;gap:22px}
.st{display:grid;grid-template-columns:150px 1fr 150px;align-items:center;gap:20px}
.sv{font-family:'Barlow Condensed';font-weight:800;font-size:64px;line-height:1}.sv.r{text-align:right}
.sl{text-align:center;font-weight:700;font-size:26px;letter-spacing:3px;color:#C9D1C4;margin-bottom:10px}
.sb{display:flex;height:16px;border-radius:8px;overflow:hidden;background:rgba(255,255,255,.08)}.sb i{background:#7CE21A}.sb b{background:#fff;opacity:.85}
@keyframes fadeOut{0%{opacity:1}100%{opacity:0}}`, stats ? 13 : 10);
}

// ---------- league table ----------
export function standingsVideo(leagueName: string, rows: StandingRow[], a: Assets): VideoPage {
  const r = rows.slice(0, 10).map((s, i) => `<div class="srow inR ${s.rank <= 4 ? "cl" : ""}" style="${d(1.5 + i * 0.25)}"><div class="c rk">${s.rank}</div>${crest(a, s.team, "width:62px;height:62px")}<div class="c nm">${esc(s.team.name)}</div><div>${s.played}</div><div>${s.goalDiff > 0 ? "+" : ""}${s.goalDiff}</div><div class="c pts">${s.points}</div></div>`).join("");
  return page(a, leagueName, "Top 10", `<div class="title">LEAGUE<br><span>TABLE</span></div>
<div class="tbl"><div class="hd in" style="${d(1.3)}"><div>#</div><div></div><div>TEAM</div><div>P</div><div>GD</div><div>PTS</div></div>${r}</div>`,
  `.tbl{position:absolute;left:50px;right:50px;top:600px;display:flex;flex-direction:column;gap:10px}
.hd,.srow{display:grid;grid-template-columns:60px 76px 1fr 80px 90px 100px;align-items:center;gap:10px;padding:0 20px;text-align:center}
.hd{font-size:24px;font-weight:700;letter-spacing:2px;color:#C9D1C4}.hd div:nth-child(3){text-align:left}
.srow{background:rgba(255,255,255,.06);border-radius:12px;padding:12px 20px;font-size:34px;font-weight:600}.srow.cl{background:rgba(124,226,26,.14)}
.srow .crest img{width:82%;height:82%}.rk{font-weight:800;color:#7CE21A;font-size:40px}.nm{text-align:left;font-weight:700;font-size:40px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pts{font-weight:800;font-size:44px}`, 11);
}

// ---------- top scorers / assists ----------
export function leadersVideo(leagueName: string, title: "TOP SCORERS" | "TOP ASSISTS", rows: LeaderRow[], a: Assets): VideoPage {
  const [w1, w2] = title.split(" ");
  const first = rows[0];
  const rest = rows.slice(1, 7).map((l, i) => `<div class="lrow inR" style="${d(3.2 + i * 0.25)}"><div class="c rk">${l.rank}</div><div><div class="c nm">${esc(l.player.name)}</div><div class="tm">${esc(l.team.name)}</div></div><div class="c v">${l.value}</div></div>`).join("");
  return page(a, leagueName, "This season", `<div class="title">${w1}<br><span>${w2}</span></div>
${first ? `<div class="hero">${a.photo ? `<img class="ph" src="${a.photo}" alt="">` : ""}<div class="hx"><div class="pill pop" style="${d(1.6)}">#1</div><div class="c big in" style="${d(1.8)}">${up(first.player.name)}</div><div class="tm in" style="${d(2)}">${esc(first.team.name)}</div><div class="c num pop" style="${d(2.3)}">${first.value}<small>${title === "TOP SCORERS" ? " GOALS" : " ASSISTS"}</small></div></div></div>` : ""}
<div class="list">${rest}</div>`,
  `.hero{position:absolute;left:60px;right:60px;top:590px;height:420px;border-radius:22px;overflow:hidden;background:rgba(124,226,26,.12);border:3px solid rgba(124,226,26,.6);animation:fadeUp .6s 1.4s both}
.ph{position:absolute;right:0;top:0;height:100%;width:50%;object-fit:cover;object-position:50% 15%;animation:zoom 10s linear both;-webkit-mask-image:linear-gradient(90deg,transparent,#000 40%)}
.hx{position:absolute;left:36px;top:36px;right:40%}.big{font-weight:800;font-size:82px;line-height:.95;margin-top:16px}.tm{font-size:30px;color:#C9D1C4;margin-top:6px}
.num{font-weight:800;font-size:120px;color:#7CE21A;line-height:1;margin-top:10px}.num small{font-size:40px;color:#fff}
.list{position:absolute;left:60px;right:60px;top:1050px;display:flex;flex-direction:column;gap:10px}
.lrow{display:grid;grid-template-columns:70px 1fr 120px;align-items:center;gap:16px;background:rgba(255,255,255,.06);border-radius:12px;padding:10px 24px}
.lrow .rk{font-weight:800;font-size:42px;color:#7CE21A}.lrow .nm{font-weight:700;font-size:42px;line-height:1}.lrow .v{text-align:right;font-weight:800;font-size:58px}`, 10);
}

// ---------- news ----------
export function newsVideo(headline: string, source: string, a: Assets, emblem?: string, tier: NewsTier = "NEWS"): VideoPage {
  const words = headline.toUpperCase().split(/\s+/);
  const size = headline.length > 60 ? 92 : headline.length > 40 ? 112 : 132;
  // The person's photo full screen; else the club crest (or our logo) big, over the club photo when there is one.
  const media = a.photo ? `<img class="ph" src="${a.photo}" alt=""><div class="shade"></div>`
    : a.backdrop && !emblem ? "" : `<img class="em" src="${emblem ?? a.logo}" alt="">`;
  return page(a, TIER_TOP[tier], `SOURCE: ${sourceLabel(source)}`, `${media}
<div class="nw"><div class="pill pop ${TIER_CLASS[tier]}" style="${d(1.4)}">${TIER_PILL[tier]}</div>
<div class="c hl">${words.map((w, i) => `<span class="in" style="${d(1.8 + i * 0.12)}">${esc(w)}</span>`).join(" ")}</div></div>`,
  `.ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 15%;animation:zoom 9s linear both}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.7) 0%,rgba(10,13,10,0) 18%,rgba(10,13,10,0) 40%,rgba(10,13,10,.9) 62%,#0A0D0A 76%)}
.em{position:absolute;left:50%;top:330px;width:560px;height:560px;margin-left:-280px;object-fit:contain;filter:drop-shadow(0 0 80px rgba(124,226,26,.45));animation:pop .8s 1s cubic-bezier(.2,1.4,.4,1) both}
${TIER_CSS_VIDEO}
.nw{position:absolute;left:70px;right:70px;bottom:230px}.hl{margin-top:26px;font-weight:800;font-size:${size}px;line-height:.98}.hl span{display:inline-block}`, 9);
}

// ---------- lineups ----------
/** One team per half of the video: a pitch with the starting eleven in formation, then the coach. */
export function lineupsVideo(m: Match, lineups: Lineup[], tz: string, a: Assets): VideoPage {
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m.kickoff));
  const HALF = 7;
  const panel = (l: Lineup, k: number) => {
    const t0 = k * HALF;
    const rows = new Map<number, Lineup["players"]>();
    for (const p of l.players) { const r = Number(p.grid?.split(":")[0]) || 0; rows.set(r, [...(rows.get(r) ?? []), p]); }
    const hasGrid = l.players.every((p) => p.grid) && rows.size >= 3;
    const nRows = Math.max(...rows.keys());
    const dots = hasGrid ? l.players.map((p, i) => {
      const [r, c] = p.grid!.split(":").map(Number);
      const inRow = rows.get(r)!.length;
      const x = ((c - 0.5) / inRow) * 100, y = 92 - ((r - 1) / Math.max(1, nRows - 1)) * 80;
      return `<div class="pl pop" style="left:${x}%;top:${y}%;${d(t0 + 1.6 + i * 0.12)}"><div class="num c">${esc(p.number ?? "")}</div><div class="pn">${esc(shortPlayer(p.name))}</div></div>`;
    }).join("") : `<div class="plist">${l.players.map((p, i) => `<div class="in" style="${d(t0 + 1.6 + i * 0.1)}"><b class="c">${esc(p.number ?? "")}</b> ${esc(p.name)}</div>`).join("")}</div>`;
    return `<div class="panel" style="animation:${k === 0 ? `panelOut .5s ${HALF - 0.3}s both` : `panelIn .5s ${HALF - 0.1}s both`}">
<div class="th" style="${d(k === 0 ? 1.2 : HALF)}">${crest(a, l.team, "width:96px;height:96px")}<div><div class="c tn">${esc(l.team.name)}</div><div class="fm">${esc(l.formation ?? "")}</div></div></div>
<div class="pitch">${dots}</div>
${l.coach ? `<div class="coach in" style="${d(t0 + 3.4)}">Coach: <b>${esc(l.coach)}</b></div>` : ""}</div>`;
  };
  return page(a, m.leagueName, `${m.home.name} vs ${m.away.name} · ${time}`, `<div class="title" style="font-size:132px">STARTING<br><span>LINEUPS</span></div>
${lineups.slice(0, 2).map(panel).join("")}`,
  `.panel{position:absolute;left:50px;right:50px;top:540px;bottom:190px}
.th{display:flex;align-items:center;gap:22px;animation:fadeUp .5s both}.tn{font-weight:800;font-size:58px;line-height:1}.fm{font-size:32px;color:#7CE21A;font-weight:700;letter-spacing:2px}
.pitch{position:absolute;left:0;right:0;top:130px;bottom:70px;border:3px solid rgba(255,255,255,.35);border-radius:18px;background:repeating-linear-gradient(180deg,rgba(124,226,26,.10) 0 110px,rgba(124,226,26,.04) 110px 220px)}
.pitch:before{content:"";position:absolute;left:0;right:0;top:50%;border-top:3px solid rgba(255,255,255,.25)}
.pitch:after{content:"";position:absolute;left:50%;top:50%;width:200px;height:200px;margin:-100px;border:3px solid rgba(255,255,255,.25);border-radius:50%}
.pl{position:absolute;width:200px;margin-left:-100px;margin-top:-50px;text-align:center;z-index:2}
.num{width:84px;height:84px;margin:auto;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:800;font-size:44px;display:flex;align-items:center;justify-content:center;box-shadow:0 6px 18px rgba(0,0,0,.5)}
.pn{margin-top:6px;font-weight:700;font-size:26px;line-height:1.05;text-shadow:0 2px 6px #000}
.plist{position:absolute;inset:40px;display:flex;flex-direction:column;gap:14px;font-size:40px;font-weight:600}.plist b{color:#7CE21A;display:inline-block;width:70px}
.coach{position:absolute;left:0;right:0;bottom:0;text-align:center;font-size:32px;color:#C9D1C4}.coach b{color:#fff}
@keyframes panelOut{0%{transform:none;opacity:1}100%{transform:translateX(-140px);opacity:0}}
@keyframes panelIn{0%{transform:translateX(140px);opacity:0}100%{transform:none;opacity:1}}`, HALF * Math.min(2, lineups.length));
}

/** "Vinícius Júnior" -> "Vinícius Jr", "Bruno Fernandes" -> "B. Fernandes": short enough for the pitch. */
function shortPlayer(name: string) {
  const p = name.split(" ").filter(Boolean);
  if (p.length <= 1 || name.length <= 12) return name;
  return `${p[0][0]}. ${p.slice(1).join(" ")}`.slice(0, 18);
}
