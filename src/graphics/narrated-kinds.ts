// The three Yalla 90 long videos as narrated videos (see narrated.ts): results roundup, news roundup, player comparison.
// The script is written by AI from the facts we have (scores, goals, minutes, match numbers, news summaries, season
// numbers) and checked; when the AI fails, plain template lines from the same facts are used. Never invented facts.
import type { Env } from "../env";
import type { Match, MatchEvent } from "../types";
import type { MatchStats, PlayerSeason } from "../sources/football";
import { openaiFirstJson } from "../ai/gemini";
import { knownName, teamCode } from "./breakdown";
import { badge, type Narrated, type NScene } from "./narrated";

const esc = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
const up = (s: unknown) => esc(String(s ?? "").toUpperCase());
const words = (s: string) => s.trim().split(/\s+/).filter(Boolean).length;
const okLine = (s: unknown, max = 24): s is string => typeof s === "string" && s.trim().length > 3 && words(s) <= max;
const NUM = ["nil", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
const say = (n: number) => NUM[n] ?? String(n);
export const ord = (n: number) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th"}`;
const GREEN = "#7CE21A";
const CLOSE = "Comment A or B, and follow Yalla Ninety for more.";

// ------------------------------------------------------------------ results roundup

export interface NarratedMatch { match: Match; goals: MatchEvent[]; stats?: MatchStats | null }
type Crests = Record<string, string | undefined>;

/** What the goals tell, worked out from the data (the AI gets these, so its analysis is based on facts). */
export function matchFacts(x: NarratedMatch) {
  const m = x.match;
  const goals = x.goals.filter((g) => g.type !== "red_card").sort((a, b) => a.minute - b.minute);
  const reds = x.goals.filter((g) => g.type === "red_card");
  let h = 0, a = 0, homeTrailed = false, awayTrailed = false;
  const flow = goals.map((g) => { g.team === "home" ? h++ : a++; if (h < a) homeTrailed = true; if (a < h) awayTrailed = true; return { ...g, h, a }; });
  const winner = m.homeGoals > m.awayGoals ? "home" : m.awayGoals > m.homeGoals ? "away" : null;
  const notes: string[] = [];
  if (winner === "home" && homeTrailed) notes.push(`${m.home.name} came from behind to win`);
  if (winner === "away" && awayTrailed) notes.push(`${m.away.name} came from behind to win`);
  if (winner) {
    // The goal that decided it: the last time the winner went ahead from level.
    const dec = [...flow].reverse().find((g) => g.team === winner && Math.abs(g.h - g.a) === 1 && (winner === "home" ? g.h > g.a : g.a > g.h));
    if (dec && dec.minute >= 80) notes.push(`late winner in the ${ord(dec.minute)} minute by ${dec.player?.name}`);
  } else if (flow.length && flow[flow.length - 1].minute >= 85) notes.push(`late equaliser in the ${ord(flow[flow.length - 1].minute)} minute`);
  if (m.awayGoals > m.homeGoals) notes.push("away win");
  if (winner && (winner === "home" ? m.awayGoals : m.homeGoals) === 0) notes.push(`clean sheet for ${(winner === "home" ? m.home : m.away).name}`);
  const byPlayer = new Map<string, number>();
  for (const g of goals) if (g.type !== "own_goal" && g.player?.name) byPlayer.set(g.player.name, (byPlayer.get(g.player.name) ?? 0) + 1);
  for (const [p, n] of byPlayer) if (n >= 2) notes.push(`${n === 2 ? "two goals" : n === 3 ? "hat-trick" : `${n} goals`} for ${p}`);
  for (const r of reds) notes.push(`red card for ${r.player?.name} (${r.team === "home" ? m.home.name : m.away.name}) in the ${ord(r.minute)} minute`);
  if (goals.some((g) => g.type === "penalty")) notes.push(`${goals.filter((g) => g.type === "penalty").length} penalty goal(s)`);
  const s = x.stats;
  if (s) {
    if (s.possession.every(Number.isFinite)) notes.push(`possession ${m.home.name} ${s.possession[0]}%, ${m.away.name} ${s.possession[1]}%`);
    notes.push(`shots ${s.shots[0]} vs ${s.shots[1]}, on target ${s.onTarget[0]} vs ${s.onTarget[1]}`);
    if (s.xg) notes.push(`expected goals ${s.xg[0]} vs ${s.xg[1]}`);
    if (winner) {
      const lose = winner === "home" ? 1 : 0, other = 1 - lose, loser = lose ? m.away.name : m.home.name;
      if (s.shots[lose] > s.shots[other]) notes.push(`${loser} lost despite more shots`);
      if (s.possession[lose] >= 58) notes.push(`${loser} lost despite ${s.possession[lose]}% of the ball`);
    }
  }
  return { goals: flow, reds, winner, notes };
}

/** A short label for the result (shown big when there are no match numbers). */
function resultTag(x: NarratedMatch, notes: string[]): string {
  const n = notes.join(" ");
  if (/came from behind/.test(n)) return "COMEBACK";
  if (/late winner/.test(n)) return "LATE WINNER";
  if (/late equaliser/.test(n)) return "LATE DRAMA";
  if (/hat-trick/.test(n)) return "HAT-TRICK";
  const m = x.match, diff = Math.abs(m.homeGoals - m.awayGoals);
  if (diff >= 3) return "STATEMENT WIN";
  if (m.homeGoals + m.awayGoals >= 5) return "GOAL FEST";
  if (/away win/.test(n)) return "AWAY WIN";
  if (/clean sheet/.test(n)) return "CLEAN SHEET";
  return diff === 0 ? "ALL SQUARE" : "THREE POINTS";
}
const weight = (m: Match) => { const d = Math.abs(m.homeGoals - m.awayGoals), t = m.homeGoals + m.awayGoals; return d * 1.2 + t * 0.6 + (m.awayGoals > m.homeGoals ? 1.5 : 0) + (d === 0 && t >= 4 ? 1.5 : 0); };

interface ResultsScript { hook: string[]; matches: { lines: string[] }[]; elsewhere: string; question: string; optionA: string; optionB: string }

async function resultsScript(env: Env, picked: NarratedMatch[], rest: NarratedMatch[]): Promise<ResultsScript> {
  const facts = picked.map((x, i) => {
    const m = x.match, f = matchFacts(x);
    const gl = f.goals.map((g) => `${g.minute}' ${g.player?.name ?? "?"} (${g.team === "home" ? m.home.name : m.away.name}${g.type === "penalty" ? ", penalty" : g.type === "own_goal" ? ", own goal" : ""}) -> ${g.h}-${g.a}`).join("; ");
    return `${i + 1}. ${m.leagueName}: ${m.home.name} ${m.homeGoals}-${m.awayGoals} ${m.away.name}. Goals: ${gl || "none"}. Facts: ${f.notes.join("; ") || "none"}.`;
  }).join("\n");
  const big = picked[picked.length - 1].match;
  const fallback = (): ResultsScript => ({
    hook: [`${big.home.name} ${say(big.homeGoals)}, ${big.away.name} ${say(big.awayGoals)}. That was the big one.`, `Here are the ${say(picked.length)} results that mattered most, and what they tell us.`],
    matches: picked.map((x) => {
      const m = x.match, f = matchFacts(x);
      // "Adorante scored twice, in the 48th and 73rd minutes"; own goals named as such.
      const by = new Map<string, number[]>();
      for (const g of f.goals) { const k = g.type === "own_goal" ? `an own goal by ${knownName(g.player?.name ?? "")}` : knownName(g.player?.name ?? ""); by.set(k, [...(by.get(k) ?? []), g.minute]); }
      const scorers = [...by].slice(0, 3).map(([k, mins]) => mins.length > 1 ? `${k} ${mins.length === 2 ? "twice" : `${say(mins.length)} times`}, in the ${mins.slice(0, -1).map(ord).join(", ")} and ${ord(mins[mins.length - 1])} minutes` : `${k} in the ${ord(mins[0])} minute`);
      return { lines: [
        m.homeGoals === m.awayGoals ? `${m.home.name} and ${m.away.name} drew, ${say(m.homeGoals)} all.` : `${m.homeGoals > m.awayGoals ? m.home.name : m.away.name} beat ${m.homeGoals > m.awayGoals ? m.away.name : m.home.name}, ${say(Math.max(m.homeGoals, m.awayGoals))} ${say(Math.min(m.homeGoals, m.awayGoals))}.`,
        scorers.length ? `Goals: ${scorers.join("; ")}.` : "No goals, and very few clear chances.",
        f.notes.length ? `The story of the game: ${f.notes.slice(0, 2).join(", and ")}.` : "A result that changes the picture in the table.",
      ] };
    }),
    elsewhere: rest.length ? `Elsewhere, ${rest.slice(0, 3).map((x) => `${x.match.home.name} ${say(x.match.homeGoals)}, ${x.match.away.name} ${say(x.match.awayGoals)}`).join(", and ")}.` : "",
    question: "Which result surprised you more?",
    optionA: teamCode(picked[picked.length - 1].match.home), optionB: teamCode(picked[0].match.home),
  });
  try {
    const r = await openaiFirstJson<ResultsScript>(env,
      "You are the narrator of Yalla 90, a football channel. You write the voice-over of a 70-second TikTok video about the day's results, in natural spoken US English, like a sharp football analyst talking to fans. Use ONLY the facts given: never invent tactics, quotes, injuries, table positions, records or numbers. Analysis must come from the facts (goal times, comebacks, red cards, possession, shots, expected goals). Write numbers and scores in words the way a person says them (\"three one\", \"the eighty-ninth minute\"). No hashtags, no emojis.",
      [{ text: `Results (the last one is the biggest; video order is as given):\n${facts}\n${rest.length ? `Other results: ${rest.map((x) => `${x.match.home.name} ${x.match.homeGoals}-${x.match.awayGoals} ${x.match.away.name}`).join("; ")}` : ""}\n\nReturn JSON:\n"hook": exactly 2 lines: first a punchy statement about the biggest result (max 12 words, no question), second "here are the results that mattered and what they tell us" in your own words (max 14 words);\n"matches": exactly ${picked.length} items in the same order, each {"lines": exactly 3 lines}: line 1 the result (teams and score, 8 to 12 words); line 2 how the goals came (scorers, minutes, 12 to 20 words); line 3 analysis from the facts: what decided it and what it means (14 to 22 words);\n"elsewhere": ${rest.length ? "one line (max 22 words) with up to three other results" : "an empty string"};\n"question": a comment question choosing between two of these results (max 9 words);\n"optionA" and "optionB": the two choices, max 2 words each (e.g. a club name).` }],
      { type: "OBJECT", properties: { hook: { type: "ARRAY", items: { type: "STRING" } }, matches: { type: "ARRAY", items: { type: "OBJECT", properties: { lines: { type: "ARRAY", items: { type: "STRING" } } }, required: ["lines"] } }, elsewhere: { type: "STRING" }, question: { type: "STRING" }, optionA: { type: "STRING" }, optionB: { type: "STRING" } }, required: ["hook", "matches", "elsewhere", "question", "optionA", "optionB"] });
    const good = r.hook?.length === 2 && r.hook.every((l) => okLine(l, 16)) && r.matches?.length === picked.length && r.matches.every((x) => x.lines?.length === 3 && x.lines.every((l) => okLine(l, 24)))
      && okLine(r.question, 12) && okLine(r.optionA, 3) && okLine(r.optionB, 3) && (!rest.length || okLine(r.elsewhere, 28));
    if (good) return r;
    console.warn("results script: AI answer did not fit, template lines used");
  } catch (e) { console.warn("results script:", String(e).slice(0, 200)); }
  return fallback();
}

const scoreboard = (m: Match, c: Crests, l = 0, size = 170, top = 10) => `<div class="sb" style="top:${top}px">
<div class="side" data-a="pop" data-l="${l}" data-at="0.05">${badge(size, c[m.home.id], teamCode(m.home))}<div class="tn">${up(m.home.name)}</div></div>
<div class="sc" data-a="slam" data-l="${l}" data-at="0.25">${m.homeGoals}<i>–</i>${m.awayGoals}</div>
<div class="side" data-a="pop" data-l="${l}" data-at="0.15">${badge(size, c[m.away.id], teamCode(m.away))}<div class="tn">${up(m.away.name)}</div></div></div>`;

function goalTimeline(x: NarratedMatch, l: number): string {
  const f = matchFacts(x), m = x.match;
  const ev = [...f.goals.map((g) => ({ minute: g.minute, side: g.team, name: knownName(g.player?.name ?? ""), red: false, og: g.type === "own_goal", pen: g.type === "penalty" })),
    ...f.reds.map((r) => ({ minute: r.minute, side: r.team, name: knownName(r.player?.name ?? ""), red: true, og: false, pen: false }))].sort((a, b) => a.minute - b.minute).slice(0, 8);
  const pos = (min: number) => Math.max(2, Math.min(98, (Math.min(min, 95) / 95) * 100));
  // Home above the line, away below; a label close to the previous one on its side moves one row further out.
  const lastAt: Record<string, number[]> = { home: [], away: [] };
  const marks = ev.map((e, i) => {
    const above = e.side === "home", x = pos(e.minute), rows = lastAt[e.side];
    let lv = 0; while (rows[lv] !== undefined && x - rows[lv] < 17) lv++;
    lv = Math.min(lv, 1); rows[lv] = x;
    const col = e.red ? "#e03c3c" : above ? GREEN : "#ffffff", stem = 18 + lv * 68;
    const label = `<div class="c" style="font-weight:800;font-size:34px;line-height:1;color:${col}">${e.minute}'${e.pen ? " (P)" : e.og ? " (OG)" : ""}${e.red ? " 🟥" : ""}</div>
<div class="c" style="font-weight:700;font-size:28px;line-height:1.05;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${up(e.name)}</div>`;
    return `<div data-a="pop" data-l="${l}" data-at="${(0.3 + i * Math.min(0.7, 2.6 / Math.max(1, ev.length))).toFixed(2)}" style="position:absolute;left:${x}%;top:${above ? -(stem + 64) : 10}px;width:0">
<div style="position:absolute;left:-80px;width:160px;text-align:center">${above ? `${label}<div style="width:4px;height:${stem - 4}px;background:${col};margin:2px auto 0"></div>` : `<div style="width:4px;height:${stem - 4}px;background:${col};margin:0 auto 2px"></div>${label}`}</div></div>`;
  }).join("");
  return `<div class="panel" data-a="up" data-l="${l}" data-at="0" style="top:300px;height:350px">
<div class="lbl" style="display:flex;justify-content:space-between"><span>HOW IT HAPPENED</span><span style="font-size:28px"><span class="g">■</span> ${up(teamCode(m.home))} &nbsp; <span style="color:#fff">■</span> ${up(teamCode(m.away))}</span></div>
<div style="position:relative;margin:168px 6px 0;height:10px;background:rgba(255,255,255,.2);border-radius:5px">
<i data-w="100" data-l="${l}" data-at="0.1" data-wd="3" style="position:absolute;left:0;top:0;height:10px;background:${GREEN};border-radius:5px;display:block;width:0"></i>${marks}</div>
${ev.length ? "" : `<div class="big" style="text-align:center;font-size:80px;margin-top:-20px">NO GOALS</div>`}</div>`;
}

function statsPanel(x: NarratedMatch, l: number): string {
  const s = x.stats!, m = x.match, tag = resultTag(x, matchFacts(x).notes);
  const row = (label: string, a: number, b: number, dec = 0) => {
    const tot = a + b || 1;
    return `<div style="display:grid;grid-template-columns:110px 1fr 110px;gap:14px;align-items:center;margin-top:8px">
<b class="c" style="font-size:44px;text-align:right" data-count="${a}" data-dec="${dec}" data-l="${l}" data-cat="0.4" data-cd="1.4">0</b>
<div><div class="lbl" style="font-size:24px;text-align:center;margin-bottom:4px">${label}</div><div style="display:flex;height:18px;border-radius:11px;overflow:hidden;background:rgba(255,255,255,.08)">
<div style="flex:${a / tot};display:flex;justify-content:flex-end"><i data-w="100" data-l="${l}" data-at="0.4" data-wd="1.4" style="display:block;height:100%;background:${GREEN};width:0"></i></div>
<div style="flex:${b / tot}"><i data-w="100" data-l="${l}" data-at="0.4" data-wd="1.4" style="display:block;height:100%;background:#fff;width:0"></i></div></div></div>
<b class="c" style="font-size:44px" data-count="${b}" data-dec="${dec}" data-l="${l}" data-cat="0.4" data-cd="1.4">0</b></div>`;
  };
  return `<div class="panel" data-a="up" data-l="${l}" data-at="0" style="top:665px;height:272px;padding:16px 30px">
<div style="display:flex;justify-content:space-between;align-items:center"><span class="lbl">${up(teamCode(m.home))} vs ${up(teamCode(m.away))}</span><span data-a="stamp" data-l="${l}" data-at="1.6" class="big" style="font-size:46px;background:${GREEN};color:#07100a;padding:2px 14px;border-radius:8px">${esc(tag)}</span></div>
${s.possession.every(Number.isFinite) ? row("POSSESSION %", s.possession[0], s.possession[1]) : ""}
${s.xg ? row("EXPECTED GOALS", s.xg[0], s.xg[1], 2) : row("SHOTS", s.shots[0], s.shots[1])}
${row("ON TARGET", s.onTarget[0], s.onTarget[1])}</div>`;
}

function tagPanel(x: NarratedMatch, l: number): string {
  const f = matchFacts(x), tag = resultTag(x, f.notes);
  const sub = f.notes[0] ?? `${x.match.home.name} ${x.match.homeGoals}-${x.match.awayGoals} ${x.match.away.name}`;
  return `<div class="panel" data-a="up" data-l="${l}" data-at="0" style="top:665px;height:250px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;border-color:${GREEN}">
<div data-a="stamp" data-l="${l}" data-at="0.3" class="big g" style="font-size:120px">${esc(tag)}</div>
<div class="lbl" style="margin-top:14px;font-size:34px;letter-spacing:1px">${up(sub)}</div></div>`;
}

/** The day's results as a narrated video: hook (biggest result), 4 matches told and explained, other results, question. */
export async function resultsNarrated(env: Env, items: NarratedMatch[], c: Crests, dateLabel: string): Promise<Narrated> {
  // The 4 most important matches (the list comes in club-ranking order), told from the smallest to the biggest result.
  const picked = items.slice(0, 4).sort((x, y) => weight(x.match) - weight(y.match));
  const rest = items.slice(4);
  const s = await resultsScript(env, picked, rest);
  const big = picked[picked.length - 1].match, n = picked.length;
  const scenes: NScene[] = [];
  scenes.push({ id: "hook", lines: s.hook, counter: `${items.length} GAMES`, html: `${scoreboard(big, c, 0, 200, 110)}
<div data-a="stamp" data-l="0" data-at="1.4" style="position:absolute;left:0;right:0;top:500px;text-align:center"><span class="big" style="font-size:84px;white-space:nowrap;background:${GREEN};color:#07100a;padding:6px 26px;border-radius:14px;display:inline-block">${esc(resultTag(picked[n - 1], matchFacts(picked[n - 1]).notes))}</span></div>
<div style="position:absolute;left:0;right:0;top:670px;display:grid;grid-template-columns:repeat(${n},1fr);gap:14px">
${picked.map((x, i) => `<div data-a="up" data-l="1" data-at="${(0.2 + i * 0.18).toFixed(2)}" class="panel" style="position:relative;padding:18px 8px;text-align:center;border-radius:20px"><div style="display:flex;justify-content:center;gap:6px">${badge(62, c[x.match.home.id], teamCode(x.match.home))}${badge(62, c[x.match.away.id], teamCode(x.match.away))}</div><div class="c" style="font-weight:800;font-size:56px;margin-top:8px">${x.match.homeGoals}-${x.match.awayGoals}</div></div>`).join("")}</div>` });
  picked.forEach((x, i) => scenes.push({ id: `m${i}`, lines: s.matches[i].lines, counter: `${i + 1}/${n}`,
    html: `${scoreboard(x.match, c)}\n${goalTimeline(x, 1)}\n${x.stats ? statsPanel(x, 2) : tagPanel(x, 2)}` }));
  if (rest.length && s.elsewhere) scenes.push({ id: "rest", lines: [s.elsewhere], counter: "ELSEWHERE", html: `<div class="big" data-a="stamp" data-l="0" data-at="0" style="text-align:center;font-size:110px">ALL <span class="g">RESULTS</span></div>
<div style="position:absolute;left:0;right:0;top:140px;display:flex;flex-direction:column;gap:12px">${rest.slice(0, 9).map((x, i) => `<div data-a="up" data-l="0" data-at="${(0.2 + i * 0.15).toFixed(2)}" style="display:grid;grid-template-columns:1fr 64px 150px 64px 1fr;gap:12px;align-items:center;background:rgba(14,20,13,.86);border-radius:14px;padding:8px 14px">
<div class="c" style="font-weight:700;font-size:36px;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${up(x.match.home.name)}</div>${badge(56, c[x.match.home.id], teamCode(x.match.home))}
<div class="c" style="font-weight:800;font-size:46px;text-align:center;background:${GREEN};color:#07100a;border-radius:10px">${x.match.homeGoals}-${x.match.awayGoals}</div>${badge(56, c[x.match.away.id], teamCode(x.match.away))}
<div class="c" style="font-weight:700;font-size:36px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${up(x.match.away.name)}</div></div>`).join("")}</div>` });
  scenes.push(resultsRecap(items));
  scenes.push(outroScene(s.question, s.optionA, s.optionB));
  return { title: "TODAY'S", accent: "RESULTS", sub: dateLabel, scenes };
}

/** "The day in numbers" (used when the video needs more length): goals, biggest win, players who scored twice or more. */
function resultsRecap(items: NarratedMatch[]): NScene {
  const goals = items.reduce((t, x) => t + x.match.homeGoals + x.match.awayGoals, 0);
  const big = [...items].sort((x, y) => Math.abs(y.match.homeGoals - y.match.awayGoals) - Math.abs(x.match.homeGoals - x.match.awayGoals))[0].match;
  const bw = big.homeGoals >= big.awayGoals ? big.home : big.away, hi = Math.max(big.homeGoals, big.awayGoals), lo = Math.min(big.homeGoals, big.awayGoals);
  const multi: string[] = [];
  for (const x of items) {
    const c = new Map<string, number>();
    for (const g of x.goals) if (g.type === "goal" || g.type === "penalty") c.set(g.player?.name ?? "", (c.get(g.player?.name ?? "") ?? 0) + 1);
    for (const [p, k] of c) if (p && k >= 2) multi.push(knownName(p));
  }
  const line = `The day in numbers: ${goals} goals in ${say(items.length)} games, and the biggest win was ${bw.name}'s ${say(hi)} ${say(lo)}${multi.length ? `. ${multi.slice(0, 3).join(", ").replace(/, ([^,]*)$/, " and $1")} ${multi.length > 1 ? "all " : ""}scored more than once` : ""}.`;
  return { id: "recap", optional: true, counter: "IN NUMBERS", lines: [line], html: `<div data-a="stamp" data-l="0" data-at="0" style="text-align:center"><span class="big" style="font-size:110px">IN <span class="g">NUMBERS</span></span></div>
<div class="panel" data-a="up" data-l="0" data-at="0.6" style="top:170px;height:230px;text-align:center"><div class="big g" style="font-size:150px" data-count="${goals}" data-l="0" data-cat="0.8" data-cd="1.6">0</div><div class="lbl">GOALS IN ${items.length} GAMES</div></div>
<div class="panel" data-a="up" data-l="0" data-at="2.2" style="top:430px;height:230px;display:flex;align-items:center;gap:30px"><div class="big" style="font-size:130px;white-space:nowrap">${hi}-${lo}</div><div class="lbl">BIGGEST WIN<br><span class="g">${up(bw.name)}</span></div></div>
${multi.length ? `<div class="panel" data-a="up" data-l="0" data-at="3.6" style="top:690px;height:200px"><div class="lbl">SCORED MORE THAN ONCE</div><div class="big" style="font-size:${multi.length > 3 ? 54 : 70}px;margin-top:16px">${up(multi.slice(0, 4).join(" · "))}</div></div>` : ""}` };
}

function outroScene(question: string, a: string, b: string, art: [string, string] = ["", ""]): NScene {
  const card = (label: string, letter: string, l: number, at: number, inner: string) => `<div data-a="pop" data-l="${l}" data-at="${at}" class="panel" style="position:relative;text-align:center;padding:30px 10px">${inner}<div class="big" style="font-size:70px;margin-top:16px;line-height:.95">${up(label)}</div><div class="big g" style="font-size:96px;margin-top:6px">${letter}</div></div>`;
  return { id: "out", counter: "YOUR CALL", lines: [question, CLOSE], html: `<div data-a="stamp" data-l="0" data-at="0" style="position:absolute;left:0;right:0;top:10px;text-align:center"><span class="big" style="font-size:110px">YOUR <span class="g">CALL</span></span></div>
<div style="position:absolute;left:0;right:0;top:190px;display:grid;grid-template-columns:1fr 1fr;gap:26px">${card(a, "A", 0, 0.6, art[0])}${card(b, "B", 0, 1.1, art[1])}</div>
<div data-a="up" data-l="1" data-at="0.1" style="position:absolute;left:0;right:0;top:${art[0] ? 720 : 600}px;text-align:center"><div class="big" style="font-size:76px">COMMENT A OR B 👇</div><div class="big" style="font-size:92px;margin-top:18px">FOLLOW <span class="g">YALLA 90</span></div></div>` };
}

// ------------------------------------------------------------------ news roundup

export interface NarratedStory { headline: string; summary: string; source: string; photo?: { src: string; credit: string } }
interface NewsScript { hook: string[]; stories: { lines: string[]; points: string[] }[]; question: string; optionA: string; optionB: string }

export async function newsNarrated(env: Env, stories0: NarratedStory[], dateLabel: string, sourceName: (s: string) => string): Promise<Narrated> {
  const stories = stories0.slice(0, 4); // best first
  const n = stories.length;
  const order = stories.map((_, i) => n - 1 - i); // countdown: #n first, #1 last
  const facts = order.map((k, i) => `${i + 1}. (#${k + 1}) ${stories[k].headline} — ${stories[k].summary} (source: ${sourceName(stories[k].source)})`).join("\n");
  const fallback = (): NewsScript => ({
    hook: [`${say(n)[0].toUpperCase() + say(n).slice(1)} stories everyone in football is talking about today.`, "Number one is the biggest. Let's go."],
    stories: order.map((k) => ({ lines: [stories[k].headline.replace(/[.!]+$/, "") + ".", stories[k].summary.split(/(?<=[.!?])\s/)[0].slice(0, 160)], points: [] })),
    question: "Which story matters more to you?", optionA: "STORY #1", optionB: "STORY #2",
  });
  let s: NewsScript | undefined;
  try {
    const r = await openaiFirstJson<NewsScript>(env,
      "You are the narrator of Yalla 90, a football channel. You write the voice-over of a 70-second TikTok video counting down the day's top football stories, in natural spoken US English, like a sharp football journalist talking to fans. Use ONLY the facts in the stories: never invent quotes, fees, dates, injuries or numbers. 'Why it matters' must follow from the facts given. Numbers in words the way people say them. No hashtags, no emojis.",
      [{ text: `Stories in video order (countdown, the last is number one):\n${facts}\n\nReturn JSON:\n"hook": exactly 2 lines (max 14 words each), a hook about today's biggest story without giving it away, then a promise that number one is the biggest;\n"stories": exactly ${n} items in the same order, each {"lines": exactly 2 lines: line 1 what happened (start with "Number N," then 12 to 20 words), line 2 why it matters or what happens next (14 to 22 words); "points": exactly 2 key facts of max 4 words each, for the screen};\n"question": a comment question choosing between two of the stories (max 9 words);\n"optionA", "optionB": the two choices, max 2 words each.` }],
      { type: "OBJECT", properties: { hook: { type: "ARRAY", items: { type: "STRING" } }, stories: { type: "ARRAY", items: { type: "OBJECT", properties: { lines: { type: "ARRAY", items: { type: "STRING" } }, points: { type: "ARRAY", items: { type: "STRING" } } }, required: ["lines", "points"] } }, question: { type: "STRING" }, optionA: { type: "STRING" }, optionB: { type: "STRING" } }, required: ["hook", "stories", "question", "optionA", "optionB"] });
    if (r.hook?.length === 2 && r.hook.every((l) => okLine(l, 16)) && r.stories?.length === n && r.stories.every((x) => x.lines?.length === 2 && x.lines.every((l) => okLine(l, 24)) && Array.isArray(x.points))
      && okLine(r.question, 12) && okLine(r.optionA, 3) && okLine(r.optionB, 3)) s = r;
    else console.warn("news script: AI answer did not fit, template lines used");
  } catch (e) { console.warn("news script:", String(e).slice(0, 200)); }
  s ??= fallback();
  const scenes: NScene[] = [];
  const top = stories[0];
  scenes.push({ id: "hook", lines: s.hook, counter: `TOP ${n}`, html: `<div class="panel" data-a="fade" data-l="0" data-at="0" style="top:0;height:640px;padding:0;overflow:hidden">
${top.photo ? `<div class="photo"><img data-a="kb" data-l="0" data-at="0" src="${top.photo.src}" alt="" style="filter:blur(18px) brightness(.7)"></div>` : ""}
<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center"><div data-a="slam" data-l="0" data-at="0.1" class="big" style="font-size:300px;color:${GREEN}">${n}</div></div></div>
<div data-a="stamp" data-l="0" data-at="0.8" style="position:absolute;left:0;right:0;top:680px;text-align:center"><span class="big" style="font-size:96px">STORIES <span class="g">TODAY</span></span></div>
<div data-a="up" data-l="1" data-at="0.2" style="position:absolute;left:0;right:0;top:810px;text-align:center"><span class="big" style="font-size:70px;background:${GREEN};color:#07100a;padding:4px 22px;border-radius:12px">#1 IS THE BIG ONE</span></div>` });
  order.forEach((k, i) => {
    const st = stories[k], sc = s!.stories[i];
    const pts = (sc.points ?? []).filter((p) => okLine(p, 5)).slice(0, 2);
    scenes.push({ id: `s${i}`, lines: sc.lines, counter: `#${k + 1}`, html: `<div class="panel" data-a="fade" data-l="0" data-at="0" style="top:0;height:470px;padding:0;overflow:hidden">
${st.photo ? `<div class="photo"><img data-a="kb" data-l="0" data-at="0" src="${st.photo.src}" alt=""></div><div class="cr">Photo: ${esc(st.photo.credit)}</div>` : `<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center" class="big g"><span style="font-size:260px">#${k + 1}</span></div>`}
<div data-a="pop" data-l="0" data-at="0.1" class="big" style="position:absolute;left:24px;top:20px;font-size:110px;background:${GREEN};color:#07100a;padding:0 20px;border-radius:14px">#${k + 1}</div></div>
<div class="panel" data-a="up" data-l="0" data-at="0.3" style="top:500px;padding:22px 30px"><div class="big" style="font-size:${st.headline.length > 70 ? 54 : 64}px;line-height:.98">${up(st.headline)}</div>
<div class="lbl" style="margin-top:12px;font-size:28px;color:#9fb09a">SOURCE: ${up(sourceName(st.source))}</div></div>
${pts.length ? `<div style="position:absolute;left:0;right:0;top:${st.headline.length > 70 ? 790 : 760}px;display:flex;gap:16px;flex-wrap:wrap">${pts.map((p, j) => `<div data-a="pop" data-l="1" data-at="${(0.3 + j * 0.6).toFixed(1)}" class="c" style="font-weight:800;font-size:44px;background:rgba(124,226,26,.16);border:2px solid ${GREEN};border-radius:14px;padding:6px 18px">✓ ${up(p)}</div>`).join("")}</div>`
  : `<div data-a="stamp" data-l="1" data-at="0.2" style="position:absolute;left:0;right:0;top:780px;text-align:center"><span class="big" style="font-size:70px">THE <span class="g">DETAILS</span></span></div>`}` });
  });
  scenes.push({ id: "recap", optional: true, counter: "RECAP", lines: [`Quick recap. ${order.map((k) => `Number ${say(k + 1)}: ${stories[k].headline.replace(/[.!]+$/, "")}`).join(". ")}.`],
    html: `<div data-a="stamp" data-l="0" data-at="0" style="text-align:center"><span class="big" style="font-size:110px">QUICK <span class="g">RECAP</span></span></div>
<div style="position:absolute;left:0;right:0;top:160px;display:flex;flex-direction:column;gap:16px">${order.map((k, i) => `<div class="panel" data-a="up" data-l="0" data-at="${(1 + i * 1.6).toFixed(1)}" style="position:relative;display:flex;gap:20px;align-items:center;padding:18px 24px"><div class="big g" style="font-size:90px">#${k + 1}</div><div class="big" style="font-size:48px;line-height:1">${up(stories[k].headline)}</div></div>`).join("")}</div>` });
  scenes.push(outroScene(s.question, s.optionA, s.optionB));
  return { title: "TODAY'S TOP", accent: "STORIES", sub: dateLabel, scenes };
}

// ------------------------------------------------------------------ player comparison

interface CompareScript { hook: string[]; cats: string[]; verdict: string[]; question: string }
export interface NarratedCompare { a: PlayerSeason; b: PlayerSeason; photos: ({ src: string; credit: string } | undefined)[]; crests: Crests; cats: { label: string; a: number; b: number; dec?: number; note?: string }[] }

export async function compareNarrated(env: Env, d: NarratedCompare): Promise<Narrated> {
  const A = d.a, B = d.b, an = knownName(A.player.name), bn = knownName(B.player.name);
  const cats = d.cats.slice(0, 8);
  const winsA = cats.filter((c) => c.a > c.b).length, winsB = cats.filter((c) => c.b > c.a).length;
  const fmt = (v: number, dec?: number) => (dec ? v.toFixed(dec) : String(v));
  const facts = `${A.player.name} (${A.team.name}, ${A.leagueName}${A.position ? ", " + A.position : ""}${A.age ? ", age " + A.age : ""}): ${A.apps} games, ${A.minutes} minutes.\n${B.player.name} (${B.team.name}, ${B.leagueName}${B.position ? ", " + B.position : ""}${B.age ? ", age " + B.age : ""}): ${B.apps} games, ${B.minutes} minutes.\nCategories in order:\n`
    + cats.map((c, i) => `${i + 1}. ${c.label}${c.note ? ` (${c.note})` : ""}: ${an} ${fmt(c.a, c.dec)}, ${bn} ${fmt(c.b, c.dec)}`).join("\n") + `\nCategories won: ${an} ${winsA}, ${bn} ${winsB}.`;
  const fallback = (): CompareScript => ({
    hook: [`${an} or ${bn}? This season's numbers settle it.`, `${an} has played ${A.apps} games, ${bn} ${B.apps}. Let's compare.`],
    cats: cats.map((c) => {
      const label = c.label.toLowerCase().replace("+", "plus") + (c.note ? `, ${c.note}` : "");
      if (c.a === c.b) return `On ${label}, they are level, ${fmt(c.a, c.dec)} each.`;
      const hi = Math.max(c.a, c.b), lo = Math.min(c.a, c.b), r = lo ? hi / lo : 9;
      return `On ${label}, ${c.a > c.b ? an : bn} leads, ${fmt(hi, c.dec)} to ${fmt(lo, c.dec)}. ${r >= 1.5 ? "That is a big gap." : r <= 1.1 ? "Very close." : "A clear edge."}`;
    }),
    verdict: [`${winsA === winsB ? "It's level" : `${winsA > winsB ? an : bn} wins`} on categories, ${say(Math.max(winsA, winsB))} to ${say(Math.min(winsA, winsB))}.`, "But numbers never tell the whole story."],
    question: `So who's better, ${an} or ${bn}?`,
  });
  let s: CompareScript | undefined;
  try {
    const r = await openaiFirstJson<CompareScript>(env,
      "You are the narrator of Yalla 90, a football channel. You write the voice-over of a 70-second TikTok player comparison, in natural spoken US English, like a sharp football analyst. Use ONLY the numbers given; never invent stats, trophies, transfer fees or opinions presented as facts. Explain what the numbers say about the two players' styles. Numbers in words the way people say them. No hashtags, no emojis.",
      [{ text: `${facts}\n\nReturn JSON:\n"hook": exactly 2 lines (8 to 14 words each): a hook asking who is better, then context (games, minutes, positions);\n"cats": exactly ${cats.length} lines, one per category in order, each naming who leads, by how much, and what it says about his game (12 to 22 words);\n"verdict": exactly 2 lines (max 18 words each): the category score, then what it means;\n"question": a comment question asking who is better (max 9 words).` }],
      { type: "OBJECT", properties: { hook: { type: "ARRAY", items: { type: "STRING" } }, cats: { type: "ARRAY", items: { type: "STRING" } }, verdict: { type: "ARRAY", items: { type: "STRING" } }, question: { type: "STRING" } }, required: ["hook", "cats", "verdict", "question"] });
    if (r.hook?.length === 2 && r.hook.every((l) => okLine(l, 16)) && r.cats?.length === cats.length && r.cats.every((l) => okLine(l, 24)) && r.verdict?.length === 2 && r.verdict.every((l) => okLine(l, 22)) && okLine(r.question, 12)) s = r;
    else console.warn("compare script: AI answer did not fit, template lines used");
  } catch (e) { console.warn("compare script:", String(e).slice(0, 200)); }
  s ??= fallback();
  const ph = (i: number, l: number, at: number, h: number) => {
    const p = d.photos[i], P = i ? B : A;
    return `<div class="panel" data-a="up" data-l="${l}" data-at="${at}" style="position:relative;height:${h}px;padding:0;overflow:hidden">
${p ? `<div class="photo"><img data-a="kb" data-l="${l}" data-at="${at}" src="${p.src}" alt=""></div>` : `<div style="position:absolute;left:0;right:0;top:${h < 400 ? 24 : 120}px;display:flex;justify-content:center">${badge(h < 400 ? 120 : 200, d.crests[P.team.id], teamCode(P.team))}</div>`}
<div style="position:absolute;left:0;right:0;bottom:16px;text-align:center;z-index:2"><div class="big" style="font-size:66px">${up(i ? bn : an)}</div><div class="lbl" style="font-size:28px">${up(P.team.name)}</div></div></div>`;
  };
  const scenes: NScene[] = [];
  scenes.push({ id: "hook", lines: s.hook, counter: "VS", html: `<div style="position:absolute;left:0;right:0;top:0;display:grid;grid-template-columns:1fr 1fr;gap:20px">${ph(0, 0, 0, 640)}${ph(1, 0, 0.2, 640)}</div>
<div data-a="slam" data-l="0" data-at="0.5" class="big" style="position:absolute;left:0;right:0;top:250px;text-align:center;font-size:150px;color:${GREEN};text-shadow:0 10px 40px #000">VS</div>
<div data-a="up" data-l="1" data-at="0.1" class="panel" style="top:670px;height:220px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;text-align:center">
<div><div class="big" style="font-size:90px" data-count="${A.apps}" data-l="1" data-cat="0.3">0</div><div class="lbl" style="font-size:28px">GAMES</div></div><div class="lbl">THIS<br>SEASON</div>
<div><div class="big" style="font-size:90px" data-count="${B.apps}" data-l="1" data-cat="0.3">0</div><div class="lbl" style="font-size:28px">GAMES</div></div></div>` });
  // Two categories per scene, each brought by its own line.
  for (let k = 0; k < cats.length; k += 2) {
    const pair = cats.slice(k, k + 2);
    scenes.push({ id: `c${k}`, lines: pair.map((_, j) => s!.cats[k + j]), counter: `${Math.min(k + 2, cats.length)}/${cats.length}`, html: `<div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">${ph(0, 0, 0, 300)}${ph(1, 0, 0.1, 300)}</div>
${pair.map((c, j) => {
      const mx = Math.max(c.a, c.b) || 1, lead = c.a > c.b ? 0 : c.b > c.a ? 1 : -1;
      const bar = (v: number, i: number) => `<div style="display:grid;grid-template-columns:150px 1fr 150px;gap:14px;align-items:center;margin-top:14px"><b class="c" style="font-size:36px">${up(i ? bn : an).slice(0, 10)}</b>
<div class="bar" style="height:52px"><i data-w="${((v / mx) * 100).toFixed(1)}" data-l="${j}" data-at="${0.3 + i * 0.25}" data-wd="1.3" style="background:${lead === i ? GREEN : "rgba(255,255,255,.75)"}"></i></div>
<b class="big${lead === i ? " g" : ""}" style="font-size:64px" data-count="${v}" data-dec="${c.dec ?? 0}" data-l="${j}" data-cat="${0.3 + i * 0.25}" data-cd="1.3">0</b></div>`;
      return `<div class="panel" data-a="up" data-l="${j}" data-at="0" style="top:${330 + j * 300}px;height:280px;padding:22px 30px">
<div class="lbl">${up(c.label)}${c.note ? ` <span style="font-size:26px;color:#9fb09a">(${up(c.note)})</span>` : ""}</div>${bar(c.a, 0)}${bar(c.b, 1)}</div>`;
    }).join("")}` });
  }
  scenes.push({ id: "verdict", lines: s.verdict, counter: "VERDICT", html: `<div data-a="stamp" data-l="0" data-at="0" style="text-align:center"><span class="big" style="font-size:110px">CATEGORIES <span class="g">WON</span></span></div>
<div style="position:absolute;left:0;right:0;top:170px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:20px">
${ph(0, 0, 0.2, 460)}<div class="big" style="font-size:150px;white-space:nowrap" data-a="slam" data-l="0" data-at="0.6"><span class="${winsA >= winsB ? "g" : ""}">${winsA}</span>-<span class="${winsB >= winsA ? "g" : ""}">${winsB}</span></div>${ph(1, 0, 0.3, 460)}</div>
<div data-a="stamp" data-l="1" data-at="0.3" style="position:absolute;left:0;right:0;top:700px;text-align:center"><span class="big" style="font-size:72px;background:${GREEN};color:#07100a;padding:4px 22px;border-radius:12px">${winsA === winsB ? "DEAD LEVEL" : `${up(winsA > winsB ? an : bn)} ON TOP`}</span></div>` });
  // Recaps, used only when needed for length: who leads where, then minutes per goal.
  const leads = (w: number) => cats.filter((c) => (w ? c.b > c.a : c.a > c.b)).map((c) => c.label.toLowerCase().replace("+", "plus"));
  const list = (xs: string[]) => xs.join(", ").replace(/, ([^,]*)$/, " and $1");
  scenes.push({ id: "where", optional: true, counter: "RECAP", lines: [[leads(0).length ? `${an} leads on ${list(leads(0))}.` : "", leads(1).length ? `${bn} leads on ${list(leads(1))}.` : ""].filter(Boolean).join(" ")],
    html: `<div data-a="stamp" data-l="0" data-at="0" style="text-align:center"><span class="big" style="font-size:110px">WHO LEADS <span class="g">WHERE</span></span></div>
<div style="position:absolute;left:0;right:0;top:170px;display:grid;grid-template-columns:1fr 1fr;gap:20px">${[0, 1].map((w) => `<div class="panel" data-a="up" data-l="0" data-at="${w ? 1.5 : 0.3}" style="position:relative;min-height:600px"><div class="big g" style="font-size:66px">${up(w ? bn : an)}</div>${leads(w).map((x) => `<div class="c" style="font-weight:800;font-size:38px;margin-top:14px">✓ ${up(x)}</div>`).join("")}</div>`).join("")}</div>` });
  if (A.goals && B.goals) {
    const mpg = (p: PlayerSeason) => Math.round(p.minutes / p.goals);
    scenes.push({ id: "mpg", optional: true, counter: "RECAP", lines: [`One more number: ${an} scores every ${mpg(A)} minutes, ${bn} every ${mpg(B)} minutes.`],
      html: `<div data-a="stamp" data-l="0" data-at="0" style="text-align:center"><span class="big" style="font-size:100px">MINUTES PER <span class="g">GOAL</span></span></div>
<div style="position:absolute;left:0;right:0;top:200px;display:grid;grid-template-columns:1fr 1fr;gap:20px">${[A, B].map((p, i) => `<div class="panel" data-a="pop" data-l="0" data-at="${1 + i * 1.2}" style="position:relative;text-align:center;padding:40px 10px"><div class="big ${mpg(p) <= Math.min(mpg(A), mpg(B)) ? "g" : ""}" style="font-size:150px" data-count="${mpg(p)}" data-l="0" data-cat="${1 + i * 1.2}" data-cd="1.4">0</div><div class="lbl">${up(i ? bn : an)}</div></div>`).join("")}</div>` });
  }
  scenes.push(outroScene(s.question, an, bn));
  return { title: "WHO'S", accent: "BETTER?", sub: `${A.leagueName === B.leagueName ? A.leagueName : `${A.leagueName} · ${B.leagueName}`}`, scenes };
}
