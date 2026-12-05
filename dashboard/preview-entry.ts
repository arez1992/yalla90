// Browser bundle for the dashboard's template preview: the same templates the system renders, with sample data.
// Build: npm run dashboard:preview (esbuild; Node modules replaced by dashboard/node-stub.ts)
import { applyTheme, applyEdits, DEFAULT_THEME, FONTS, fixturesTemplate, fulltimeTemplate, goalTemplate, leadersTemplate, lineupsTemplate, newsTemplate, pollTemplate, standingsTemplate, type Assets } from "../src/graphics/templates";
import type { Match, MatchEvent } from "../src/types";
import { fixturesVideo, fulltimeVideo, lineupsVideo, newsVideo, standingsVideo, leadersVideo } from "../src/graphics/videos";
import { goalVideoHtml, safeZone } from "../src/graphics/video";
import { previewVideo } from "../src/graphics/preview";
import { potmVideo } from "../src/graphics/potm";
import { quizVideo } from "../src/graphics/quiz";
import { resultsRoundupVideo, newsRoundupVideo, resultsRoundupVideoB, newsRoundupVideoB } from "../src/graphics/roundups";
import { footvoraWith, FOOTVORA_THEME } from "../src/graphics/footvora-skin";

const t = (id: string, name: string, short: string) => ({ id, name, short });
const at = (h: number) => new Date(Date.UTC(2026, 11, 5, h - 3, 0)).toISOString();
const m = (id: string, ln: string, home: ReturnType<typeof t>, away: ReturnType<typeof t>, h: number, hg = 0, ag = 0): Match =>
  ({ id, league: "39", leagueName: ln, round: "Matchday 15", venue: "Old Trafford", kickoff: at(h), status: "finished", home, away, homeGoals: hg, awayGoals: ag });
const MU = t("1", "Manchester United", "MUN"), LIV = t("2", "Liverpool", "LIV"), RM = t("3", "Real Madrid", "RMA"), BAR = t("4", "Barcelona", "BAR"), BAY = t("5", "Bayern Munich", "BAY"), BVB = t("6", "Dortmund", "BVB");
const goal: MatchEvent = { id: "e", matchId: "1", type: "goal", minute: 67, team: "home", player: { name: "Bruno Fernandes" }, assist: { name: "Amad Diallo" } };

export { DEFAULT_THEME, FONTS, FOOTVORA_THEME };
export const KINDS = ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news", "preview", "potm", "quiz", "results_roundup", "news_roundup", "poll"] as const;

function imageHtml(kind: string, a: Assets): string {
  const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
  const html = {
    fixtures: () => fixturesTemplate("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a),
    goal: () => goalTemplate(big, goal, a),
    fulltime: () => fulltimeTemplate(big, [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away", minute: 81, player: { name: "Mohamed Salah" } }], "Bruno Fernandes", a),
    standings: () => standingsTemplate("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a),
    scorers: () => leadersTemplate("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10], ["Bukayo Saka", "Arsenal", 9], ["Cole Palmer", "Chelsea", 9]].map(([n, c, v], i) => ({ rank: i + 1, player: { name: n as string }, team: t(String(i), c as string, ""), value: v as number })), a),
    lineups: () => lineupsTemplate(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a),
    news: () => newsTemplate("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a),
    poll: () => pollTemplate({ ...big, status: "scheduled", homeGoals: 0, awayGoals: 0 }, "Asia/Baghdad", a),
  }[kind];
  return html ? html() : "";
}

const pred: any = { percent: { home: 0, draw: 0, away: 0 }, advice: "", form: { home: "WWDLW", away: "WLWWD" },
  h2h: [{ date: "2026-03-01", home: "Liverpool", away: "Manchester United", homeGoals: 2, awayGoals: 2 }, { date: "2025-10-12", home: "Manchester United", away: "Liverpool", homeGoals: 1, awayGoals: 3 }],
  season: { home: { played: 15, wins: 9, draws: 3, losses: 3, scored: 28, conceded: 15, cleanSheets: 6 }, away: { played: 15, wins: 10, draws: 2, losses: 3, scored: 31, conceded: 17, cleanSheets: 5 } } };
const rated = (name: string, team: ReturnType<typeof t>, rating: number, goals = 0, assists = 0): any => ({ player: { name }, team, rating, minutes: 90, position: "M", goals, assists, shots: 4, keyPasses: 3, dribbles: 2, tackles: 2, saves: 0 });

/** The video page of each kind (1080x1920), or "" when the kind has no video. */
function videoHtml(kind: string, a: Assets, b: boolean): string {
  const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
  const goals = [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away" as const, minute: 81, player: { name: "Mohamed Salah" } }];
  const v = {
    fixtures: () => fixturesVideo("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a).html,
    goal: () => goalVideoHtml(big, goal, a),
    fulltime: () => fulltimeVideo(big, goals, "Bruno Fernandes", a, { possession: [54, 46], shots: [14, 11], onTarget: [6, 4], corners: [6, 4], xg: [1.9, 1.2] }).html,
    lineups: () => lineupsVideo(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a).html,
    standings: () => standingsVideo("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a).html,
    scorers: () => leadersVideo("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10]].map(([n, c, v], i) => ({ rank: i + 1, player: { name: n as string }, team: t(String(i), c as string, ""), value: v as number })), a).html,
    news: () => newsVideo("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a).html,
    preview: () => previewVideo({ ...big, status: "scheduled" }, pred, "Asia/Baghdad", a).html,
    potm: () => potmVideo(big, [rated("Bruno Fernandes", MU, 8.9, 1, 1), rated("Mohamed Salah", LIV, 7.8, 1), rated("Kobbie Mainoo", MU, 7.6)], a).html,
    quiz: () => quizVideo({ leagueName: "Premier League", player: { name: "Bukayo Saka" }, team: t("9", "Arsenal", "ARS"), info: { nationality: "England", age: 25, position: "Attacker", apps: 15, goals: 7, assists: 6 } }, a).html,
    results_roundup: () => (b ? resultsRoundupVideoB : resultsRoundupVideo)("Saturday 5 December", [
      { match: big, goals }, { match: m("2", "La Liga", RM, BAR, 22, 3, 3), goals: [] }, { match: m("3", "Bundesliga", BAY, BVB, 17, 4, 0), goals: [] }], a).html,
    news_roundup: () => (b ? newsRoundupVideoB : newsRoundupVideo)("Saturday 5 December", [
      { headline: "Barcelona agree new deal with Lamine Yamal", summary: "The forward signs until 2031.", source: "FC Barcelona" },
      { headline: "Liverpool confirm Alisson injury", summary: "The goalkeeper is out for three weeks.", source: "Liverpool FC" },
      { headline: "Bayern sign young defender", summary: "A five-year contract.", source: "FC Bayern" }], a).html,
  }[kind];
  return v ? v() : "";
}

/**
 * Preview of one kind with a theme. video: the 1080x1920 video page (else the 1080x1350 picture).
 * skin "footvora": the second TikTok account's look on top (as the system does it).
 */
export function sample(kind: string, logo: string, theme: unknown, opts: { video?: boolean; skin?: string; fvLogo?: string } = {}): string {
  const a: Assets = { logo, crests: {} };
  const fv = opts.skin === "footvora";
  let html = opts.video ? videoHtml(kind, a, fv) : imageHtml(kind, a);
  if (!html && !opts.video) html = videoHtml(kind, a, fv); // kinds with a video only
  if (!html) return "";
  html = applyTheme(html, theme ?? (fv ? FOOTVORA_THEME : undefined));
  if (fv) html = footvoraWith(html, logo, opts.fvLogo || logo);
  html = applyEdits(html, theme, `${kind}:${html.includes("data-video") ? "v" : "i"}`);
  return html.includes("data-video") ? safeZone(html) : html;
}
export const hasImage = (kind: string) => ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news", "poll"].includes(kind);
