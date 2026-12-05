// Long videos (60-90 s, good for TikTok's Creator Rewards): a scene per match or per story, then a summary.
// Each scene fades in and out on its own time window; everything stays deterministic for frame-by-frame recording.
import type { Match, MatchEvent } from "../types";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";

export interface RoundupMatch { match: Match; goals: MatchEvent[] }
export interface RoundupStory { headline: string; summary: string; source: string; photo?: { src: string; credit: string } }

const up = (s: string) => esc(String(s ?? "").toUpperCase());
const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;
/** A scene visible from t0 to t1: fades in, then out (the "out" animation only fills forwards, so it cannot show it early). */
export const scene = (t0: number, t1: number) => `animation:sceneIn .5s ${t0.toFixed(2)}s both,sceneOut .45s ${(t1 - 0.45).toFixed(2)}s forwards`;

const SCENE_CSS = `
.scene{position:absolute;left:0;right:0;top:250px;bottom:170px}
.counter{position:absolute;left:70px;top:40px;font-family:'Barlow Condensed';font-weight:800;font-size:40px;color:#7CE21A;z-index:6}
.intro{position:absolute;left:70px;right:70px;top:520px}
.intro .t{font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:170px;line-height:.88}
.intro .t span{color:#7CE21A}.intro .s{margin-top:26px;font-size:40px;font-weight:600;color:#d5dccf}
.outro{position:absolute;left:70px;right:70px;top:640px;text-align:center}
.outro .t{font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:120px;line-height:.95}.outro .t span{color:#7CE21A}
.outro .s{margin-top:24px;font-size:38px;color:#d5dccf}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}`;

function introOutro(total: number, title: string, accent: string, sub: string, end: number) {
  return `<div class="intro" style="${scene(0.7, 4.2)}"><div class="t">${up(title)}<br><span>${up(accent)}</span></div><div class="s">${esc(sub)}</div></div>
<div class="outro" style="${scene(end, total + 3)}"><div class="t">FOLLOW<br><span>YALLA 90</span></div><div class="s">Football Never Stops ⚽</div></div>`;
}

/** All of the day's results: intro, one scene per match (score, scorers), a summary list, outro. */
export function resultsRoundupVideo(dateLabel: string, items: RoundupMatch[], a: Assets): VideoPage {
  const n = items.length;
  const listLen0 = Math.min(12, 4 + n * 0.5);
  // Always over 1 minute (TikTok rewards videos over 60 s): 64 s or more in total, at most ~90 s.
  const per = Math.max(5.5, Math.min(16, (64 - 4.2 - listLen0 - 4) / Math.max(1, n)));
  const start = 4.2;
  const listAt = start + n * per, listLen = listLen0, end = listAt + listLen, total = end + 4;
  const scenes = items.map(({ match: m, goals }, i) => {
    const t0 = start + i * per, t1 = t0 + per;
    const sc = (side: "home" | "away") => goals.filter((g) => g.team === side).slice(0, 6).map((g, k) =>
      `<div class="in" style="${d(t0 + 1.4 + k * 0.2)}">${esc(g.player.name)} <b>${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</b></div>`).join("");
    return `<div class="scene" style="${scene(t0, t1)}">
<div class="counter">${i + 1}/${n}</div>
<div class="lgn">${up(m.leagueName)}</div>
<div class="duel"><div class="side">${crest(a, m.home, "width:200px;height:200px")}<div class="tn">${esc(m.home.name)}</div></div>
<div class="big c pop" style="${d(t0 + 0.6)}">${m.homeGoals}<span>–</span>${m.awayGoals}</div>
<div class="side">${crest(a, m.away, "width:200px;height:200px")}<div class="tn">${esc(m.away.name)}</div></div></div>
<div class="goals"><div>${sc("home")}</div><div style="text-align:right">${sc("away")}</div></div>
<div class="ftb"><span>FULL TIME</span></div></div>`;
  }).join("");
  const list = `<div class="scene" style="${scene(listAt, end)}"><div class="lt c">ALL <span>RESULTS</span></div><div class="rl">${items.slice(0, 14).map(({ match: m }, i) =>
    `<div class="rr inR" style="${d(listAt + 0.5 + i * 0.15)}"><div class="t r">${esc(m.home.name)}</div><div class="sc c">${m.homeGoals} - ${m.awayGoals}</div><div class="t">${esc(m.away.name)}</div></div>`).join("")}</div></div>`;
  return {
    fps: 24,
    ...page(a, "TODAY'S RESULTS", dateLabel, introOutro(total, "TODAY'S", "RESULTS", `${n} matches · ${dateLabel}`, end) + scenes + list,
      SCENE_CSS + `
.lgn{text-align:center;font-family:'Barlow Condensed';font-weight:800;font-size:44px;letter-spacing:5px;color:#7CE21A;margin-top:130px}
.duel{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:20px;margin:80px 50px 0}
.side{display:flex;flex-direction:column;align-items:center;gap:22px;text-align:center}.side .crest{border-width:5px;font-size:60px}.side .crest img{width:150px;height:150px}
.tn{font-family:'Barlow Condensed';font-weight:800;font-size:52px;line-height:1}
.big{font-weight:800;font-size:200px;line-height:1;white-space:nowrap}.big span{color:#7CE21A;padding:0 10px}
.goals{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin:90px 80px 0;font-size:40px;font-weight:600}.goals>div{display:flex;flex-direction:column;gap:12px}.goals b{color:#7CE21A}
.ftb{position:absolute;left:0;right:0;bottom:40px;text-align:center}.ftb span{display:inline-block;background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:60px;padding:4px 30px;border-radius:12px}
.lt{text-align:center;font-weight:900;font-style:italic;font-size:110px;margin-top:20px}.lt span{color:#7CE21A}
.rl{margin:30px 50px 0;display:flex;flex-direction:column;gap:10px}
.rr{display:grid;grid-template-columns:1fr 170px 1fr;align-items:center;gap:14px;background:rgba(255,255,255,.07);border-radius:12px;padding:10px 18px}
.rr .t{font-family:'Barlow Condensed';font-weight:700;font-size:38px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rr .t.r{text-align:right}
.rr .sc{text-align:center;font-weight:800;font-size:46px;background:#7CE21A;color:#0A0D0A;border-radius:10px}`, total),
  };
}

/** The day's top stories: intro, one scene per story with its own photo, outro. */
export function newsRoundupVideo(dateLabel: string, stories: RoundupStory[], a: Assets): VideoPage {
  const n = stories.length;
  const per = Math.max(8, Math.min(19, (64 - 4.2 - 4) / Math.max(1, n))); // always over 1 minute
  const start = 4.2, end = start + n * per, total = end + 4;
  const scenes = stories.map((s, i) => {
    const t0 = start + i * per, t1 = t0 + per;
    const size = s.headline.length > 50 ? 96 : s.headline.length > 32 ? 116 : 136;
    return `${s.photo ? `<img class="sp" src="${s.photo.src}" alt="" style="${scene(t0, t1)}"><div class="ss" style="${scene(t0, t1)}"></div>` : ""}
<div class="scene" style="${scene(t0, t1)}">
<div class="counter">${i + 1}/${n}</div>
<div class="nb"><div class="pill">${esc(s.source.replace(/\s*\(official Instagram\)/i, "").slice(0, 40))}</div>
<div class="hl c" style="font-size:${size}px">${up(s.headline)}</div>
<div class="sm in" style="${d(t0 + 1.2)}">${esc(s.summary.slice(0, 220))}</div></div>
${s.photo ? `<div class="cr">Photo: ${esc(s.photo.credit)}</div>` : ""}</div>`;
  }).join("");
  return {
    fps: 24,
    ...page(a, "TOP NEWS", dateLabel, introOutro(total, "TODAY'S", "TOP NEWS", `${n} stories · ${dateLabel}`, end) + scenes,
      SCENE_CSS + `
.sp{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 25%;filter:saturate(1.1) contrast(1.05)}
.ss{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.55) 0%,rgba(10,13,10,.25) 25%,rgba(10,13,10,.85) 55%,#0A0D0A 72%)}
.nb{position:absolute;left:70px;right:70px;bottom:120px}.nb .pill{font-size:34px}
.hl{margin-top:24px;font-weight:800;line-height:.98}
.sm{margin-top:26px;font-size:36px;font-weight:600;color:#d5dccf;line-height:1.3}
.cr{position:absolute;right:70px;bottom:-130px;font-size:18px;color:rgba(255,255,255,.55)}`, total),
  };
}
