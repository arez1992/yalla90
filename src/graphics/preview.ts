// Match preview video (~20 s): the match, recent form, last meetings, this season's real numbers and "comment your score".
import type { Match } from "../types";
import type { Prediction } from "../sources/football";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";
import { scene } from "./roundups";

const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;

/** still = picture for the image post: only the last scene (chances and the question). */
export function previewVideo(m: Match, p: Prediction, tz: string, a: Assets, still = false): VideoPage {
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m.kickoff));
  const L = 5; // seconds per scene
  const scenes: { html: string }[] = [];
  const S = (i: number, last: boolean) => still ? "" : last ? `animation:sceneIn .5s ${(0.7 + i * L).toFixed(2)}s both` : scene(0.7 + i * L, 0.7 + (i + 1) * L);

  scenes.push({ html: `<div class="duel">${crest(a, m.home, "width:330px;height:330px")}<div class="vs c">VS</div>${crest(a, m.away, "width:330px;height:330px")}</div>
<div class="names c"><span>${up(m.home.name)}</span><span>${up(m.away.name)}</span></div>
<div class="ko"><span class="pill">${esc(time)}</span><div class="kl">Kick-off</div></div>` });

  const dots = (f: string) => (f || "").split("").map((c) => `<i class="f ${c}">${c}</i>`).join("") || `<span class="kl">no data</span>`;
  if (p.form.home || p.form.away) scenes.push({ html: `<div class="h c">FORM <span>LAST 5</span></div>
<div class="frow">${crest(a, m.home, "width:110px;height:110px")}<div><div class="tn">${esc(m.home.name)}</div><div class="fs">${dots(p.form.home)}</div></div></div>
<div class="frow">${crest(a, m.away, "width:110px;height:110px")}<div><div class="tn">${esc(m.away.name)}</div><div class="fs">${dots(p.form.away)}</div></div></div>` });

  if (p.h2h.length) scenes.push({ html: `<div class="h c">LAST <span>MEETINGS</span></div>
<div class="h2h">${p.h2h.map((h) => `<div class="hr"><span class="dt">${esc(h.date.slice(0, 4))}</span><span class="t r">${esc(h.home)}</span><b class="c">${h.homeGoals}-${h.awayGoals}</b><span class="t">${esc(h.away)}</span></div>`).join("")}</div>` });

  // Last scene: real numbers of this season (no model guesses). The better value of each row is green.
  const ss = p.season;
  const row = (label: string, h: number, w: number, lowerIsBetter = false, k = 0) => {
    const hb = lowerIsBetter ? h < w : h > w, wb = lowerIsBetter ? w < h : w > h;
    return `<div class="sr" style="${still ? "" : `animation:fadeUp .5s ${(0.9 + (scenes.length) * L + k * 0.15).toFixed(2)}s both`}"><b class="${hb ? "g" : ""}">${h}</b><span>${label}</span><b class="${wb ? "g" : ""}">${w}</b></div>`;
  };
  scenes.push({ html: ss ? `<div class="h c">THIS <span>SEASON</span></div>
<div class="sh">${crest(a, m.home, "width:110px;height:110px")}<span>${esc(m.leagueName)}</span>${crest(a, m.away, "width:110px;height:110px")}</div>
${row("Played", ss.home.played, ss.away.played, false, 0).replace(/class="g"/g, "")}${row("Wins", ss.home.wins, ss.away.wins, false, 1)}${row("Draws", ss.home.draws, ss.away.draws, false, 2).replace(/class="g"/g, "")}${row("Losses", ss.home.losses, ss.away.losses, true, 3)}${row("Goals scored", ss.home.scored, ss.away.scored, false, 4)}${row("Goals conceded", ss.home.conceded, ss.away.conceded, true, 5)}${row("Clean sheets", ss.home.cleanSheets, ss.away.cleanSheets, false, 6)}
<div class="ask c">COMMENT YOUR SCORE 👇</div>` : `<div class="duel">${crest(a, m.home, "width:330px;height:330px")}<div class="vs c">VS</div>${crest(a, m.away, "width:330px;height:330px")}</div>
<div class="names c"><span>${up(m.home.name)}</span><span>${up(m.away.name)}</span></div>
<div class="ask c">COMMENT YOUR SCORE 👇</div>` });

  const n = scenes.length;
  const body = `<div class="title" style="font-size:130px">MATCH<br><span>PREVIEW</span></div>
${scenes.map((s, i) => (still && i < n - 1) ? "" : `<div class="scene" style="${S(i, i === n - 1)}">${s.html}</div>`).join("")}`;
  const css = `
.scene{position:absolute;left:70px;right:70px;top:560px;bottom:180px}
.duel{display:flex;align-items:center;justify-content:space-between;margin-top:60px}.vs{font-weight:900;font-style:italic;font-size:120px;color:#7CE21A}
.names{display:flex;justify-content:space-between;margin-top:30px;font-weight:800;font-size:54px;line-height:1}.names span{width:44%}.names span:last-child{text-align:right}
.ko{margin-top:90px;text-align:center}.ko .pill{font-size:90px;padding:8px 40px}.kl{margin-top:16px;font-size:34px;color:#C9D1C4;font-weight:600}
.h{font-weight:900;font-style:italic;font-size:110px;line-height:1}.h span{color:#7CE21A}
.frow{display:flex;align-items:center;gap:30px;margin-top:70px}.tn{font-weight:800;font-size:50px}
.fs{display:flex;gap:14px;margin-top:14px}.f{font-style:normal;width:84px;height:84px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:46px}
.f.W{background:#7CE21A;color:#0A0D0A}.f.D{background:#8a8f87;color:#0A0D0A}.f.L{background:#e04a3a;color:#fff}
.h2h{margin-top:50px;display:flex;flex-direction:column;gap:18px}
.hr{display:flex;align-items:center;gap:20px;background:rgba(21,26,20,.88);border-radius:14px;padding:20px 26px;font-size:36px;font-weight:700}
.hr .dt{color:#7CE21A;width:90px}.hr .t{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hr .r{text-align:right}.hr b{font-size:54px;width:130px;text-align:center}
.sh{display:flex;align-items:center;justify-content:space-between;margin-top:40px;margin-bottom:10px}.sh span{font-size:34px;font-weight:700;color:#C9D1C4;text-align:center;flex:1}
.sr{display:flex;align-items:center;justify-content:space-between;background:rgba(21,26,20,.88);border-radius:14px;padding:12px 30px;margin-top:12px}
.sr span{font-size:38px;font-weight:700;color:#E6ECE1}.sr b{font-family:'Barlow Condensed';font-weight:800;font-size:58px;width:120px;text-align:center}.sr b.g{color:#7CE21A}
@keyframes fadeUp{0%{opacity:0;transform:translateY(30px)}100%{opacity:1;transform:none}}
.bar{margin-top:46px}.bl{display:flex;justify-content:space-between;font-size:44px;font-weight:700}.bl b{color:#7CE21A;font-size:60px}
.bt{margin-top:10px;height:40px;border-radius:20px;background:rgba(255,255,255,.12);overflow:hidden}.bf{height:100%;background:#7CE21A;border-radius:20px;transform-origin:left}
.ask{position:absolute;left:0;right:0;bottom:20px;text-align:center;font-weight:800;font-size:66px;color:#7CE21A}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}
@keyframes grow{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.title{top:230px!important;font-size:96px!important}.scene{top:440px!important;bottom:150px!important}
.h{font-size:72px}.sr{padding:2px 26px;margin-top:6px}.sr span{font-size:30px}.sr b{font-size:42px}.sh{margin-top:14px;margin-bottom:4px}.sh>*:not(span){width:72px!important;height:72px!important}.bar{margin-top:22px}.bl{font-size:38px}.bl b{font-size:50px}.bt{height:30px}
.ask{position:static;margin-top:34px;font-size:56px}` : ""}`;
  return { ...page(a, m.leagueName, `${m.home.name} vs ${m.away.name}`, body, css, 0.7 + n * L + 1.5), fps: 30 };
}
