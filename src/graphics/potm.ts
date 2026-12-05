// "Player of the match" video (~16 s): the best-rated player with photo, rating and stats, then numbers 2 and 3.
import type { Match } from "../types";
import type { RatedPlayer } from "../sources/football";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";

const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;

export function potmVideo(m: Match, ps: RatedPlayer[], a: Assets, still = false): VideoPage {
  const [best, ...rest] = ps;
  const stats = (p: RatedPlayer) => ([
    ["GOALS", p.goals], ["ASSISTS", p.assists], ["SHOTS ON TARGET", p.shots], ["KEY PASSES", p.keyPasses], ["DRIBBLES", p.dribbles], ["TACKLES", p.tackles], ["SAVES", p.saves],
  ] as [string, number][]).filter(([, v]) => v > 0).slice(0, 4);
  const R = 9; // "also rated" from here
  const body = `<div class="title" style="font-size:120px">PLAYER OF<br><span>THE MATCH</span></div>
<div class="score">${crest(a, m.home, "width:70px;height:70px")}<b class="c">${m.homeGoals} - ${m.awayGoals}</b>${crest(a, m.away, "width:70px;height:70px")}</div>
${a.photo ? `<div class="ph"><img src="${a.photo}" alt=""></div>` : ""}
<div class="rt pop c" style="${d(1.6)}">${best.rating.toFixed(1)}</div>
<div class="who"><div class="nm c in" style="${d(2)}">${up(best.player.name)}</div><div class="tm in" style="${d(2.3)}">${crest(a, best.team, "width:60px;height:60px")}<span>${esc(best.team.name)}</span></div>
<div class="st">${stats(best).map(([k, v], i) => `<div class="s pop" style="${d(3 + i * 0.35)}"><b class="c">${v}</b><span>${k}</span></div>`).join("")}</div></div>
${rest.length ? `<div class="also" style="${still ? "" : `animation:fadeUp .5s ${R}s both`}"><div class="h c">ALSO <span>RATED</span></div>
${rest.map((p, i) => `<div class="row inR" style="${d(R + 0.4 + i * 0.3)}"><b class="c r2">${p.rating.toFixed(1)}</b><div><div class="n2">${esc(p.player.name)}</div><div class="t2">${esc(p.team.name)}</div></div></div>`).join("")}
<div class="ask c">AGREE? COMMENT 👇</div></div>` : ""}`;
  const css = `
.score{position:absolute;right:70px;top:290px;display:flex;align-items:center;gap:18px;font-size:60px;font-weight:800;animation:fadeUp .5s 1s both}
.ph{position:absolute;left:0;right:0;top:540px;height:830px;overflow:hidden;animation:fadeIn .8s 1s both}
.ph img{width:100%;height:100%;object-fit:cover;object-position:50% 15%;animation:zoom 12s linear both}
.ph:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.5),rgba(10,13,10,0) 30%,rgba(10,13,10,.2) 55%,#0A0D0A 96%)}
.rt{position:absolute;right:70px;top:580px;width:220px;height:220px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:110px;display:flex;align-items:center;justify-content:center;box-shadow:0 10px 40px rgba(0,0,0,.6);z-index:3}
.who{position:absolute;left:70px;right:70px;top:${a.photo ? 1130 : 860}px}
.nm{font-weight:900;font-style:italic;font-size:110px;line-height:.92}
.tm{display:flex;align-items:center;gap:18px;margin-top:20px;font-size:44px;font-weight:700}
.st{display:flex;gap:16px;margin-top:40px}.s{flex:1;background:rgba(21,26,20,.9);border-top:6px solid #7CE21A;border-radius:14px;padding:16px;text-align:center}
.s b{display:block;font-size:76px;font-weight:900;color:#7CE21A;line-height:1}.s span{font-size:22px;font-weight:700;letter-spacing:1px;color:#C9D1C4}
.also{position:absolute;left:0;right:0;top:1060px;bottom:150px;background:#0A0D0A;padding:40px 70px;z-index:4${still ? ";display:none" : ""}}
.also .h{font-weight:900;font-style:italic;font-size:80px}.also .h span{color:#7CE21A}
.row{display:flex;align-items:center;gap:30px;margin-top:30px;background:rgba(21,26,20,.9);border-radius:16px;padding:20px 28px}
.r2{width:130px;height:130px;border-radius:50%;border:5px solid #7CE21A;display:flex;align-items:center;justify-content:center;font-size:60px;font-weight:900;color:#7CE21A}
.n2{font-size:50px;font-weight:800}.t2{font-size:32px;color:#C9D1C4;font-weight:600}
.ask{margin-top:44px;text-align:center;font-weight:800;font-size:60px;color:#7CE21A}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.title{top:230px!important;font-size:96px!important}.score{top:250px;font-size:48px}
.ph{top:400px;height:620px}.rt{top:430px;width:180px;height:180px;font-size:90px}
.who{top:${a.photo ? 820 : 640}px}.nm{font-size:88px}.tm{font-size:38px;margin-top:12px}.st{margin-top:24px}.s b{font-size:60px}` : ""}`;
  return { ...page(a, m.leagueName, `${m.home.name} vs ${m.away.name}`, body, css, rest.length ? R + 6 : 10), fps: 30 };
}
