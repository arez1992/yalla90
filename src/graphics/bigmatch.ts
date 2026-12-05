// "Big match of the day" (~75 s, long enough for TikTok's Creator Rewards): the day's biggest match told in scenes:
// the match, the league table, form, last meetings, this season's numbers, top scorers, a strength comparison and
// the data model's prediction (API-Football: Poisson model + form + head-to-head + attack/defence), then "your score?".
// Everything shown is real data; a scene with no data is left out.
import type { Match } from "../types";
import type { Prediction } from "../sources/football";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";
import { scene } from "./roundups";

export interface BigMatchData {
  match: Match;
  prediction: Prediction;
  /** League table rows of both clubs (from the standings), when known. */
  table?: { home?: { rank: number; points: number; played: number }; away?: { rank: number; points: number; played: number } };
  /** Best scorer of each club in this competition, when known. */
  scorers?: { home?: { name: string; goals: number }; away?: { name: string; goals: number } };
}

const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const fade = (t: number) => `animation:fadeUp .45s ${t.toFixed(2)}s both`;

export function bigMatchVideo(d: BigMatchData, tz: string, a: Assets): VideoPage {
  const { match: m, prediction: p } = d;
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m.kickoff));
  const scenes: { html: string; len: number }[] = [];
  const c = (t: Match["home"], px: number) => crest(a, t, `width:${px}px;height:${px}px`);
  const head = (w1: string, w2: string) => `<div class="h c">${w1} <span>${w2}</span></div>`;

  // 1. The hook: the match itself, big.
  scenes.push({ len: 7, html: `<div class="kick c">BIG MATCH <span>OF THE DAY</span></div>
<div class="duel">${c(m.home, 340)}<div class="vs c">VS</div>${c(m.away, 340)}</div>
<div class="names c"><span>${up(m.home.name)}</span><span>${up(m.away.name)}</span></div>
<div class="ko"><span class="pill">${esc(time)}</span><div class="kl">${esc(m.leagueName)}${m.round ? ` · ${esc(m.round)}` : ""}</div></div>` });

  // 2. League table.
  const th = d.table?.home, ta = d.table?.away;
  if (th && ta) scenes.push({ len: 8, html: `${head("LEAGUE", "TABLE")}
${[[m.home, th], [m.away, ta]].map(([t, r]: any, i) => `<div class="trow" style="${fade(0.4 + i * 0.25)}"><b class="rk c">${r.rank}</b>${c(t, 120)}<div class="tn">${esc(t.name)}<small>${r.played} played</small></div><b class="pt c">${r.points}<small>PTS</small></b></div>`).join("")}
<div class="note" style="${fade(1)}">${th.rank < ta.rank ? esc(m.home.name) : esc(m.away.name)} are ${Math.abs(th.points - ta.points)} point${Math.abs(th.points - ta.points) === 1 ? "" : "s"} ${th.points === ta.points ? "level" : "ahead"}</div>` });

  // 3. Form.
  const dots = (f: string, t0: number) => (f || "").split("").map((x, i) => `<i class="f ${x}" style="animation:pop .3s ${(t0 + i * 0.12).toFixed(2)}s both">${x}</i>`).join("") || `<span class="kl">no data</span>`;
  const pts = (f: string) => f.split("").reduce((s, x) => s + (x === "W" ? 3 : x === "D" ? 1 : 0), 0);
  if (p.form.home || p.form.away) scenes.push({ len: 8, html: `${head("FORM", "LAST 5")}
<div class="frow">${c(m.home, 120)}<div><div class="tn">${esc(m.home.name)}</div><div class="fs">${dots(p.form.home, 0.5)}</div></div><b class="fp c">${pts(p.form.home)}<small>/15</small></b></div>
<div class="frow">${c(m.away, 120)}<div><div class="tn">${esc(m.away.name)}</div><div class="fs">${dots(p.form.away, 0.9)}</div></div><b class="fp c">${pts(p.form.away)}<small>/15</small></b></div>` });

  // 4. Last meetings with a W-D-W summary.
  if (p.h2h.length) {
    const hw = p.h2h.filter((h) => (h.home === m.home.name ? h.homeGoals > h.awayGoals : h.awayGoals > h.homeGoals) && h.homeGoals !== h.awayGoals).length;
    const dr = p.h2h.filter((h) => h.homeGoals === h.awayGoals).length;
    const aw = p.h2h.length - hw - dr;
    scenes.push({ len: 10, html: `${head("HEAD", "TO HEAD")}
<div class="sum c"><div><b>${hw}</b><span>${esc(m.home.short || m.home.name)} WINS</span></div><div><b>${dr}</b><span>DRAWS</span></div><div><b>${aw}</b><span>${esc(m.away.short || m.away.name)} WINS</span></div></div>
<div class="h2h">${p.h2h.map((h, i) => `<div class="hr" style="${fade(0.6 + i * 0.2)}"><span class="dt">${esc(h.date.slice(0, 4))}</span><span class="t r">${esc(h.home)}</span><b class="c">${h.homeGoals}-${h.awayGoals}</b><span class="t">${esc(h.away)}</span></div>`).join("")}</div>` });
  }

  // 5. This season's numbers.
  const ss = p.season;
  if (ss) {
    const row = (label: string, h: number, w: number, low = false, k = 0, plain = false) => {
      const hb = !plain && (low ? h < w : h > w), wb = !plain && (low ? w < h : w > h);
      return `<div class="sr" style="${fade(0.5 + k * 0.18)}"><b class="${hb ? "g" : ""}">${h}</b><span>${label}</span><b class="${wb ? "g" : ""}">${w}</b></div>`;
    };
    scenes.push({ len: 10, html: `${head("THIS", "SEASON")}
<div class="sh">${c(m.home, 110)}<span>${esc(m.leagueName)}</span>${c(m.away, 110)}</div>
${row("Played", ss.home.played, ss.away.played, false, 0, true)}${row("Wins", ss.home.wins, ss.away.wins, false, 1)}${row("Draws", ss.home.draws, ss.away.draws, false, 2, true)}${row("Losses", ss.home.losses, ss.away.losses, true, 3)}${row("Goals scored", ss.home.scored, ss.away.scored, false, 4)}${row("Goals conceded", ss.home.conceded, ss.away.conceded, true, 5)}${row("Clean sheets", ss.home.cleanSheets, ss.away.cleanSheets, false, 6)}` });
  }

  // 6. Players to watch: each club's top scorer in this competition.
  const sh = d.scorers?.home, sa = d.scorers?.away;
  if (sh || sa) scenes.push({ len: 8, html: `${head("PLAYERS", "TO WATCH")}
${[[m.home, sh], [m.away, sa]].filter(([, s]) => s).map(([t, s]: any, i) => `<div class="pw" style="${fade(0.5 + i * 0.3)}">${c(t, 130)}<div><div class="pn c">${up(s.name)}</div><div class="kl">${esc(t.name)} · top scorer</div></div><b class="c">${s.goals}<small>GOALS</small></b></div>`).join("")}` });

  // 7. Strength comparison (API-Football's comparison, in %).
  const cmp = p.comparison;
  if (cmp) {
    const bar = (label: string, v: { home: number; away: number }, k: number) => `<div class="cmp" style="${fade(0.5 + k * 0.2)}"><div class="cl"><b>${v.home}%</b><span>${label}</span><b>${v.away}%</b></div>
<div class="ct"><i style="width:${v.home}%;animation:grow .7s ${(0.7 + k * 0.2).toFixed(2)}s both"></i><i class="aw" style="width:${v.away}%;animation:growR .7s ${(0.7 + k * 0.2).toFixed(2)}s both"></i></div></div>`;
    scenes.push({ len: 10, html: `${head("HEAD TO", "HEAD STRENGTH")}
<div class="sh">${c(m.home, 100)}<span>${esc(m.home.short || "")} vs ${esc(m.away.short || "")}</span>${c(m.away, 100)}</div>
${bar("Attack", cmp.att, 0)}${bar("Defence", cmp.def, 1)}${bar("Form", cmp.form, 2)}${bar("Head to head", cmp.h2h, 3)}${bar("Overall", cmp.total, 4)}` });
  }

  // 8. The prediction: the data model's win chances (never our guess).
  const pc = p.percent;
  if (pc.home + pc.draw + pc.away > 0) {
    const fav = pc.home > pc.away && pc.home > pc.draw ? m.home.name : pc.away > pc.home && pc.away > pc.draw ? m.away.name : "";
    const pb = (label: string, v: number, k: number, hi: boolean) => `<div class="pbar" style="${fade(0.5 + k * 0.25)}"><div class="pbl"><span>${esc(label)}</span><b class="${hi ? "" : "w"}">${v}%</b></div><div class="pbt"><div class="pbf ${hi ? "" : "w"}" style="width:${v}%;animation:grow .8s ${(0.8 + k * 0.25).toFixed(2)}s both"></div></div></div>`;
    const top = Math.max(pc.home, pc.draw, pc.away);
    scenes.push({ len: 10, html: `${head("THE DATA", "SAYS")}
${pb(`${m.home.name} win`, pc.home, 0, pc.home === top)}${pb("Draw", pc.draw, 1, pc.draw === top)}${pb(`${m.away.name} win`, pc.away, 2, pc.away === top)}
${fav ? `<div class="fav c" style="${fade(1.8)}">FAVOURITE: <span>${up(fav)}</span></div>` : ""}
<div class="src" style="${fade(2)}">Prediction model: API-Football (Poisson model, form, head-to-head, attack &amp; defence). Not a guarantee.</div>` });
  }

  // 9. The question.
  scenes.push({ len: 6, html: `<div class="duel" style="margin-top:120px">${c(m.home, 300)}<div class="vs c">?</div>${c(m.away, 300)}</div>
<div class="ask2 c">WHAT'S YOUR<br><span>SCORE?</span></div><div class="kl" style="text-align:center;margin-top:30px;font-size:44px">Comment below 👇 · Follow for more</div>` });

  // Timeline.
  let t = 0.7;
  const n = scenes.length;
  const body = scenes.map((s, i) => {
    const t0 = t, t1 = t + s.len; t = t1;
    const anim = i === n - 1 ? `animation:sceneIn .5s ${t0.toFixed(2)}s both` : scene(t0, t1);
    // Inner delays are relative to the scene start.
    const html = s.html.replace(/animation:(\w+) ([.\d]+)s ([.\d]+)s/g, (_, name, dur, del) => `animation:${name} ${dur}s ${(t0 + Number(del)).toFixed(2)}s`);
    return `<div class="scene" style="${anim}">${html}</div>`;
  }).join("");
  const css = `
.scene{position:absolute;left:70px;right:70px;top:300px;bottom:180px}
.kick{text-align:center;font-weight:900;font-style:italic;font-size:110px;line-height:.9}.kick span{color:#7CE21A;display:block}
.duel{display:flex;align-items:center;justify-content:space-between;margin-top:70px}.vs{font-weight:900;font-style:italic;font-size:120px;color:#7CE21A}
.names{display:flex;justify-content:space-between;margin-top:30px;font-weight:800;font-size:54px;line-height:1}.names span{width:44%;text-align:center}
.ko{margin-top:70px;text-align:center}.ko .pill{font-size:90px;padding:8px 40px}.kl{margin-top:16px;font-size:34px;color:#C9D1C4;font-weight:600}
.h{font-weight:900;font-style:italic;font-size:110px;line-height:1;margin-bottom:30px}.h span{color:#7CE21A}
.trow{display:flex;align-items:center;gap:28px;background:rgba(21,26,20,.9);border-radius:18px;padding:26px 30px;margin-top:26px}
.rk{font-weight:900;font-size:90px;color:#7CE21A;width:110px;text-align:center}.tn{flex:1;font-weight:800;font-size:46px}.tn small{display:block;font-size:30px;color:#C9D1C4;font-weight:600}
.pt{font-weight:800;font-size:90px;text-align:center}.pt small,.fp small{display:block;font-size:28px;color:#C9D1C4}
.note{margin-top:50px;text-align:center;font-size:44px;font-weight:700;color:#E6ECE1}
.frow{display:flex;align-items:center;gap:30px;margin-top:70px}.frow>div:nth-child(2){flex:1}.fp{font-weight:800;font-size:80px;color:#7CE21A;text-align:center}
.fs{display:flex;gap:14px;margin-top:14px}.f{font-style:normal;width:84px;height:84px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:46px}
.f.W{background:#7CE21A;color:#0A0D0A}.f.D{background:#8a8f87;color:#0A0D0A}.f.L{background:#e04a3a;color:#fff}
.sum{display:flex;gap:18px}.sum>div{flex:1;text-align:center;background:rgba(21,26,20,.9);border-radius:16px;padding:16px 8px}.sum b{display:block;font-size:100px;line-height:1;color:#7CE21A}.sum span{font-size:30px;font-weight:700}
.h2h{margin-top:30px;display:flex;flex-direction:column;gap:14px}
.hr{display:flex;align-items:center;gap:20px;background:rgba(21,26,20,.88);border-radius:14px;padding:16px 26px;font-size:34px;font-weight:700}
.hr .dt{color:#7CE21A;width:90px}.hr .t{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hr .r{text-align:right}.hr b{font-size:52px;width:130px;text-align:center}
.sh{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}.sh span{font-size:34px;font-weight:700;color:#C9D1C4;text-align:center;flex:1}
.sr{display:flex;align-items:center;justify-content:space-between;background:rgba(21,26,20,.88);border-radius:14px;padding:12px 30px;margin-top:12px}
.sr span{font-size:38px;font-weight:700;color:#E6ECE1}.sr b{font-family:'Barlow Condensed';font-weight:800;font-size:58px;width:120px;text-align:center}.sr b.g{color:#7CE21A}
.pw{display:flex;align-items:center;gap:28px;background:rgba(21,26,20,.9);border-radius:18px;padding:30px;margin-top:40px}.pw>div:not(.crest){flex:1}.pn{font-weight:800;font-size:58px;line-height:1}
.pw b{font-size:110px;color:#7CE21A;text-align:center;line-height:1}.pw b small{display:block;font-size:28px;color:#C9D1C4}
.cmp{margin-top:30px}.cl{display:flex;justify-content:space-between;align-items:baseline;font-size:38px;font-weight:700}.cl b{font-family:'Barlow Condensed';font-size:54px;color:#7CE21A}.cl b:last-child{color:#fff}
.ct{position:relative;margin-top:8px;height:30px;border-radius:15px;background:rgba(255,255,255,.1);overflow:hidden}.ct i{position:absolute;top:0;bottom:0;left:0;background:#7CE21A;transform-origin:left}.ct i.aw{left:auto;right:0;background:#fff;transform-origin:right}
.pbar{margin-top:46px}.pbl{display:flex;justify-content:space-between;font-size:46px;font-weight:700}.pbl b{color:#7CE21A;font-size:66px;font-family:'Barlow Condensed'}.pbl b.w{color:#fff}
.pbt{margin-top:10px;height:44px;border-radius:22px;background:rgba(255,255,255,.12);overflow:hidden}.pbf{height:100%;background:#7CE21A;border-radius:22px;transform-origin:left}.pbf.w{background:#8a8f87}
.fav{margin-top:60px;text-align:center;font-weight:900;font-style:italic;font-size:70px}.fav span{color:#7CE21A}
.src{margin-top:30px;text-align:center;font-size:26px;color:#9aa394}
.ask2{text-align:center;margin-top:90px;font-weight:900;font-style:italic;font-size:130px;line-height:.9}.ask2 span{color:#7CE21A}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}
@keyframes grow{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
@keyframes growR{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}`;
  return { ...page(a, m.leagueName, `${m.home.name} vs ${m.away.name}`, body, css, t + 1.2), fps: 30 };
}
