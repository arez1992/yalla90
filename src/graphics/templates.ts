// Fixed, designed templates. AI never designs freely: it only fills these with data.
// All images are passed in as data: URIs so the renderer needs no public URLs.
import type { LeaderRow, Lineup, Match, MatchEvent, StandingRow } from "../types";
import { crestFallback, sourceLabel, type NewsTier } from "./brand";

export interface Assets {
  logo: string; crests: Record<string, string | undefined>; photo?: string;
  /** Videos: a free-licensed photo behind everything (player, club, stadium), its credit, and a pattern number for variety. */
  backdrop?: { src: string; credit: string; player?: boolean }; variant?: number;
  /** A huge outlined word in the background (GOAL, MATCHDAY, the club name...). */
  word?: string;
  /** Videos about several players: one photo (and its credit) per player, in order. */
  photos?: ({ src: string; credit: string } | undefined)[];
}

export const clean = (s: unknown) => {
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

const CSS = `*{box-sizing:border-box}body{margin:0;width:1080px;height:1350px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}.card{position:relative;width:1080px;height:1350px;overflow:hidden}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse 70% 45% at 50% 0%,rgba(124,226,26,.25),transparent 70%),#0A0D0A}
.photo{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 15%}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.6) 0%,rgba(10,13,10,0) 18%,rgba(10,13,10,0) 38%,rgba(10,13,10,.85) 58%,#0A0D0A 72%)}
.content{position:absolute;inset:0;padding:48px 64px 52px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center}.top img{width:130px;height:130px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:700;font-size:30px;letter-spacing:3px;color:#7CE21A}.league .b{font-weight:600;font-size:24px;color:#d5dccf}
.bar{display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.9);border:2px solid rgba(124,226,26,.7);border-radius:16px;padding:18px 30px}
.team{display:flex;align-items:center;gap:18px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;max-width:360px}
.crest{flex:none;width:92px;height:92px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:34px;overflow:hidden}
.crest img{width:82%;height:82%;object-fit:contain}
.score{font-family:'Barlow Condensed';font-weight:800;font-size:108px;line-height:1;white-space:nowrap}.score span{color:#7CE21A;padding:0 14px}
.foot{margin-top:28px;display:flex;justify-content:space-between;align-items:center;border-top:2px solid rgba(124,226,26,.5);padding-top:20px}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:34px;letter-spacing:2px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:24px;color:#C9D1C4;font-style:italic}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:40px;padding:4px 22px;border-radius:8px}
.row{display:grid;grid-template-columns:1fr 150px 1fr;align-items:center;gap:20px;background:rgba(255,255,255,.06);border-radius:12px;padding:16px 28px}
.lg{font-family:'Barlow Condensed';font-weight:700;font-size:30px;letter-spacing:3px;color:#7CE21A;margin-top:10px}`;

function page(body: string): string {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,600;0,700;0,800;1,900&family=Barlow:wght@500;600;700&display=block" rel="stylesheet">
<style>${CSS}</style></head><body><div class="card">${body}</div></body></html>`;
}

const top = (a: Assets, line1: string, line2: string) =>
  `<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${esc(line1)}</div><div class="b">${esc(line2)}</div></div></div>`;
const foot = `<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>`;
const crest = (a: Assets, id: string, short: string) =>
  `<div class="crest">${a.crests[id] ? `<img src="${a.crests[id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc(short)}">`}</div>`;
const scoreBar = (m: Match, a: Assets) =>
  `<div class="bar"><div class="team">${crest(a, m.home.id, m.home.short)}${fitName(m.home.name)}</div><div class="score">${m.homeGoals}<span>–</span>${m.awayGoals}</div><div class="team" style="justify-content:flex-end;text-align:right">${fitName(m.away.name)}${crest(a, m.away.id, m.away.short)}</div></div>`;
const GRAIN = `url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")`;
/** Background without a player photo: pattern, then (when found) a colour-graded club/stadium photo, a huge outlined word, vignette and grain. */
const plainBack = (a: Assets) => `<div class="bg"></div>${a.backdrop ? `<img src="${a.backdrop.src}" alt="" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 30%;filter:saturate(1.15) contrast(1.1)">
<div style="position:absolute;inset:0;background:linear-gradient(160deg,rgba(124,226,26,.35),rgba(10,13,10,.2) 55%);mix-blend-mode:color"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.55) 0%,rgba(10,13,10,.8) 35%,rgba(10,13,10,.92) 65%,#0A0D0A 100%)"></div>` : ""}
${a.word ? `<div class="c" style="position:absolute;left:-20px;top:${[820, 300, 620, 980, 460][(a.variant ?? 0) % 5]}px;white-space:nowrap;font-weight:900;font-style:italic;font-size:330px;line-height:1;color:transparent;-webkit-text-stroke:3px rgba(124,226,26,.2)">${esc(a.word.toUpperCase())}</div>` : ""}
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(0,0,0,.55) 100%)"></div>
<style>.grain{position:absolute;inset:0;background-image:${GRAIN};opacity:.07;mix-blend-mode:overlay;z-index:4;pointer-events:none}</style><div class="grain"></div>
${a.backdrop ? `<div style="position:absolute;right:64px;bottom:14px;font-size:16px;color:rgba(255,255,255,.5);z-index:5;white-space:nowrap">Photo: ${esc(a.backdrop.credit)}</div>` : ""}`;
const background = (a: Assets) => (a.photo ? `<img class="photo" src="${a.photo}" alt=""><div class="shade"></div>${a.photos?.[0] ? `<div style="position:absolute;right:64px;bottom:14px;font-size:16px;color:rgba(255,255,255,.5);z-index:5;white-space:nowrap">Photo: ${esc(a.photos[0].credit)}</div>` : ""}` : plainBack(a));
// No usable player photo: a large crest (or the Yalla 90 logo) on pitch stripes fills the upper area instead.
const emblemFill = (a: Assets, emblem?: string) => a.photo ? "" : `<div style="position:absolute;inset:0;background:repeating-linear-gradient(90deg,rgba(124,226,26,.06) 0 120px,transparent 120px 240px)"></div>
<img src="${emblem ?? a.logo}" alt="" style="position:absolute;left:50%;top:180px;transform:translateX(-50%);width:420px;height:420px;object-fit:contain;filter:drop-shadow(0 0 60px rgba(124,226,26,.35))">
<div style="position:absolute;inset:0;background:linear-gradient(180deg,transparent 42%,#0A0D0A 62%)"></div>`;
const upper = (s: string) => esc(s.toUpperCase());

export function goalTemplate(m: Match, e: MatchEvent, a: Assets): string {
  const label = e.type === "own_goal" ? "OWN GOAL" : e.type === "penalty" ? "PENALTY GOAL" : "GOAL!";
  const size = label === "GOAL!" ? 250 : 150;
  const scorerTeam = e.type === "own_goal" ? (e.team === "home" ? m.away : m.home) : e.team === "home" ? m.home : m.away;
  return page(`${background(a)}${emblemFill(a, a.crests[scorerTeam.id])}<div class="content">${top(a, m.leagueName.toUpperCase(), m.round ?? "")}
<div style="margin-top:auto">
<div class="c" style="font-style:italic;font-weight:900;font-size:${size}px;line-height:.82;color:#7CE21A;letter-spacing:-3px">${label}</div>
<div class="c" style="margin-top:18px;font-weight:800;font-size:${e.player.name.length > 18 ? 84 : 112}px;line-height:.95">${upper(e.player.name)}</div>
<div style="margin-top:20px;margin-bottom:30px;display:flex;align-items:center;gap:16px"><div class="pill">${e.minute}'</div>${e.assist ? `<div style="font-weight:600;font-size:30px;color:#d5dccf">Assist: ${esc(e.assist.name)}</div>` : ""}</div>
</div>${scoreBar(m, a)}${foot}</div>`);
}

export function fulltimeTemplate(m: Match, goals: MatchEvent[], potm: string | undefined, a: Assets): string {
  const list = (side: "home" | "away") =>
    goals.filter((g) => g.team === side).map((g) => `<div>${esc(g.player.name)} <span style="color:#7CE21A">${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</span></div>`).join("");
  const winner = m.homeGoals > m.awayGoals ? m.home : m.awayGoals > m.homeGoals ? m.away : null;
  return page(`${background(a)}${emblemFill(a, winner ? a.crests[winner.id] : undefined)}<div class="content">${top(a, m.leagueName.toUpperCase(), m.venue ?? "")}
<div style="margin-top:auto"><div style="display:inline-block;background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:92px;line-height:1;padding:8px 34px;border-radius:12px">FULL TIME</div></div>
<div style="margin-top:28px">${scoreBar(m, a)}</div>
<div style="margin-top:26px;display:grid;grid-template-columns:1fr 1fr;gap:24px;font-size:32px;font-weight:600"><div style="display:flex;flex-direction:column;gap:10px">${list("home")}</div><div style="display:flex;flex-direction:column;gap:10px;text-align:right">${list("away")}</div></div>
${potm ? `<div style="margin-top:22px;display:flex;align-items:center;gap:14px"><div style="font-weight:700;font-size:22px;letter-spacing:3px;color:#7CE21A">PLAYER OF THE MATCH</div><div class="c" style="font-weight:800;font-size:44px">${upper(potm)}</div></div>` : ""}
${foot}</div>`);
}

/** The image can only hold about 7 matches; with more, it shows the first ones and says how many more are in the video. */
export const FIXTURES_IMAGE_MAX = 7;
export function fixturesForImage(matches: Match[]) {
  const sorted = [...matches].sort((x, y) => x.kickoff.localeCompare(y.kickoff));
  const byLeague = new Map<string, Match[]>();
  for (const m of sorted) byLeague.set(m.leagueName, [...(byLeague.get(m.leagueName) ?? []), m]);
  const shown: Match[] = [];
  let lines = 0;
  for (const ms of byLeague.values()) for (let j = 0; j < ms.length; j++) {
    const cost = 1 + (j === 0 ? 1 : 0);
    if (shown.length >= FIXTURES_IMAGE_MAX || lines + cost > 11) break;
    shown.push(ms[j]); lines += cost;
  }
  return { shown, more: matches.length - shown.length };
}

export function fixturesTemplate(dateLabel: string, matches: Match[], tz: string, a: Assets): string {
  const { shown, more } = fixturesForImage(matches);
  const byLeague = new Map<string, Match[]>();
  for (const m of shown) byLeague.set(m.leagueName, [...(byLeague.get(m.leagueName) ?? []), m]);
  const time = (iso: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
  const tight = shown.length + byLeague.size + (more ? 1 : 0) > 9;
  const fs = tight ? 36 : 46;
  const rows = [...byLeague].map(([lg, ms]) => `<div class="lg">${upper(lg)}</div>` + ms.map((m) =>
    `<div class="row"><div class="c" style="font-weight:700;font-size:${fs}px;text-align:right">${esc(m.home.name)}</div><div class="pill" style="text-align:center;font-size:36px">${time(m.kickoff)}</div><div class="c" style="font-weight:700;font-size:${fs}px">${esc(m.away.name)}</div></div>`).join("")).join("")
    + (more ? `<div class="c" style="margin-top:10px;text-align:center;font-weight:800;font-size:40px;color:#7CE21A">+${more} MORE MATCHES IN THE VIDEO</div>` : "");
  return page(`${plainBack(a)}<div class="content">${top(a, "MATCH DAY", dateLabel)}
<div class="c" style="margin-top:${tight ? 24 : 40}px;font-style:italic;font-weight:900;font-size:${tight ? 88 : 112}px;line-height:1">TODAY'S <span style="color:#7CE21A">MATCHES</span></div>
<div style="margin-top:${tight ? 16 : 28}px;display:flex;flex-direction:column;gap:${tight ? 8 : 12}px">${rows}</div>
<div style="margin-top:auto"></div>${foot}</div>`);
}

export function standingsTemplate(leagueName: string, rows: StandingRow[], a: Assets): string {
  const r = rows.slice(0, 10).map((s) => `<div style="display:grid;grid-template-columns:60px 70px 1fr 90px 90px 100px;align-items:center;gap:12px;background:rgba(255,255,255,${s.rank <= 4 ? ".1" : ".05"});border-radius:10px;padding:10px 20px;font-size:34px;font-weight:600">
<div class="c" style="font-weight:800;color:#7CE21A">${s.rank}</div>${crest(a, s.team.id, s.team.short).replace('class="crest"', 'class="crest" style="width:56px;height:56px;font-size:20px;border-width:2px"')}<div class="c" style="font-weight:700;font-size:38px">${esc(s.team.name)}</div><div style="text-align:center">${s.played}</div><div style="text-align:center">${s.goalDiff > 0 ? "+" : ""}${s.goalDiff}</div><div class="c" style="text-align:center;font-weight:800;font-size:40px">${s.points}</div></div>`).join("");
  return page(`${plainBack(a)}<div class="content">${top(a, leagueName.toUpperCase(), "Top 10")}
<div class="c" style="margin-top:30px;font-style:italic;font-weight:900;font-size:104px;line-height:1">LEAGUE <span style="color:#7CE21A">TABLE</span></div>
<div style="margin-top:24px;display:grid;grid-template-columns:60px 70px 1fr 90px 90px 100px;gap:12px;padding:0 20px;font-size:22px;font-weight:700;letter-spacing:2px;color:#C9D1C4"><div>#</div><div></div><div>TEAM</div><div style="text-align:center">P</div><div style="text-align:center">GD</div><div style="text-align:center">PTS</div></div>
<div style="margin-top:10px;display:flex;flex-direction:column;gap:8px">${r}</div><div style="margin-top:auto"></div>${foot}</div>`);
}

export function leadersTemplate(leagueName: string, title: "TOP SCORERS" | "TOP ASSISTS", rows: LeaderRow[], a: Assets): string {
  const [w1, w2] = title.split(" ");
  const r = rows.slice(0, a.photo ? 5 : 8).map((l) => `<div style="display:grid;grid-template-columns:60px 1fr 120px;align-items:center;gap:16px;background:rgba(255,255,255,${l.rank === 1 ? ".12" : ".05"});border-radius:10px;padding:11px 24px">
<div class="c" style="font-weight:800;font-size:40px;color:#7CE21A">${l.rank}</div><div><div class="c" style="font-weight:700;font-size:42px;line-height:1">${esc(l.player.name)}</div><div style="font-size:24px;color:#C9D1C4;margin-top:4px">${esc(l.team.name)}</div></div><div class="c" style="text-align:right;font-weight:800;font-size:56px">${l.value}</div></div>`).join("");
  return page(`${background(a)}<div class="content">${top(a, leagueName.toUpperCase(), "This season")}
<div class="c" style="margin-top:${a.photo ? "auto" : "30px"};font-style:italic;font-weight:900;font-size:104px;line-height:1">${w1} <span style="color:#7CE21A">${w2}</span></div>
<div style="margin-top:24px;display:flex;flex-direction:column;gap:10px">${r}</div>${a.photo ? "" : '<div style="margin-top:auto"></div>'}${foot}</div>`);
}

/** News labels (owner, 7 Dec): each has its own look, so BREAKING and OFFICIAL keep their weight. */
export const TIER_TOP: Record<NewsTier, string> = { OFFICIAL: "OFFICIAL", BREAKING: "BREAKING NEWS", NEWS: "FOOTBALL NEWS" };
export const TIER_PILL: Record<NewsTier, string> = { OFFICIAL: "✓ OFFICIAL", BREAKING: "BREAKING", NEWS: "NEWS" };
export const TIER_CLASS: Record<NewsTier, string> = { OFFICIAL: "t-off", BREAKING: "t-brk", NEWS: "t-news" };
export const TIER_CSS = `.pill.t-brk{background:#E10600!important;color:#fff!important}
.pill.t-news{background:#fff!important;color:#0A0D0A!important}
.pill.t-off,.pill.t-brk{font-size:54px!important;padding:6px 30px!important;letter-spacing:2px}
body:has(.pill.t-brk) .league .a{color:#FF2A22!important}body:has(.pill.t-news) .league .a{color:#fff!important}`;
/** Videos only: the BREAKING label pulses. */
export const TIER_CSS_VIDEO = `${TIER_CSS}
.pill.t-brk{animation-name:pop,pulse;animation-duration:.45s,1.6s;animation-iteration-count:1,infinite;animation-fill-mode:both}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(225,6,0,.7)}70%{box-shadow:0 0 0 26px rgba(225,6,0,0)}100%{box-shadow:0 0 0 0 rgba(225,6,0,0)}}`;

export function newsTemplate(headline: string, source: string, a: Assets, emblem?: string, tier: NewsTier = "NEWS"): string {
  return page(`<style>${TIER_CSS}</style>${background(a)}${emblemFill(a, emblem)}<div class="content">${top(a, TIER_TOP[tier], `SOURCE: ${sourceLabel(source)}`)}
<div style="margin-top:auto"><div class="pill ${TIER_CLASS[tier]}" style="display:inline-block;font-size:34px">${TIER_PILL[tier]}</div>
<div class="c" style="margin-top:24px;margin-bottom:36px;font-weight:800;font-size:${headline.length > 40 ? 88 : 110}px;line-height:.98">${upper(headline)}</div></div>${foot}</div>`);
}

export function resultsTemplate(dateLabel: string, matches: Match[], a: Assets): string {
  const fs = matches.length > 8 ? 34 : 44;
  const rows = matches.slice(0, 12).map((m) => `<div class="row"><div class="c" style="font-weight:700;font-size:${fs}px;text-align:right">${esc(m.home.name)}</div><div class="pill" style="text-align:center;font-size:40px">${m.homeGoals} - ${m.awayGoals}</div><div class="c" style="font-weight:700;font-size:${fs}px">${esc(m.away.name)}</div></div>`).join("");
  return page(`${plainBack(a)}<div class="content">${top(a, "FULL TIME", dateLabel)}
<div class="c" style="margin-top:40px;font-style:italic;font-weight:900;font-size:112px;line-height:1">TODAY'S <span style="color:#7CE21A">RESULTS</span></div>
<div style="margin-top:28px;display:flex;flex-direction:column;gap:12px">${rows}</div>
<div style="margin-top:auto"></div>${foot}</div>`);
}

export function lineupsTemplate(m: Match, lineups: Lineup[], tz: string, a: Assets): string {
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m.kickoff));
  const col = (l: Lineup) => `<div style="display:flex;flex-direction:column;gap:8px">
<div style="display:flex;align-items:center;gap:14px">${crest(a, l.team.id, l.team.short).replace('class="crest"', 'class="crest" style="width:72px;height:72px;font-size:24px"')}<div><div class="c" style="font-weight:800;font-size:38px;line-height:1">${esc(l.team.name)}</div><div style="color:#7CE21A;font-weight:700;font-size:24px">${esc(l.formation ?? "")}</div></div></div>
${l.players.map((p) => `<div style="display:flex;gap:12px;align-items:center;background:rgba(255,255,255,.06);border-radius:8px;padding:6px 12px;font-size:28px;font-weight:600"><span class="c" style="color:#7CE21A;font-weight:800;width:40px">${esc(p.number ?? "")}</span>${esc(p.name)}</div>`).join("")}
${l.coach ? `<div style="font-size:22px;color:#C9D1C4;margin-top:4px">Coach: ${esc(l.coach)}</div>` : ""}</div>`;
  return page(`${plainBack(a)}<div class="content">${top(a, m.leagueName.toUpperCase(), time)}
<div class="c" style="margin-top:24px;font-style:italic;font-weight:900;font-size:96px;line-height:1">STARTING <span style="color:#7CE21A">LINEUPS</span></div>
<div style="margin-top:22px;display:grid;grid-template-columns:1fr 1fr;gap:28px">${lineups.slice(0, 2).map(col).join("")}</div>
<div style="margin-top:auto"></div>${foot}</div>`);
}

// ---------- themes (templates made in the admin dashboard) ----------
// A theme recolours and restyles every template above; the layouts stay the same, so data always fits.
export interface Theme {
  accent: string;      // main colour (headlines, pills, borders)
  accent2: string;     // second colour (used by the "duotone" background)
  bg: string;          // background colour
  text: string;        // main text colour
  muted: string;       // small text colour
  heading: string;     // heading font (Google Fonts name)
  body: string;        // body font
  background: "glow" | "stripes" | "diagonal" | "solid" | "duotone" | "grid";
  tagline: string;     // footer text on the right
  radius: number;      // corner roundness in px
}

export const DEFAULT_THEME: Theme = {
  accent: "#7CE21A", accent2: "#1E7A3C", bg: "#0A0D0A", text: "#FFFFFF", muted: "#C9D1C4",
  heading: "Barlow Condensed", body: "Barlow", background: "glow", tagline: "Football Never Stops", radius: 16,
};

/** Fonts the dashboard offers, with the weights to load from Google Fonts. */
export const FONTS: Record<string, string> = {
  "Barlow Condensed": ":ital,wght@0,600;0,700;0,800;1,900",
  "Oswald": ":wght@500;600;700",
  "Bebas Neue": "",
  "Anton": "",
  "Teko": ":wght@500;600;700",
  "Russo One": "",
  "Archivo Black": "",
  "Saira Condensed": ":wght@600;700;800;900",
  "Big Shoulders Display": ":wght@700;800;900",
  "Barlow": ":wght@500;600;700",
  "Inter": ":wght@500;600;700",
  "Roboto Condensed": ":wght@500;700",
  "Cairo": ":wght@600;700",
};

const hex = (c: string, fallback: string) => (/^#[0-9a-f]{6}$/i.test(c ?? "") ? c : fallback);
const rgb = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)).join(",");
const fontName = (f: string, fallback: string) => (typeof f === "string" && /^[A-Za-z0-9 ]{2,40}$/.test(f) ? f : fallback);

export function normalTheme(raw: unknown): Theme {
  const t = { ...DEFAULT_THEME, ...(raw && typeof raw === "object" ? raw as Partial<Theme> : {}) };
  return {
    accent: hex(t.accent, DEFAULT_THEME.accent), accent2: hex(t.accent2, DEFAULT_THEME.accent2), bg: hex(t.bg, DEFAULT_THEME.bg),
    text: hex(t.text, DEFAULT_THEME.text), muted: hex(t.muted, DEFAULT_THEME.muted),
    heading: fontName(t.heading, DEFAULT_THEME.heading), body: fontName(t.body, DEFAULT_THEME.body),
    background: ["glow", "stripes", "diagonal", "solid", "duotone", "grid"].includes(t.background) ? t.background : "glow",
    tagline: String(t.tagline ?? "").slice(0, 40), radius: Math.max(0, Math.min(40, Number(t.radius) || 0)),
  };
}

export function applyTheme(html: string, raw: unknown): string {
  const t = normalTheme(raw);
  const a = rgb(t.accent), b = rgb(t.bg), a2 = rgb(t.accent2);
  const fam = (f: string) => `family=${f.replace(/ /g, "+")}${FONTS[f] ?? ""}`;
  const link = `<link href="https://fonts.googleapis.com/css2?${fam(t.heading)}${t.body !== t.heading ? "&" + fam(t.body) : ""}&display=block" rel="stylesheet">`;
  const bgCss = {
    glow: `radial-gradient(ellipse 70% 45% at 50% 0%,rgba(${a},.25),transparent 70%),${t.bg}`,
    stripes: `repeating-linear-gradient(90deg,rgba(${a},.07) 0 120px,transparent 120px 240px),${t.bg}`,
    diagonal: `repeating-linear-gradient(135deg,rgba(${a},.08) 0 60px,transparent 60px 140px),${t.bg}`,
    solid: t.bg,
    duotone: `linear-gradient(160deg,rgba(${a2},1) 0%,${t.bg} 55%)`,
    grid: `linear-gradient(rgba(${a},.08) 2px,transparent 2px) 0 0/90px 90px,linear-gradient(90deg,rgba(${a},.08) 2px,transparent 2px) 0 0/90px 90px,${t.bg}`,
  }[t.background];
  // Videos (body data-video) keep their own changing background pattern; only the colours follow the theme.
  const extra = `<style>${html.includes("<body data-video") ? "" : `.bg{background:${bgCss}!important}`}.bar{border-radius:${t.radius}px}.row,.pill{border-radius:${Math.round(t.radius * 0.7)}px}</style></head>`;
  return html
    .replace(/<link href="https:\/\/fonts\.googleapis\.com[^>]+>/, link)
    .replace(/#7CE21A/gi, t.accent).replace(/124,226,26/g, a)
    .replace(/#0A0D0A/gi, t.bg).replace(/10,13,10/g, b)
    .replace(/#d5dccf|#C9D1C4/gi, t.muted)
    .replace(/color:#fff\b/g, `color:${t.text}`)
    .replace(/'Barlow Condensed'/g, `'${t.heading}'`)
    .replace(/font-family:Barlow,sans-serif/, `font-family:'${t.body}',sans-serif`)
    .replace("Football Never Stops", esc(t.tagline))
    .replace("</head>", extra);
}

/**
 * Hand edits from the dashboard's visual editor: per post kind and format ("goal:v" = goal video, "goal:i" = goal
 * picture), each clicked part (a CSS selector) can be moved (x, y in px), resized (s, 1 = as designed) or hidden (h).
 * Uses the separate CSS translate/scale properties, so the designs' own animations keep working.
 * Goes last in the page, after the theme and the FOOTVORA skin.
 */
export type Edit = { x?: number; y?: number; s?: number; h?: boolean };
export function applyEdits(html: string, raw: unknown, key: string): string {
  const edits = (raw as { edits?: Record<string, Record<string, Edit>> } | null)?.edits?.[key];
  if (!edits || typeof edits !== "object") return html;
  const num = (v: unknown, lo: number, hi: number, d: number) => { const n = Number(v); return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d; };
  const css = Object.entries(edits).flatMap(([sel, e]) => {
    if (!/^[\w\s.#>:()\-\[\]="',]{1,240}$/.test(sel) || !e || typeof e !== "object") return [];
    const x = num(e.x, -1500, 1500, 0), y = num(e.y, -2000, 2000, 0), s = num(e.s, 0.2, 4, 1);
    const rules = [x || y ? `translate:${x}px ${y}px!important` : "", s !== 1 ? `scale:${s}!important` : "", e.h ? "visibility:hidden!important" : ""].filter(Boolean);
    return rules.length ? [`${sel}{${rules.join(";")}}`] : [];
  }).join("\n");
  if (!css) return html;
  const i = html.lastIndexOf("</body>");
  const tag = `<style data-edits>\n${css}\n</style>`;
  return i < 0 ? html + tag : html.slice(0, i) + tag + html.slice(i);
}

/** A team name that fits its box: long names get a smaller size (relative to the box's own text size) and may wrap. */
export function fitName(name: string): string {
  const w = Math.max(...clean(name).split(/\s+/).map((x) => x.length));
  const k = w > 11 ? 0.62 : clean(name).length > 12 || w > 8 ? 0.8 : 1;
  return `<span style="min-width:0;overflow-wrap:anywhere;line-height:1.05${k < 1 ? `;font-size:${k}em` : ""}">${esc(name)}</span>`;
}

// ---------- pre-match poll (image only) ----------
// Facebook reaction-style icons drawn here (no emoji font needed): like, love, wow.
const VOTE_ICON = {
  like: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#1877F2"/><path d="M18 30h7v18h-7zM28 48V30l7-13c3 0 5 2 4 6l-2 6h10c3 0 4 3 3 5l-4 11c-1 2-2 3-4 3z" fill="#fff"/></svg>`,
  love: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#F33E58"/><path d="M32 47S16 38 16 27c0-5 4-9 9-9 3 0 5 2 7 4 2-2 4-4 7-4 5 0 9 4 9 9 0 11-16 20-16 20z" fill="#fff"/></svg>`,
  wow: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#FFC93C"/><ellipse cx="23" cy="25" rx="4" ry="6" fill="#4b2a0a"/><ellipse cx="41" cy="25" rx="4" ry="6" fill="#4b2a0a"/><ellipse cx="32" cy="45" rx="7" ry="9" fill="#4b2a0a"/></svg>`,
};

/** Asks fans before kick-off: who wins? Vote with a reaction (Facebook) or comment 1 / X / 2, and the exact score. */
export function pollTemplate(m: Match, tz: string, a: Assets): string {
  const when = new Date(m.kickoff);
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(when);
  const day = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "short", timeZone: tz }).format(when);
  // Big crests on a soft green glow (no circle frame).
  const big = (t: Match["home"]) => `<div style="width:340px;height:340px;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle,rgba(124,226,26,.28),rgba(124,226,26,0) 68%)">
${a.crests[t.id] ? `<img src="${a.crests[t.id]}" alt="" style="width:290px;height:290px;object-fit:contain;filter:drop-shadow(0 14px 24px rgba(0,0,0,.6))">` : `<img src="${crestFallback()}" alt="${esc(t.short)}" style="width:240px;height:240px">`}</div>`;
  const opt = (icon: string, key: string, label: string) => `<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:12px;background:rgba(14,18,13,.9);border:2px solid rgba(124,226,26,.45);border-radius:22px;padding:22px 12px 20px">
${icon}<div class="c" style="font-weight:800;font-size:64px;line-height:1;color:#7CE21A">${key}</div><div class="c" style="font-weight:700;font-size:${label.length > 14 ? 28 : 34}px;line-height:1.05;text-align:center;text-transform:uppercase;max-width:280px">${esc(label)}</div></div>`;
  return page(`${plainBack(a)}<div class="content">${top(a, m.leagueName.toUpperCase(), m.round ?? "")}
<div style="text-align:center;margin-top:18px"><div class="c" style="font-style:italic;font-weight:900;font-size:120px;line-height:.9;letter-spacing:-2px">YOUR <span style="color:#7CE21A">PREDICTION?</span></div></div>
<div style="display:flex;align-items:center;justify-content:space-between;margin-top:46px">${big(m.home)}<div class="c" style="font-style:italic;font-weight:900;font-size:96px;color:#7CE21A">VS</div>${big(m.away)}</div>
<div style="display:flex;justify-content:space-between;margin-top:22px;gap:20px"><div class="c" style="width:400px;text-align:center;font-weight:800;font-size:${fitSize(m.home.name)}px;line-height:1">${esc(m.home.name.toUpperCase())}</div><div class="c" style="width:400px;text-align:center;font-weight:800;font-size:${fitSize(m.away.name)}px;line-height:1">${esc(m.away.name.toUpperCase())}</div></div>
<div style="text-align:center;margin-top:24px"><span class="pill" style="font-size:46px">${esc(time)}</span><span style="margin-left:18px;font-weight:700;font-size:30px;color:#C9D1C4">${esc(day)}</span></div>
<div style="display:flex;gap:22px;margin-top:auto">${opt(VOTE_ICON.like, "1", `${m.home.short || m.home.name} win`)}${opt(VOTE_ICON.love, "X", "Draw")}${opt(VOTE_ICON.wow, "2", `${m.away.short || m.away.name} win`)}</div>
<div class="c" style="text-align:center;margin-top:22px;font-weight:800;font-size:44px;letter-spacing:1px">REACT TO VOTE <span style="color:#7CE21A">·</span> COMMENT YOUR EXACT SCORE</div>
${foot}</div>`);
}
const fitSize = (name: string) => (name.length > 18 ? 40 : name.length > 12 ? 50 : 60);
