// "WHO AM I?" quiz video (~22 s): silhouette and clues, a 5-second countdown, then the answer.
// People watch to the end for the answer and reply in the comments, which both help reach on TikTok/Reels.
import type { Player, PlayerInfo, Team } from "../types";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";

const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;

export interface QuizData { leagueName: string; player: Player; team: Team; info: PlayerInfo }

/** still = picture for the image post: clues only, never the answer. */
export function quizVideo(q: QuizData, a: Assets, still = false): VideoPage {
  const i = q.info;
  const clues = [
    ["NATIONALITY", i.nationality],
    ["AGE · POSITION", [i.age, i.position].filter(Boolean).join(" · ")],
    ["LEAGUE", q.leagueName],
    ["THIS SEASON", `${i.goals ?? 0} goals · ${i.assists ?? 0} assists · ${i.apps ?? "?"} games`],
  ].filter(([, v]) => v);
  const CLUE0 = 2.4, STEP = 2.3;
  const cd0 = CLUE0 + clues.length * STEP + 0.6; // countdown 5..1
  const reveal = cd0 + 5;
  const total = reveal + 5;
  const silhouette = a.photo
    ? `<div class="ph"><img class="sil" src="${a.photo}" alt="">${still ? "" : `<img class="real" src="${a.photo}" alt="">`}</div>`
    : `<div class="ph"></div>`;
  const body = `<div class="title" style="font-size:170px">WHO<br><span>AM I?</span></div>
${silhouette}
<div class="clues">${clues.map(([k, v], n) => `<div class="clue inR" style="${d(CLUE0 + n * STEP)}"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join("")}</div>
${still ? `<div class="ask c">COMMENT YOUR ANSWER 👇</div>` : `
<div class="cd">${[5, 4, 3, 2, 1].map((n, k) => `<div class="n c" style="animation:tick 1s ${(cd0 + k).toFixed(2)}s both">${n}</div>`).join("")}</div>
<div class="ask c" style="animation:fadeUp .4s ${cd0.toFixed(2)}s both,gone .3s ${reveal.toFixed(2)}s forwards">COMMENT YOUR ANSWER 👇</div>
<div class="ans" style="${d(reveal + 0.3)}"><div class="lbl c">IT'S</div><div class="nm c">${up(q.player.name)}</div><div class="tm">${crest(a, q.team, "width:76px;height:76px")}<span>${esc(q.team.name)}</span></div></div>`}`;
  const css = `
.ph{position:absolute;z-index:3;right:60px;top:300px;width:460px;height:560px;border-radius:26px;overflow:hidden;border:4px solid #7CE21A;background:#151A14;animation:pop .6s 1.2s both}
.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.sil{filter:blur(34px) grayscale(1) brightness(.55);transform:scale(1.25)}
.ph:after{content:"?";position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:900;font-size:300px;color:#7CE21A;text-shadow:0 0 40px rgba(0,0,0,.6)${still ? "" : `;animation:gone .3s ${reveal.toFixed(2)}s forwards`}}
.real{opacity:0;z-index:2;animation:unveil .8s ${reveal.toFixed(2)}s both}
.q{display:flex;align-items:center;justify-content:center;font-size:400px;font-weight:900;color:#7CE21A}
.clues{position:absolute;left:70px;right:70px;top:920px;display:flex;flex-direction:column;gap:22px}
.clue{background:rgba(21,26,20,.88);border-left:10px solid #7CE21A;border-radius:14px;padding:18px 28px}
.clue .k{font-family:'Barlow Condensed';font-weight:800;font-size:32px;letter-spacing:3px;color:#7CE21A}.clue .v{font-weight:700;font-size:48px;line-height:1.1}
.cd{position:absolute;left:70px;top:620px;width:300px;height:300px}
.cd .n{position:absolute;inset:0;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:220px;display:flex;align-items:center;justify-content:center;opacity:0}
.ask{position:absolute;left:70px;right:70px;bottom:190px;text-align:center;font-weight:800;font-size:64px;color:#7CE21A${still ? "" : ";opacity:0"}}
.ans{position:absolute;left:0;right:0;top:880px;bottom:160px;background:#0A0D0A;padding:60px 70px;z-index:4;animation:fadeUp .5s both}
.ans .lbl{font-weight:800;font-size:60px;color:#7CE21A;letter-spacing:4px}.ans .nm{font-weight:900;font-style:italic;font-size:130px;line-height:.92;margin-top:10px}
.ans .tm{display:flex;align-items:center;gap:20px;margin-top:34px;font-weight:700;font-size:48px}
@keyframes tick{0%{opacity:0;transform:scale(1.6)}15%{opacity:1;transform:scale(1)}85%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(.8)}}
@keyframes unveil{0%{opacity:0;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes gone{0%{opacity:1}100%{opacity:0}}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.ph{top:250px;width:400px;height:480px}
.clues{top:780px;display:grid;grid-template-columns:1fr 1fr;gap:16px}.clue{padding:14px 22px}.clue .v{font-size:40px}
.ask{bottom:200px;font-size:58px}` : ""}`;
  return { ...page(a, "QUIZ", q.leagueName, body, css, total), fps: 30 };
}
