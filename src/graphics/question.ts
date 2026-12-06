// "Fan question" (~10 s): one debate question about a club, with 4 possible answers, made for comments
// ("What's gone wrong at Man United this season?"). The club crest and a free-licensed club photo; no match footage.
import type { Team } from "../types";
import type { Assets } from "./templates";
import { crest, esc, page, type VideoPage } from "./videos";

export interface QuestionData { question: string; club?: Team; options?: string[]; label?: string }

const d = (s: number) => `animation-delay:${s.toFixed(2)}s`;

export function questionVideo(q: QuestionData, a: Assets): VideoPage {
  const words = q.question.toUpperCase().split(/\s+/);
  const len = q.question.length;
  const size = len > 70 ? 92 : len > 50 ? 106 : 124;
  const opts = (q.options ?? []).slice(0, 4);
  const T0 = 1.0 + words.length * 0.09 + 0.4; // options start after the question is in
  const body = `${q.club ? `<div class="qc pop" style="${d(0.5)}">${crest(a, q.club, "width:300px;height:300px;border-width:6px")}</div>` : ""}
<div class="qq c" style="font-size:${size}px">${words.map((w, i) => `<span class="in" style="${d(0.9 + i * 0.09)}">${esc(w)}</span>`).join(" ")}</div>
${opts.length ? `<div class="qo">${opts.map((o, i) => `<div class="qx inR" style="${d(T0 + i * 0.35)}"><b class="c">${"ABCD"[i]}</b><span>${esc(o)}</span></div>`).join("")}</div>` : ""}
<div class="qa c" style="animation:fadeUp .5s ${(T0 + opts.length * 0.35 + 0.3).toFixed(2)}s both,qpulse 1s ${(T0 + opts.length * 0.35 + 0.9).toFixed(2)}s infinite">COMMENT YOUR ANSWER 👇</div>`;
  const css = `
.qc{position:absolute;left:0;right:0;top:300px;display:flex;justify-content:center}
.qc .crest{box-shadow:0 0 80px rgba(124,226,26,.45)}
.qq{position:absolute;left:70px;right:70px;top:670px;font-weight:900;font-style:italic;line-height:.95;text-align:center;text-shadow:0 6px 26px rgba(0,0,0,.85)}.qq span{display:inline-block}
.qo{position:absolute;left:70px;right:70px;top:1220px;display:grid;grid-template-columns:1fr 1fr;gap:20px}
.qx{display:flex;align-items:center;gap:18px;background:rgba(21,26,20,.92);border:3px solid rgba(124,226,26,.55);border-radius:18px;padding:18px 22px}
.qx b{flex:none;width:70px;height:70px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:46px;display:flex;align-items:center;justify-content:center}
.qx span{font-weight:800;font-size:40px;line-height:1.05}
.qa{position:absolute;left:70px;right:70px;top:1580px;text-align:center;font-weight:900;font-size:72px;color:#7CE21A;text-shadow:0 4px 20px rgba(0,0,0,.8)}
@keyframes qpulse{0%,100%{transform:scale(1)}50%{transform:scale(1.06)}}`;
  return { ...page(a, q.label ?? "FAN QUESTION", q.club?.name ?? "", body, css, 10), fps: 30 };
}
