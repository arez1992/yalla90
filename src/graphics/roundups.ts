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

// ---------- shared: hook, progress bar, outro ----------
// Built for watch time (TikTok / Reels reward videos people watch to the end):
// - the first frame already shows the strongest thing (no title card), with a "the best is at the end" teaser;
// - a progress bar shows how much is left; scenes are short (4.5-7 s);
// - the strongest item comes last; the video ends with a question for the comments, then FOLLOW.
const HOOK = 3.6; // seconds
const PROGRESS_CSS = `
.prog{position:absolute;left:70px;right:70px;top:1628px;height:12px;border-radius:6px;background:rgba(255,255,255,.14);overflow:hidden;z-index:8}
.prog i{display:block;height:100%;background:#7CE21A;transform-origin:left;transform:scaleX(0)}
@keyframes prog{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
.hook{position:absolute;left:0;right:0;top:250px;bottom:170px;text-align:center}
.tag{display:inline-block;background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:54px;padding:6px 30px;border-radius:12px;animation:pop .45s .15s cubic-bezier(.2,1.6,.4,1) both}
.tease{position:absolute;left:60px;right:60px;bottom:130px;font-family:'Barlow Condensed';font-weight:800;font-size:60px;line-height:1.05;animation:fadeUp .4s .5s both}
.tease span{color:#7CE21A}
.ask{position:absolute;left:70px;right:70px;top:430px;text-align:center}
.ask .q{font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:132px;line-height:.92}.ask .q span{color:#7CE21A}
.ask .c2{margin-top:40px;font-size:54px;font-weight:800}
.ask .f{margin-top:120px;font-family:'Barlow Condensed';font-weight:900;font-size:96px;line-height:1}.ask .f span{color:#7CE21A}
.counter{position:absolute;left:70px;top:40px;font-family:'Barlow Condensed';font-weight:800;font-size:46px;color:#0A0D0A;background:#7CE21A;padding:0 16px;border-radius:8px;z-index:6}`;
const progress = (total: number) => `<div class="prog"><i style="animation:prog ${total.toFixed(2)}s linear both"></i></div>`;
const askOutro = (t0: number, total: number, q1: string, q2: string) =>
  `<div class="ask" style="${scene(t0, total + 3)}"><div class="q">${up(q1)}<br><span>${up(q2)}</span></div><div class="c2">COMMENT 👇</div><div class="f">FOLLOW <span>YALLA 90</span></div></div>`;

/** How "big" a result is: a wide margin, many goals, an away win. The biggest opens the video (hook) and closes it. */
function weight({ match: m }: RoundupMatch) {
  const diff = Math.abs(m.homeGoals - m.awayGoals), tot = m.homeGoals + m.awayGoals;
  return diff * 1.2 + tot * 0.6 + (m.awayGoals > m.homeGoals ? 1.5 : 0) + (diff === 0 && tot >= 4 ? 1.5 : 0);
}

/** All of the day's results: hook (biggest result), one short scene per match with the scorer's photo, the biggest last, all results, question. */
export function resultsRoundupVideo(dateLabel: string, items0: RoundupMatch[], a: Assets): VideoPage {
  const sorted = [...items0].sort((x, y) => weight(x) - weight(y)); // biggest last
  const big = sorted[sorted.length - 1];
  const items = sorted.slice(-12); // at most 12 match scenes; the list shows all
  const n = items.length;
  const listLen = Math.min(9, 4 + items0.length * 0.35), askLen = 5;
  // Always over 1 minute: 62-80 s.
  const per = Math.max(4.5, Math.min(16, (66 - HOOK - listLen - askLen) / Math.max(1, n)));
  const listAt = HOOK + n * per, askAt = listAt + listLen, total = askAt + askLen;
  const bm = big.match;
  const hook = `<div class="hook" style="${scene(0.05, HOOK)}"><div class="tag">BIGGEST RESULT TODAY</div>
<div class="hd"><div class="side">${crest(a, bm.home, "width:220px;height:220px")}<div class="tn">${esc(bm.home.name)}</div></div>
<div class="big c pop" style="${d(0.3)}">${bm.homeGoals}<span>–</span>${bm.awayGoals}</div>
<div class="side">${crest(a, bm.away, "width:220px;height:220px")}<div class="tn">${esc(bm.away.name)}</div></div></div>
<div class="tease">${items0.length} RESULTS IN 60 SECONDS<br><span>FULL STORY AT THE END 👀</span></div></div>`;
  const scenes = items.map((it, i) => {
    const { match: m, goals } = it, photo = (it as any).photo as { src: string; credit: string } | undefined;
    const t0 = HOOK + i * per, t1 = t0 + per, last = i === n - 1;
    const sc = (side: "home" | "away") => goals.filter((g) => g.team === side).slice(0, 5).map((g, k) =>
      `<div class="in" style="${d(t0 + 0.9 + k * 0.15)}">${esc(g.player.name)} <b>${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</b></div>`).join("");
    return `${photo ? `<img class="bgph" src="${photo.src}" alt="" style="${scene(t0, t1)};object-position:50% 18%"><div class="bgsh" style="${scene(t0, t1)};background:linear-gradient(180deg,rgba(10,13,10,.35) 0%,rgba(10,13,10,.15) 22%,rgba(10,13,10,.8) 46%,#0A0D0A 62%)"></div>` : ""}
<div class="scene" style="${scene(t0, t1)}">
<div class="counter">${last ? "BIGGEST" : `${i + 1}/${n}`}</div>
<div class="ms${photo ? " ph" : ""}"><div class="lgn">${up(m.leagueName)}</div>
<div class="duel"><div class="side">${crest(a, m.home, "width:170px;height:170px")}<div class="tn">${esc(m.home.name)}</div></div>
<div class="big c pop" style="${d(t0 + 0.35)}">${m.homeGoals}<span>–</span>${m.awayGoals}</div>
<div class="side">${crest(a, m.away, "width:170px;height:170px")}<div class="tn">${esc(m.away.name)}</div></div></div>
<div class="goals"><div>${sc("home")}</div><div style="text-align:right">${sc("away")}</div></div></div>
${photo ? `<div class="cr">Photo: ${esc(photo.credit)}</div>` : ""}</div>`;
  }).join("");
  const list = `<div class="scene" style="${scene(listAt, askAt)}"><div class="lt c">ALL <span>RESULTS</span></div><div class="rl">${sorted.slice().reverse().slice(0, 14).map(({ match: m }, i) =>
    `<div class="rr inR" style="${d(listAt + 0.3 + i * 0.1)}"><div class="t r">${esc(m.home.name)}</div><div class="sc c">${m.homeGoals} - ${m.awayGoals}</div><div class="t">${esc(m.away.name)}</div></div>`).join("")}</div></div>`;
  return {
    fps: 24,
    ...page(a, "TODAY'S RESULTS", dateLabel, hook + scenes + list + askOutro(askAt, total, "WHICH RESULT", "SURPRISED YOU?") + progress(total),
      SCENE_CSS + PROGRESS_CSS + `
.hd{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:16px;margin:150px 40px 0}
.safe{z-index:5}
.ms{position:absolute;left:0;right:0;top:330px}.ms.ph{top:640px}
.lgn{text-align:center;font-family:'Barlow Condensed';font-weight:800;font-size:44px;letter-spacing:5px;color:#7CE21A}
.duel{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:20px;margin:40px 40px 0}
.side{display:flex;flex-direction:column;align-items:center;gap:20px;text-align:center}.side .crest{border-width:5px;font-size:56px}.side .crest img{width:78%;height:78%}
.tn{font-family:'Barlow Condensed';font-weight:800;font-size:50px;line-height:1}
.big{font-weight:800;font-size:190px;line-height:1;white-space:nowrap}.big span{color:#7CE21A;padding:0 10px}
.goals{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin:50px 70px 0;font-size:40px;font-weight:600}.goals>div{display:flex;flex-direction:column;gap:10px}.goals b{color:#7CE21A}
.cr{position:absolute;right:70px;bottom:-60px;font-size:18px;color:rgba(255,255,255,.55)}
.lt{text-align:center;font-weight:900;font-style:italic;font-size:110px;margin-top:20px}.lt span{color:#7CE21A}
.rl{margin:30px 50px 0;display:flex;flex-direction:column;gap:10px}
.rr{display:grid;grid-template-columns:1fr 170px 1fr;align-items:center;gap:14px;background:rgba(255,255,255,.07);border-radius:12px;padding:10px 18px}
.rr .t{font-family:'Barlow Condensed';font-weight:700;font-size:38px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rr .t.r{text-align:right}
.rr .sc{text-align:center;font-weight:800;font-size:46px;background:#7CE21A;color:#0A0D0A;border-radius:10px}`, total),
  };
}

/** The day's top stories as a countdown (#5 ... #1): hook teaser, one scene per story with its photo, #1 last, question. */
export function newsRoundupVideo(dateLabel: string, stories: RoundupStory[], a: Assets): VideoPage {
  const n = stories.length; // stories come best first
  const askLen = 5;
  const per = Math.max(7, Math.min(18, (62 - HOOK - askLen) / Math.max(1, n))); // reading time; always over 1 minute
  const askAt = HOOK + n * per, total = askAt + askLen;
  const order = stories.map((s, i) => ({ s, rank: i + 1 })).reverse(); // #n first, #1 last
  const strip = stories.filter((s) => s.photo).slice(0, 4);
  const hook = `<div class="hook" style="${scene(0.05, HOOK)}"><div class="tag">TODAY'S TOP ${n}</div>
<div class="strip">${strip.map((s, i) => `<div class="tile pop" style="${d(0.2 + i * 0.12)}"><img src="${s.photo!.src}" alt=""></div>`).join("")}</div>
<div class="h1 c">${up(stories[0]?.headline.split(" ").slice(0, 6).join(" ") ?? "")}…</div>
<div class="tease">${n} STORIES YOU MISSED<br><span>NO. 1 IS AT THE END 👀</span></div></div>`;
  const scenes = order.map(({ s, rank }, i) => {
    const t0 = HOOK + i * per, t1 = t0 + per;
    const size = s.headline.length > 50 ? 92 : s.headline.length > 32 ? 110 : 130;
    return `${s.photo ? `<img class="bgph" src="${s.photo.src}" alt="" style="${scene(t0, t1)};object-position:50% 22%"><div class="bgsh" style="${scene(t0, t1)};background:linear-gradient(180deg,rgba(10,13,10,.45) 0%,rgba(10,13,10,.2) 25%,rgba(10,13,10,.85) 52%,#0A0D0A 70%)"></div>` : ""}
<div class="scene" style="${scene(t0, t1)}">
<div class="rank c pop" style="${d(t0 + 0.2)}">#${rank}</div>
<div class="nb"><div class="pill">${esc(s.source.replace(/\s*\(official Instagram\)/i, "").slice(0, 40))}</div>
<div class="hl c" style="font-size:${size}px">${up(s.headline)}</div>
<div class="sm in" style="${d(t0 + 1.0)}">${esc(s.summary.slice(0, 200))}</div></div>
${s.photo ? `<div class="cr">Photo: ${esc(s.photo.credit)}</div>` : ""}</div>`;
  }).join("");
  return {
    fps: 24,
    ...page(a, "TOP NEWS", dateLabel, hook + scenes + askOutro(askAt, total, "WHICH STORY", "IS THE BIGGEST?") + progress(total),
      SCENE_CSS + PROGRESS_CSS + `
.safe{z-index:5}
.strip{display:flex;justify-content:center;gap:18px;margin-top:70px}
.tile{width:210px;height:300px;border-radius:18px;overflow:hidden;border:4px solid #7CE21A}.tile img{width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.h1{margin:60px 60px 0;font-weight:800;font-size:76px;line-height:1;filter:blur(16px)}
.rank{position:absolute;left:60px;top:30px;font-weight:900;font-style:italic;font-size:200px;line-height:1;color:#7CE21A;text-shadow:0 10px 30px rgba(0,0,0,.6)}
.nb{position:absolute;left:70px;right:70px;bottom:120px}.nb .pill{font-size:34px}
.hl{margin-top:24px;font-weight:800;line-height:.98}
.sm{margin-top:26px;font-size:36px;font-weight:600;color:#d5dccf;line-height:1.3}
.cr{position:absolute;right:70px;bottom:-60px;font-size:18px;color:rgba(255,255,255,.55)}`, total),
  };
}

// ---------- FOOTVORA (second TikTok account): its own long-video layouts ----------
// Not the Yalla 90 layout in other colours: scoreboard cards with framed photos, a story-style segmented progress bar
// at the top, a TV-news look with a ticker for the news, other scene motion (slides up), red full-screen question.
const R = "#F0222B", INK = "#0B0B0E";
const sceneB = (t0: number, t1: number) => `animation:upIn .45s ${t0.toFixed(2)}s cubic-bezier(.2,1,.3,1) both,upOut .4s ${(t1 - 0.4).toFixed(2)}s forwards`;
const B_CSS = `
.safe{z-index:5}
@keyframes upIn{0%{opacity:0;transform:translateY(160px)}100%{opacity:1;transform:none}}
@keyframes upOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateY(-160px)}}
@keyframes seg{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
@keyframes tick{0%{transform:translateX(0)}100%{transform:translateX(-50%)}}
.segs{position:absolute;left:60px;right:60px;top:20px;display:flex;gap:8px;z-index:9}
.segs b{flex:1;height:10px;background:rgba(255,255,255,.22);overflow:hidden;border-radius:2px}.segs b i{display:block;height:100%;background:#fff;transform-origin:left;transform:scaleX(0)}
.fb{position:absolute;left:0;right:0;top:250px;bottom:170px}
.fb-k{position:absolute;right:60px;top:40px;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:150px;line-height:1;color:transparent;-webkit-text-stroke:3px ${R}}
.fb-lg{display:inline-block;background:${R};color:#fff;font-weight:800;font-size:34px;letter-spacing:3px;padding:6px 22px;transform:skewX(-12deg)}
.fb-frame{position:relative;margin:0 auto;width:900px;height:660px;border:8px solid #fff;box-shadow:16px 16px 0 ${R};overflow:hidden;transform:rotate(-2deg);background:#222}
.fb-frame img{width:100%;height:100%;object-fit:cover;object-position:50% 20%;filter:grayscale(.15) contrast(1.1)}
.fb-board{margin:0 60px;background:#fff;color:${INK};box-shadow:0 18px 40px rgba(0,0,0,.55)}
.fb-tr{display:grid;grid-template-columns:130px 1fr 170px;align-items:center;height:160px;border-bottom:3px solid #e6e6ea}.fb-tr:last-child{border-bottom:none}
.fb-tr .crest{margin-left:26px;width:92px!important;height:92px!important;border-radius:12px!important}
.fb-tr .nm{font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:68px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:${INK}}
.fb-tr .sc{height:100%;display:flex;align-items:center;justify-content:center;background:${R};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:116px}
.fb-tr.w .nm{text-decoration:underline;text-decoration-color:${R};text-decoration-thickness:6px;text-underline-offset:8px}
.fb-chips{display:flex;flex-wrap:wrap;gap:12px;margin:26px 60px 0}.fb-chips span{background:rgba(255,255,255,.1);border-left:6px solid ${R};padding:10px 18px;font-size:38px;font-weight:700}.fb-chips b{color:${R}}
.fb-q{position:absolute;inset:0;background:${R};display:flex;flex-direction:column;justify-content:center;padding:0 80px;z-index:6}
.fb-q .a{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:150px;line-height:.9;color:#fff}.fb-q .a span{color:${INK}}
.fb-q .b{margin-top:40px;font-size:56px;font-weight:800;color:#fff}.fb-q .c{margin-top:110px;display:inline-block;align-self:flex-start;background:${INK};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:84px;padding:10px 34px}
.fb-hk{padding:0 60px}.fb-hk .t{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:170px;line-height:.86;color:#fff}.fb-hk .t span{color:${R}}
.fb-hk .s{margin-top:30px;font-size:46px;font-weight:800}.fb-hk .s span{background:${R};color:#fff;padding:0 12px}
.fb-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:30px 60px 0}
.fb-mini{background:#fff;color:${INK};display:grid;grid-template-columns:1fr 76px;font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:40px}
.fb-mini div{padding:8px 14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fb-mini b{background:${R};color:#fff;text-align:center}
.fb-title{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:110px;line-height:1;margin:0 60px}.fb-title span{color:${R}}
.fb-news-ph{position:relative;margin:0 60px;height:700px;overflow:hidden;border-bottom:10px solid ${R}}.fb-news-ph img{width:100%;height:100%;object-fit:cover;object-position:50% 22%}
.fb-rank{position:absolute;left:0;top:0;background:${R};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:120px;line-height:1;padding:10px 26px}
.fb-lower{margin:0 60px;background:#fff;color:${INK};padding:22px 28px}.fb-lower .src{display:inline-block;background:${INK};color:#fff;font-size:26px;font-weight:800;letter-spacing:2px;padding:4px 14px}
.fb-lower .hl{margin-top:14px;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;line-height:.98;color:${INK}}
.fb-sum{margin:26px 60px 0;font-size:40px;font-weight:600;line-height:1.3;color:#e8e8ec}
.fb-ticker{position:absolute;left:0;right:0;top:1580px;height:64px;background:#fff;overflow:hidden;z-index:7;display:flex;align-items:center}
.fb-ticker .lb{flex:none;background:${R};color:#fff;font-weight:900;font-size:30px;height:100%;display:flex;align-items:center;padding:0 22px;z-index:2}
.fb-ticker .tx{white-space:nowrap;color:${INK};font-weight:800;font-size:30px;animation:tick 30s linear infinite}
.fb-slots{margin:40px 60px 0;display:flex;flex-direction:column;gap:14px}
.fb-slot{display:grid;grid-template-columns:120px 1fr;background:#fff;color:${INK};height:120px;align-items:center}
.fb-slot b{height:100%;display:flex;align-items:center;justify-content:center;background:${INK};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:60px}
.fb-slot span{padding:0 20px;font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:40px;filter:blur(9px)}
.fb-slot.one b{background:${R}}.fb-slot.one span{filter:none;color:${R}}`;
const segs = (times: [number, number][]) => `<div class="segs">${times.map(([a, b]) => `<b><i style="animation:seg ${(b - a).toFixed(2)}s ${a.toFixed(2)}s linear both"></i></b>`).join("")}</div>`;
const askB = (t0: number, total: number, a1: string, a2: string) =>
  `<div class="fb-q" style="${sceneB(t0, total + 3)}"><div class="a">${up(a1)}<br><span>${up(a2)}</span></div><div class="b">DROP IT IN THE COMMENTS 👇</div><div class="c">FOLLOW FOOTVORA</div></div>`;

const board = (a: Assets, m: Match) => {
  const hw = m.homeGoals > m.awayGoals, aw = m.awayGoals > m.homeGoals;
  return `<div class="fb-board"><div class="fb-tr${hw ? " w" : ""}">${crest(a, m.home)}<div class="nm">${esc(m.home.name)}</div><div class="sc">${m.homeGoals}</div></div>
<div class="fb-tr${aw ? " w" : ""}">${crest(a, m.away)}<div class="nm">${esc(m.away.name)}</div><div class="sc">${m.awayGoals}</div></div></div>`;
};

export function resultsRoundupVideoB(dateLabel: string, items0: RoundupMatch[], a: Assets): VideoPage {
  const sorted = [...items0].sort((x, y) => weight(x) - weight(y));
  const big = sorted[sorted.length - 1];
  const items = sorted.slice(-12), n = items.length;
  const listLen = Math.min(9, 4 + items0.length * 0.3), askLen = 5;
  const per = Math.max(4.5, Math.min(16, (66 - HOOK - listLen - askLen) / Math.max(1, n)));
  const listAt = HOOK + n * per, askAt = listAt + listLen, total = askAt + askLen;
  const times: [number, number][] = [[0, HOOK], ...items.map((_, i) => [HOOK + i * per, HOOK + (i + 1) * per] as [number, number]), [listAt, askAt], [askAt, total]];
  const hook = `<div class="fb" style="${sceneB(0.05, HOOK)}"><div class="fb-hk"><div class="t">FINAL<br><span>SCORES</span></div>
<div class="s">${items0.length} games · <span>wait for No. 1</span> 👀</div></div>
<div style="margin-top:120px;transform:rotate(-2deg)">${board(a, big.match)}</div></div>`;
  const scenes = items.map((it, i) => {
    const { match: m, goals } = it, photo = (it as any).photo as { src: string; credit: string } | undefined;
    const t0 = HOOK + i * per, t1 = t0 + per, last = i === n - 1;
    const chips = goals.slice(0, 6).map((g) => `<span>${esc(g.player.name)} <b>${g.minute}'</b></span>`).join("");
    return `<div class="fb" style="${sceneB(t0, t1)}">
<div class="fb-k">${last ? "#1" : String(i + 1).padStart(2, "0")}</div>
<div style="margin:0 60px 26px"><div class="fb-lg">${up(m.leagueName)}</div></div>
${photo ? `<div class="fb-frame"><img src="${photo.src}" alt=""></div><div style="height:50px"></div>` : `<div style="height:300px"></div>`}
${board(a, m)}<div class="fb-chips">${chips}</div>
${photo ? `<div style="position:absolute;right:60px;bottom:-40px;font-size:18px;color:rgba(255,255,255,.55)">Photo: ${esc(photo.credit)}</div>` : ""}</div>`;
  }).join("");
  const list = `<div class="fb" style="${sceneB(listAt, askAt)}"><div class="fb-title">ALL <span>SCORES</span></div><div class="fb-grid">${sorted.slice().reverse().slice(0, 16).map(({ match: m }) =>
    `<div class="fb-mini"><div>${esc(m.home.name)}</div><b>${m.homeGoals}</b><div>${esc(m.away.name)}</div><b>${m.awayGoals}</b></div>`).join("")}</div></div>`;
  return {
    fps: 24,
    ...page(a, "FINAL SCORES", dateLabel, hook + scenes + list + askB(askAt, total, "Biggest", "surprise?") + segs(times), B_CSS, total),
  };
}

export function newsRoundupVideoB(dateLabel: string, stories: RoundupStory[], a: Assets): VideoPage {
  const n = stories.length, askLen = 5;
  const per = Math.max(7, Math.min(18, (62 - HOOK - askLen) / Math.max(1, n)));
  const askAt = HOOK + n * per, total = askAt + askLen;
  const order = stories.map((s, i) => ({ s, rank: i + 1 })).reverse();
  const times: [number, number][] = [[0, HOOK], ...order.map((_, i) => [HOOK + i * per, HOOK + (i + 1) * per] as [number, number]), [askAt, total]];
  const hook = `<div class="fb" style="${sceneB(0.05, HOOK)}"><div class="fb-hk"><div class="t">TOP <span>${n}</span><br>TODAY</div></div>
<div class="fb-slots">${order.map(({ s, rank }) => `<div class="fb-slot${rank === 1 ? " one" : ""}"><b>${rank}</b><span>${rank === 1 ? "??? WAIT FOR IT 👀" : up(s.headline)}</span></div>`).join("")}</div></div>`;
  const scenes = order.map(({ s, rank }, i) => {
    const t0 = HOOK + i * per, t1 = t0 + per;
    const size = s.headline.length > 50 ? 70 : s.headline.length > 32 ? 84 : 100;
    return `<div class="fb" style="${sceneB(t0, t1)}">
<div class="fb-news-ph">${s.photo ? `<img src="${s.photo.src}" alt="">` : `<div style="width:100%;height:100%;background:repeating-linear-gradient(135deg,${R} 0 40px,#7A0A10 40px 80px)"></div>`}<div class="fb-rank">#${rank}</div></div>
<div class="fb-lower"><div class="src">${esc(s.source.replace(/\s*\(official Instagram\)/i, "").slice(0, 40).toUpperCase())}</div><div class="hl" style="font-size:${size}px">${up(s.headline)}</div></div>
<div class="fb-sum">${esc(s.summary.slice(0, 180))}</div>
${s.photo ? `<div style="position:absolute;right:60px;bottom:-40px;font-size:18px;color:rgba(255,255,255,.55)">Photo: ${esc(s.photo.credit)}</div>` : ""}</div>`;
  }).join("");
  const tickerText = stories.map((s) => up(s.headline)).join("   •   ");
  const ticker = `<div class="fb-ticker"><div class="lb">FOOTVORA</div><div class="tx">${tickerText}   •   ${tickerText}   •   </div></div>`;
  return {
    fps: 24,
    ...page(a, "TOP NEWS", dateLabel, hook + scenes + ticker + askB(askAt, total, "Biggest", "story?") + segs(times), B_CSS, total),
  };
}
