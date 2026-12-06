// Two long player videos (60-75 s, long enough for TikTok's Creator Rewards), both built for comments and shares:
//  - "GUESS THE PLAYER": 3 rounds; a blurred photo gets sharper with every clue, a 3-second countdown, the answer.
//  - "WHO'S BETTER?": two stars compared on this season's real numbers (API-Football), category by category,
//    with a running score, the verdict, then "comment 1 or 2".
// Photos are free-licensed (Wikimedia Commons / Openverse) and credited on screen.
import type { Player, PlayerInfo, Team } from "../types";
import type { PlayerSeason } from "../sources/football";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";
import { scene } from "./roundups";

const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const at = (name: string, dur: number, t: number, fill = "both") => `animation:${name} ${dur}s ${t.toFixed(2)}s ${fill}`;
/** Visible only from t0 to t1 (no movement), for numbers that change in place. */
const win = (t0: number, t1: number) => `opacity:0;animation:show .01s ${t0.toFixed(2)}s forwards,hide .01s ${t1.toFixed(2)}s forwards`;
const lastName = (n: string) => n.replace(/^[A-Z]\.\s*/, "").split(" ").slice(-1)[0];
const credits = (a: Assets) => {
  const list = [...new Set((a.photos ?? []).filter(Boolean).map((p) => p!.credit))];
  return list.length ? `<div class="pcred">Photos: ${list.map(esc).join(" · ")}</div>` : "";
};
const SHARED_CSS = `
.scene{position:absolute;left:0;right:0;top:230px;bottom:170px}
.pcred{position:absolute;left:70px;right:70px;bottom:28px;font-size:17px;color:rgba(255,255,255,.55);z-index:6;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.foot .r{visibility:hidden}
.ph{position:absolute;overflow:hidden;background:#151A14}
.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 18%;filter:contrast(1.08) saturate(1.12)}
.ph:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,transparent 55%,rgba(10,13,10,.85))}
.big,.chal,.ws,.sc,.cn,.score,.cat,.wn,.hn{text-shadow:0 4px 22px rgba(0,0,0,.85)}
.big{font-family:'Barlow Condensed';font-weight:900;font-style:italic;line-height:.88;text-align:center}.big span{color:#7CE21A}
.sub{text-align:center;font-weight:700;font-size:40px;color:#C9D1C4}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}
@keyframes show{to{opacity:1}}@keyframes hide{to{opacity:0}}
@keyframes flash{0%{opacity:.9}100%{opacity:0}}
@keyframes slamIn{0%{transform:scale(2.4);opacity:0}60%{transform:scale(.94);opacity:1}100%{transform:none;opacity:1}}
@keyframes rise{0%{transform:translateY(70px);opacity:0}100%{transform:none;opacity:1}}
@keyframes fromL{0%{transform:translateX(-500px)}100%{transform:none}}
@keyframes fromR{0%{transform:translateX(500px)}100%{transform:none}}
@keyframes kb{0%{transform:scale(1.12)}100%{transform:scale(1)}}
@keyframes pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.06)}}`;

/** The picture post (1080x1350): the video's first scene, every animation at its end. */
function stillPage(a: Assets, t1: string, t2: string, html: string, css: string): VideoPage {
  return page({ ...a, photos: a.photos }, t1, t2, `<div class="scene">${html}</div>${credits(a)}`, `${SHARED_CSS}${css}
.pcred{top:1305px;bottom:auto}*{animation-delay:-60s!important;animation-play-state:paused!important}.foot{display:none}`, 1);
}

/** Lays the scenes out one after another (inner delays are relative to the scene start); returns html and end time. */
function timeline(scenes: { html: string; len: number; cls?: string }[], start = 0.7) {
  let t = start;
  const html = scenes.map((s, i) => {
    const t0 = t, t1 = t + s.len; t = t1;
    const anim = i === scenes.length - 1 ? `animation:sceneIn .5s ${t0.toFixed(2)}s both` : scene(t0, t1);
    const inner = s.html.replace(/(animation:\w+ [.\d]+s )([.\d]+)s/g, (_, pre, del) => `${pre}${(t0 + Number(del)).toFixed(2)}s`)
      .replace(/(,\w+ [.\d]+s )([.\d]+)s/g, (_, pre, del) => `${pre}${(t0 + Number(del)).toFixed(2)}s`);
    return `<div class="scene ${s.cls ?? ""}" style="${anim}">${inner}</div>`;
  }).join("");
  return { html, end: t };
}

// ---------------------------------------------------------------- GUESS THE PLAYER (3 rounds)

export interface QuizRound { player: Player; team: Team; leagueName: string; info: PlayerInfo }
/** reveal: how many rounds show their answer (FOOTVORA: 1; the others are answered in the comments). */
export interface QuizRoundsData { rounds: QuizRound[]; reveal?: number }

export function quizRoundsVideo(q: QuizRoundsData, a: Assets, still = false): VideoPage {
  const R = q.rounds.length;
  const photo = (i: number) => a.photos?.[i]?.src;
  const scenes: { html: string; len: number; cls?: string }[] = [];

  // Hook: the challenge.
  scenes.push({ len: 5, html: `<div class="big" style="font-size:170px;margin-top:70px;${at("slamIn", 0.6, 0.1)}">GUESS<br><span>THE PLAYER</span></div>
<div class="thumbs">${q.rounds.map((_, i) => `<div class="ph th" style="${at("rise", 0.5, 0.5 + i * 0.18)}">${photo(i) ? `<img src="${photo(i)}" style="filter:blur(26px) grayscale(.6) brightness(.6);transform:scale(1.3)">` : ""}<b class="c">?</b></div>`).join("")}</div>
<div class="chal c" style="${at("pulse", 0.9, 1.4, "infinite")}">ONLY REAL FANS GET <span>${R}/${R}</span></div>` });

  if (still) return stillPage(a, "QUIZ", "Guess the player", scenes[0].html, `.thumbs{display:flex;justify-content:center;gap:34px;margin-top:70px}
.th{position:relative;width:290px;height:380px;border-radius:26px;border:4px solid #7CE21A}.th b{position:absolute;inset:0;z-index:2;display:flex;align-items:center;justify-content:center;font-size:220px;color:#7CE21A;font-weight:900}
.chal{text-align:center;margin-top:60px;font-weight:900;font-style:italic;font-size:84px}.chal span{color:#7CE21A}`);
  const STEP = 2.6, C0 = 1.2;
  const shown = (i: number) => q.reveal === undefined || i < q.reveal;
  q.rounds.forEach((r, i) => {
    const info = r.info;
    const clues = [
      ["LEAGUE", r.leagueName],
      ["NATIONALITY", info.nationality],
      ["AGE · POSITION", [info.age ? `${info.age} years` : "", info.position].filter(Boolean).join(" · ")],
      ["THIS SEASON", `${info.goals ?? 0} goals · ${info.assists ?? 0} assists`],
    ].filter(([, v]) => v) as [string, string][];
    const cd = C0 + clues.length * STEP;      // countdown 3-2-1
    const reveal = cd + 3;
    const len = reveal + 4.4;
    const blurs = [44, 30, 18, 9];             // sharper with every clue
    const src = photo(i);
    const layers = src ? blurs.slice(0, clues.length).map((b, k) =>
      `<img src="${src}" style="filter:blur(${b}px) grayscale(${(0.8 - k * 0.2).toFixed(1)}) brightness(${(0.6 + k * 0.08).toFixed(2)});transform:scale(1.2);${k ? `opacity:0;${at("show", 0.5, C0 + k * STEP)}` : ""}">`).join("")
      + (shown(i) ? `<img src="${src}" style="opacity:0;${at("show", 0.3, reveal)}">` : "") : "";
    scenes.push({ len, html: `<div class="rnd"><span class="pill">ROUND ${i + 1}/${R}</span><div class="dots">${q.rounds.map((_, k) => `<i class="${k < i ? "d" : k === i ? "n" : ""}"></i>`).join("")}</div></div>
<div class="qframe" style="${at("pop", 0.5, 0.15)}"><div class="ph qph">${layers}</div><div class="qm c" style="${shown(i) ? at("hide", 0.01, reveal) : at("pulse", 0.9, reveal, "infinite")}">?</div>
${shown(i) ? `<div class="fl" style="opacity:0;${at("flash", 0.6, reveal, "forwards")}"></div>` : ""}</div>
<div class="cd c">${[3, 2, 1].map((n, k) => `<b style="opacity:0;${at("tick", 1, cd + k)}">${n}</b>`).join("")}<svg viewBox="0 0 200 200" style="opacity:0;${at("show", 0.01, cd)},hide .01s ${reveal.toFixed(2)}s forwards"><circle cx="100" cy="100" r="92" style="animation:drain 3s ${cd.toFixed(2)}s linear both"/></svg></div>
<div class="clues" style="${at("hide", 0.2, reveal)}">${clues.map(([k, v], n) => `<div class="clue" style="${at("rise", 0.45, C0 + n * STEP)}"><div class="k c">${k}</div><div class="v">${esc(v)}</div></div>`).join("")}</div>
${shown(i) ? `<div class="ans" style="opacity:0;${at("slamIn", 0.5, reveal + 0.1)}"><div class="lbl c">IT'S</div><div class="nm c">${up(r.player.name)}</div>
<div class="tm">${crest(a, r.team, "width:84px;height:84px")}<span>${esc(r.team.name)}</span></div></div>`
  : `<div class="ans" style="opacity:0;${at("slamIn", 0.5, reveal + 0.1)}"><div class="lbl c">WHO IS IT?</div><div class="nm c">COMMENT<br>YOUR ANSWER 👇</div></div>`}` });
  });

  // End: the score question.
  scenes.push({ len: 7, html: `<div class="big" style="font-size:130px;margin-top:40px;${at("slamIn", 0.6, 0.1)}">HOW MANY<br><span>DID YOU GET?</span></div>
<div class="row3">${q.rounds.map((r, i) => `<div style="${at("rise", 0.5, 0.5 + i * 0.2)}"><div class="ph th2">${photo(i) ? `<img src="${photo(i)}"${shown(i) ? "" : ` style="filter:blur(14px) grayscale(.5);transform:scale(1.2)"`}>` : ""}</div><div class="tn c">${shown(i) ? up(lastName(r.player.name)) : "?"}</div></div>`).join("")}</div>
<div class="sc c" style="${at("pop", 0.45, 1.3)}">COMMENT ${Array.from({ length: R + 1 }, (_, k) => `<span>${k}/${R}</span>`).join(" ")} 👇</div>
<div class="sub" style="margin-top:34px;${at("rise", 0.5, 1.8)}">A new quiz every day · Follow</div>` });

  const tl = timeline(scenes);
  const css = `${SHARED_CSS}
.thumbs{display:flex;justify-content:center;gap:34px;margin-top:90px}
.th{position:relative;width:290px;height:380px;border-radius:26px;border:4px solid #7CE21A}.th b{position:absolute;inset:0;z-index:2;display:flex;align-items:center;justify-content:center;font-size:220px;color:#7CE21A;font-weight:900}
.chal{text-align:center;margin-top:90px;font-weight:900;font-style:italic;font-size:84px}.chal span{color:#7CE21A}
.rnd{display:flex;align-items:center;justify-content:space-between;padding:0 70px}.rnd .pill{font-size:52px}
.dots{display:flex;gap:16px}.dots i{width:30px;height:30px;border-radius:50%;border:4px solid #7CE21A}.dots i.d{background:#7CE21A}.dots i.n{background:#7CE21A;box-shadow:0 0 0 8px rgba(124,226,26,.3)}
.qframe{position:absolute;left:130px;right:130px;top:110px;height:960px;border-radius:34px;border:6px solid #7CE21A;overflow:hidden;box-shadow:0 0 80px rgba(124,226,26,.35)}
.qph{inset:0}.qph:after{background:linear-gradient(180deg,transparent 70%,rgba(10,13,10,.6))}
.qm{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:460px;color:#7CE21A;text-shadow:0 0 60px rgba(0,0,0,.7);z-index:3}
.fl{position:absolute;inset:0;background:#fff;z-index:4}
.cd{position:absolute;right:90px;top:800px;width:220px;height:220px;z-index:5}
.cd b{position:absolute;inset:0;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-size:170px;font-weight:900;display:flex;align-items:center;justify-content:center}
.cd svg{position:absolute;inset:-14px;width:248px;height:248px;transform:rotate(-90deg)}.cd circle{fill:none;stroke:#fff;stroke-width:10;stroke-dasharray:578;stroke-linecap:round}
.clues{position:absolute;left:70px;right:70px;top:1110px;display:grid;grid-template-columns:1fr 1fr;gap:20px}
.clue{background:rgba(21,26,20,.92);border-left:10px solid #7CE21A;border-radius:16px;padding:16px 24px;min-height:150px}
.clue .k{font-weight:800;font-size:30px;letter-spacing:3px;color:#7CE21A}.clue .v{font-weight:700;font-size:44px;line-height:1.08;margin-top:6px}
.ans{position:absolute;left:70px;right:70px;top:1110px;text-align:center}
.ans .lbl{font-weight:800;font-size:56px;letter-spacing:6px;color:#7CE21A}.ans .nm{font-weight:900;font-style:italic;font-size:128px;line-height:.92;margin-top:6px}
.ans .tm{display:flex;align-items:center;justify-content:center;gap:22px;margin-top:30px;font-weight:700;font-size:48px}
.row3{display:flex;justify-content:center;gap:30px;margin-top:80px}.th2{position:relative;width:290px;height:370px;border-radius:24px;border:4px solid #7CE21A}
.row3 .tn{text-align:center;font-weight:800;font-size:44px;margin-top:12px}
.sc{text-align:center;margin-top:70px;font-weight:900;font-size:66px}.sc span{color:#7CE21A;margin:0 6px}
@keyframes tick{0%{opacity:0;transform:scale(1.7)}15%{opacity:1;transform:scale(1)}85%{opacity:1}100%{opacity:0;transform:scale(.8)}}
@keyframes drain{0%{stroke-dashoffset:0}100%{stroke-dashoffset:578}}`;
  return { ...page(a, "QUIZ", "Guess the player", tl.html + credits(a), css, tl.end + 0.8), fps: 30 };
}

// ---------------------------------------------------------------- WHO'S BETTER? (comparison)

export interface CompareData { a: PlayerSeason; b: PlayerSeason }

interface Cat { label: string; a: number; b: number; dec?: number; note?: string }

export function compareCategories(d: CompareData): Cat[] {
  const p90 = (s: PlayerSeason) => (s.minutes >= 90 ? ((s.goals + s.assists) / s.minutes) * 90 : 0);
  const cats: Cat[] = [
    { label: "GOALS", a: d.a.goals, b: d.b.goals },
    { label: "ASSISTS", a: d.a.assists, b: d.b.assists },
    { label: "GOALS + ASSISTS", a: d.a.goals + d.a.assists, b: d.b.goals + d.b.assists, note: "per 90 minutes", dec: 2 },
    { label: "SHOTS ON TARGET", a: d.a.shotsOn, b: d.b.shotsOn },
    { label: "KEY PASSES", a: d.a.keyPasses, b: d.b.keyPasses },
    { label: "DRIBBLES", a: d.a.dribbles, b: d.b.dribbles, note: "completed" },
    { label: "DUELS WON", a: d.a.duelsWon, b: d.b.duelsWon },
    { label: "AVERAGE RATING", a: d.a.rating ?? 0, b: d.b.rating ?? 0, dec: 2 },
  ];
  cats[2].a = Math.round(p90(d.a) * 100) / 100; cats[2].b = Math.round(p90(d.b) * 100) / 100;
  return cats.filter((c) => c.a > 0 || c.b > 0);
}

export function compareVideo(d: CompareData, a: Assets, still = false): VideoPage {
  const A = d.a, B = d.b;
  const pa = a.photos?.[0]?.src, pb = a.photos?.[1]?.src;
  const img = (s?: string, style = "") => (s ? `<img src="${s}" style="${style}">` : "");
  const scenes: { html: string; len: number; cls?: string }[] = [];

  // 1. Hook: the two of them, face to face.
  scenes.push({ len: 6, html: `<div class="big" style="font-size:120px;${at("slamIn", 0.6, 0.1)}">WHO'S <span>BETTER?</span></div>
<div class="sub" style="margin-top:10px">This season · club competitions</div>
<div class="duo"><div class="ph hl" style="${at("fromL", 0.6, 0.3)}">${img(pa, "animation:kb 6s 0s linear both")}</div><div class="ph hr" style="${at("fromR", 0.6, 0.3)}">${img(pb, "animation:kb 6s 0s linear both")}</div>
<div class="vsb c" style="${at("slamIn", 0.5, 0.9)}">VS</div>
<div class="hn l c" style="${at("rise", 0.5, 1.1)}">${up(lastName(A.player.name))}</div><div class="hn r c" style="${at("rise", 0.5, 1.25)}">${up(lastName(B.player.name))}</div></div>` });

  if (still) return stillPage(a, "WHO'S BETTER?", `${A.player.name} vs ${B.player.name}`, scenes[0].html, `.duo{position:relative;height:820px;margin-top:30px}
.duo .ph{position:absolute;top:0;bottom:0;width:640px}.hl{left:0;clip-path:polygon(0 0,100% 0,72% 100%,0 100%)}.hr{right:0;clip-path:polygon(28% 0,100% 0,100% 100%,0 100%)}
.vsb{position:absolute;left:50%;top:44%;width:200px;height:200px;margin:-100px 0 0 -100px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-style:italic;font-size:110px;display:flex;align-items:center;justify-content:center;z-index:3}
.hn{position:absolute;bottom:30px;font-weight:900;font-style:italic;font-size:84px;line-height:1;z-index:3;text-shadow:0 6px 24px #000}.hn.l{left:60px}.hn.r{right:60px}`);
  // 2. Profiles.
  const prow = (k: string, x: unknown, y: unknown, n: number) => `<div class="pr" style="${at("rise", 0.4, 0.6 + n * 0.18)}"><b>${esc(x ?? "-")}</b><span class="c">${k}</span><b>${esc(y ?? "-")}</b></div>`;
  scenes.push({ len: 8.5, html: `<div class="big" style="font-size:96px">THE <span>PROFILES</span></div>
<div class="pf"><div style="${at("rise", 0.5, 0.2)}"><div class="ph cir">${img(pa)}</div><div class="pn c">${up(A.player.name)}</div><div class="pc">${crest(a, A.team, "width:64px;height:64px")}<span>${esc(A.team.name)}</span></div></div>
<div style="${at("rise", 0.5, 0.35)}"><div class="ph cir">${img(pb)}</div><div class="pn c">${up(B.player.name)}</div><div class="pc">${crest(a, B.team, "width:64px;height:64px")}<span>${esc(B.team.name)}</span></div></div></div>
${prow("AGE", A.age, B.age, 0)}${prow("NATION", A.nationality, B.nationality, 1)}${prow("POSITION", A.position, B.position, 2)}${prow("GAMES", A.apps, B.apps, 3)}${prow("MINUTES", A.minutes.toLocaleString("en-US"), B.minutes.toLocaleString("en-US"), 4)}` });

  // 3. Category by category, with a running score at the top.
  const cats = compareCategories(d);
  const CL = 5;
  let sa = 0, sb = 0;
  const scoreAt: { t: number; a: number; b: number }[] = [{ t: 0, a: 0, b: 0 }];
  const catScenes = cats.map((c, i) => {
    const max = Math.max(c.a, c.b) || 1;
    const wa = c.a > c.b, wb = c.b > c.a;
    const fmt = (v: number) => (c.dec ? v.toFixed(c.dec) : String(v));
    const num = (v: number, win: boolean, side: string) => c.dec
      ? `<b class="cn ${side} ${win ? "w" : ""}" style="${at("slamIn", 0.5, 0.9)}">${fmt(v)}</b>`
      : `<b class="cn ${side} ${win ? "w" : ""} cnt" style="--to:${v};animation:count 1.3s .8s cubic-bezier(.2,.8,.3,1) both"></b>`;
    if (wa) sa++; if (wb) sb++;
    scoreAt.push({ t: i * CL + 2.4, a: sa, b: sb });
    return { len: CL, html: `<div class="cat c" style="${at("slamIn", 0.5, 0.15)}">${c.label}</div>${c.note ? `<div class="sub" style="margin-top:4px">${c.note}</div>` : ""}
<div class="cmp2">${num(c.a, wa, "l")}${num(c.b, wb, "r")}</div>
<div class="bars"><div class="bl"><i style="width:${(c.a / max) * 100}%;animation:grow .9s .9s both" class="${wa ? "w" : ""}"></i></div><div class="br"><i style="width:${(c.b / max) * 100}%;animation:growR .9s .9s both" class="${wb ? "w" : ""}"></i></div></div>
${wa || wb ? `<div class="plus c ${wa ? "l" : "r"}" style="opacity:0;${at("plusUp", 0.9, 2.3)}">+1</div>` : `<div class="even c" style="${at("pop", 0.4, 2.3)}">EVEN</div>`}` };
  });
  const catStart = 0.7 + 6 + 8.5;
  const catLen = cats.length * CL;
  // The score strip stays on screen over all categories (outside the scenes, so it does not slide).
  const strip = `<div class="strip" style="opacity:0;animation:show .3s ${catStart.toFixed(2)}s forwards,hide .3s ${(catStart + catLen - 0.3).toFixed(2)}s forwards">
<div class="ph sm">${img(pa)}</div><div class="sn c">${up(lastName(A.player.name))}</div>
<div class="score c">${scoreAt.map((s, k) => { const t0 = catStart + s.t, t1 = k + 1 < scoreAt.length ? catStart + scoreAt[k + 1].t : catStart + catLen + 9; return `<span style="${win(t0, t1)}${k ? `;animation:show .01s ${t0.toFixed(2)}s forwards,hide .01s ${t1.toFixed(2)}s forwards,bump .4s ${t0.toFixed(2)}s both` : ""}">${s.a}<i>-</i>${s.b}</span>`; }).join("")}</div>
<div class="sn c r">${up(lastName(B.player.name))}</div><div class="ph sm">${img(pb)}</div></div>`;
  scenes.push(...catScenes.map((s) => ({ ...s, cls: "low" })));

  // 4. Verdict.
  const winner = sa > sb ? A : sb > sa ? B : null;
  const wp = sa > sb ? pa : pb;
  scenes.push({ len: 8, html: winner
    ? `<div class="big" style="font-size:96px;${at("slamIn", 0.5, 0.1)}">THE NUMBERS <span>SAY</span></div>
<div class="ph win" style="${at("pop", 0.6, 0.6)}">${img(wp, "animation:kb 8s 0s linear both")}</div>
<div class="wn c" style="${at("slamIn", 0.5, 1.3)}">${up(winner.player.name)}</div>
<div class="ws c" style="${at("rise", 0.5, 1.7)}">WINS <span>${Math.max(sa, sb)} - ${Math.min(sa, sb)}</span></div>`
    : `<div class="big" style="font-size:120px;margin-top:200px;${at("slamIn", 0.5, 0.1)}">TOO CLOSE<br><span>TO CALL</span></div><div class="ws c" style="${at("rise", 0.5, 0.8)}"><span>${sa} - ${sb}</span></div>` });

  // 5. The question.
  scenes.push({ len: 7, html: `<div class="big" style="font-size:118px;${at("slamIn", 0.6, 0.1)}">WHO'S <span>YOUR PICK?</span></div>
<div class="pick"><div style="${at("rise", 0.5, 0.4)}"><div class="ph pk">${img(pa)}<b class="c">1</b></div><div class="pn c">${up(lastName(A.player.name))}</div></div>
<div style="${at("rise", 0.5, 0.55)}"><div class="ph pk">${img(pb)}<b class="c">2</b></div><div class="pn c">${up(lastName(B.player.name))}</div></div></div>
<div class="sc c" style="${at("pulse", 1, 1.2, "infinite")}">COMMENT <span>1</span> OR <span>2</span> 👇</div>
<div class="sub" style="margin-top:22px">Follow for a new duel every day</div>` });

  const tl = timeline(scenes);
  const css = `${SHARED_CSS}
@property --n{syntax:'<integer>';inherits:false;initial-value:0}
.cnt{counter-reset:n var(--n)}.cnt:after{content:counter(n)}
@keyframes count{from{--n:0}to{--n:var(--to)}}
.duo{position:relative;height:1220px;margin-top:40px}
.duo .ph{position:absolute;top:0;bottom:0;width:640px}
.hl{left:0;clip-path:polygon(0 0,100% 0,72% 100%,0 100%)}.hr{right:0;clip-path:polygon(28% 0,100% 0,100% 100%,0 100%)}
.duo:after{content:"";position:absolute;left:50%;top:0;bottom:0;width:12px;margin-left:-6px;background:#7CE21A;transform:skewX(-14deg);box-shadow:0 0 40px #7CE21A}
.vsb{position:absolute;left:50%;top:44%;width:230px;height:230px;margin:-115px 0 0 -115px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-style:italic;font-size:130px;display:flex;align-items:center;justify-content:center;z-index:3;box-shadow:0 0 0 14px rgba(10,13,10,.8),0 0 80px #7CE21A}
.hn{position:absolute;bottom:40px;font-weight:900;font-style:italic;font-size:92px;line-height:1;z-index:3;text-shadow:0 6px 24px #000}.hn.l{left:60px}.hn.r{right:60px}
.pf{display:flex;justify-content:space-around;margin-top:40px;text-align:center}.pf>div{width:46%}
.cir{position:relative;width:380px;height:380px;border-radius:50%;margin:0 auto;border:6px solid #7CE21A;box-shadow:0 0 50px rgba(124,226,26,.4)}.cir:after{display:none}
.pn{font-weight:900;font-size:56px;line-height:1;margin-top:20px}
.pc{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:14px;font-weight:700;font-size:32px;color:#E6ECE1}
.pr{display:flex;align-items:center;justify-content:space-between;margin:18px 70px 0;background:rgba(21,26,20,.9);border-radius:14px;padding:18px 30px}
.pr b{font-weight:800;font-size:42px;width:40%}.pr b:last-child{text-align:right}.pr span{font-weight:800;font-size:30px;letter-spacing:3px;color:#7CE21A}
.strip{position:absolute;left:60px;right:60px;top:240px;height:180px;display:flex;align-items:center;gap:18px;background:rgba(21,26,20,.94);border:3px solid rgba(124,226,26,.6);border-radius:30px;padding:0 20px;z-index:8}
.sm{position:relative;width:130px;height:130px;border-radius:50%;flex:none;border:4px solid #7CE21A}.sm:after{display:none}
.sn{font-weight:800;font-size:40px;width:220px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sn.r{text-align:right}
.score{position:relative;flex:1;height:130px}.score span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:120px;color:#7CE21A}.score i{font-style:normal;color:#fff;margin:0 14px}
.scene.low{top:470px}
.cat{text-align:center;font-weight:900;font-style:italic;font-size:130px;line-height:1;margin-top:110px}
.cmp2{display:flex;justify-content:space-between;padding:0 90px;margin-top:110px}
.cn{font-family:'Barlow Condensed';font-weight:900;font-size:290px;line-height:1;color:#fff;width:45%}.cn.r{text-align:right}.cn.w{color:#7CE21A;text-shadow:0 0 50px rgba(124,226,26,.6)}
.bars{display:flex;gap:16px;padding:0 70px;margin-top:60px}.bars>div{flex:1;height:60px;border-radius:30px;background:rgba(255,255,255,.1);overflow:hidden;display:flex}
.bl{justify-content:flex-end}.bars i{display:block;height:100%;background:#8a8f87;border-radius:23px}.bars i.w{background:#7CE21A}
.bl i{transform-origin:right}.br i{transform-origin:left}
.plus{position:absolute;top:830px;font-weight:900;font-size:110px;color:#7CE21A}.plus.l{left:120px}.plus.r{right:120px}
.even{text-align:center;margin-top:60px;font-weight:900;font-size:80px;color:#C9D1C4}
.win{position:relative;width:700px;height:900px;margin:40px auto 0;border-radius:36px;border:6px solid #7CE21A;box-shadow:0 0 100px rgba(124,226,26,.5)}
.wn{text-align:center;font-weight:900;font-style:italic;font-size:110px;line-height:.95;margin-top:30px}
.ws{text-align:center;font-weight:900;font-size:90px;margin-top:10px}.ws span{color:#7CE21A}
.pick{display:flex;justify-content:center;gap:40px;margin-top:60px;text-align:center}
.pk{position:relative;width:450px;height:720px;border-radius:30px;border:5px solid #7CE21A}
.pk b{position:absolute;right:20px;top:16px;z-index:2;width:120px;height:120px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:96px;display:flex;align-items:center;justify-content:center}
.sc{text-align:center;margin-top:60px;font-weight:900;font-size:80px}.sc span{color:#7CE21A}
@keyframes bump{0%{transform:scale(1.6)}100%{transform:none}}
@keyframes grow{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}@keyframes growR{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
@keyframes plusUp{0%{opacity:0;transform:translateY(40px) scale(.6)}30%{opacity:1;transform:none}80%{opacity:1}100%{opacity:0;transform:translateY(-120px)}}`;
  return { ...page(a, "WHO'S BETTER?", `${A.player.name} vs ${B.player.name}`, tl.html + strip + credits(a), css, tl.end + 0.8), fps: 30 };
}

// ---------------------------------------------------------------- TOPIC OF THE DAY (FOOTVORA, ~65 s)

/** One club or player story explained in 4-6 points, ending with a question for the comments. */
export interface TopicData { title: string; subject?: Team; points: { head: string; text: string; stat?: string }[]; question: string; options?: string[] }

export function topicVideo(d: TopicData, a: Assets, still = false): VideoPage {
  const pts = d.points.slice(0, 6);
  const words = up(d.title).split(/\s+/);
  const size = d.title.length > 46 ? 116 : d.title.length > 30 ? 134 : 156;
  const hook = `${d.subject ? `<div class="tc" style="${at("pop", 0.5, 0.2)}">${crest(a, d.subject, "width:280px;height:280px;border-width:6px")}</div>` : ""}
<div class="big tt" style="font-size:${size}px">${words.map((w, i) => `<span style="display:inline-block;color:${i === words.length - 1 ? "#7CE21A" : "#fff"};${at("slamIn", 0.45, 0.6 + i * 0.12)}">${w}</span>`).join(" ")}</div>
<div class="sub tsub" style="${at("rise", 0.5, 1.4 + words.length * 0.12)}">${pts.length} REASONS · WATCH TO THE END</div>`;
  const css = `${SHARED_CSS}
.tc{position:absolute;left:0;right:0;top:90px;display:flex;justify-content:center}.tc .crest{box-shadow:0 0 80px rgba(124,226,26,.45)}
.tt{position:absolute;left:60px;right:60px;top:470px}.tsub{position:absolute;left:0;right:0;top:1060px;font-size:46px;color:#7CE21A;font-weight:900;letter-spacing:4px}
.pn{position:absolute;left:70px;top:60px;display:flex;align-items:center;gap:24px}.pn b{width:130px;height:130px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:96px;display:flex;align-items:center;justify-content:center}
.pn span{font-weight:800;font-size:40px;letter-spacing:4px;color:#C9D1C4}
.pst{position:absolute;left:60px;right:60px;top:300px;text-align:center;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:250px;line-height:1;color:#7CE21A;text-shadow:0 8px 40px rgba(0,0,0,.8)}
.ph2{position:absolute;left:70px;right:70px;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:104px;line-height:.95;text-shadow:0 4px 22px rgba(0,0,0,.85)}
.ptx{position:absolute;left:70px;right:70px;font-weight:700;font-size:52px;line-height:1.18;background:rgba(10,13,10,.78);border-left:12px solid #7CE21A;border-radius:18px;padding:26px 32px}
.bar{position:absolute;left:70px;right:70px;bottom:20px;height:12px;border-radius:6px;background:rgba(255,255,255,.15);overflow:hidden}.bar i{display:block;height:100%;background:#7CE21A;transform-origin:left}
.tq{position:absolute;left:60px;right:60px;top:120px}
.to{position:absolute;left:70px;right:70px;top:760px;display:grid;grid-template-columns:1fr 1fr;gap:22px}
.tx{display:flex;align-items:center;gap:18px;background:rgba(21,26,20,.92);border:3px solid rgba(124,226,26,.55);border-radius:18px;padding:20px 24px}
.tx b{flex:none;width:76px;height:76px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:50px;display:flex;align-items:center;justify-content:center}.tx span{font-weight:800;font-size:44px;line-height:1.05}
.ta{position:absolute;left:0;right:0;top:1180px;text-align:center;font-weight:900;font-size:80px;color:#7CE21A;text-shadow:0 4px 20px rgba(0,0,0,.8)}
@keyframes pop{0%{transform:scale(.3);opacity:0}70%{transform:scale(1.08);opacity:1}100%{transform:none;opacity:1}}
@keyframes grow{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}`;
  if (still) return stillPage(a, "TOPIC", d.subject?.name ?? "", hook, css.replace(SHARED_CSS, ""));
  const per = Math.max(9, Math.min(12, 52 / Math.max(1, pts.length))); // always over 1 minute (FOOTVORA rule)
  const scenes: { html: string; len: number }[] = [{ len: 5.2, html: hook }];
  pts.forEach((p, i) => {
    const hasStat = Boolean(p.stat);
    const headTop = hasStat ? 600 : 330, textTop = hasStat ? 880 : 640;
    scenes.push({ len: per, html: `<div class="pn" style="${at("fromL", 0.5, 0.1)}"><b>${i + 1}</b><span>OF ${pts.length}</span></div>
${hasStat ? `<div class="pst" style="${at("slamIn", 0.6, 0.4)}">${esc(p.stat!)}</div>` : ""}
<div class="ph2" style="top:${headTop}px;${at("rise", 0.5, hasStat ? 1.1 : 0.5)}">${up(p.head)}</div>
<div class="ptx" style="top:${textTop}px;${at("rise", 0.5, hasStat ? 1.8 : 1.2)}">${esc(p.text)}</div>
<div class="bar"><i style="animation:grow ${per.toFixed(2)}s 0.00s linear both"></i></div>` });
  });
  const opts = (d.options ?? []).slice(0, 4);
  scenes.push({ len: 10, html: `<div class="big tq" style="font-size:${d.question.length > 50 ? 104 : 124}px;${at("slamIn", 0.6, 0.2)}">${up(d.question)}</div>
${opts.length ? `<div class="to">${opts.map((o, i) => `<div class="tx" style="${at("fromR", 0.45, 1.0 + i * 0.3)}"><b class="c">${"ABCD"[i]}</b><span>${esc(o)}</span></div>`).join("")}</div>` : ""}
<div class="ta" style="${at("pulse", 1, 2.4, "infinite")}">COMMENT YOUR ANSWER 👇</div>` });
  const tl = timeline(scenes);
  return { ...page(a, "TOPIC OF THE DAY", d.subject?.name ?? "", tl.html + credits(a), css, tl.end + 0.8), fps: 30 };
}
