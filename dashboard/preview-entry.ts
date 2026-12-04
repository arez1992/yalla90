// Browser bundle for the dashboard's template preview: the same templates the system renders, with sample data.
// Build: npx esbuild dashboard/preview-entry.ts --bundle --format=iife --global-name=Y90 --outfile=dashboard/preview.js
import { applyTheme, DEFAULT_THEME, FONTS, fixturesTemplate, fulltimeTemplate, goalTemplate, leadersTemplate, lineupsTemplate, newsTemplate, standingsTemplate, type Assets } from "../src/graphics/templates";
import type { Match, MatchEvent } from "../src/types";

const t = (id: string, name: string, short: string) => ({ id, name, short });
const at = (h: number) => new Date(Date.UTC(2026, 11, 5, h - 3, 0)).toISOString();
const m = (id: string, ln: string, home: ReturnType<typeof t>, away: ReturnType<typeof t>, h: number, hg = 0, ag = 0): Match =>
  ({ id, league: "39", leagueName: ln, round: "Matchday 15", venue: "Old Trafford", kickoff: at(h), status: "finished", home, away, homeGoals: hg, awayGoals: ag });
const MU = t("1", "Manchester United", "MUN"), LIV = t("2", "Liverpool", "LIV"), RM = t("3", "Real Madrid", "RMA"), BAR = t("4", "Barcelona", "BAR"), BAY = t("5", "Bayern Munich", "BAY"), BVB = t("6", "Dortmund", "BVB");
const goal: MatchEvent = { id: "e", matchId: "1", type: "goal", minute: 67, team: "home", player: { name: "Bruno Fernandes" }, assist: { name: "Amad Diallo" } };

export { DEFAULT_THEME, FONTS };
export const KINDS = ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news"] as const;

export function sample(kind: string, logo: string, theme: unknown): string {
  const a: Assets = { logo, crests: {} };
  const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
  const html = {
    fixtures: () => fixturesTemplate("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a),
    goal: () => goalTemplate(big, goal, a),
    fulltime: () => fulltimeTemplate(big, [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away", minute: 81, player: { name: "Mohamed Salah" } }], "Bruno Fernandes", a),
    standings: () => standingsTemplate("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a),
    scorers: () => leadersTemplate("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10], ["Bukayo Saka", "Arsenal", 9], ["Cole Palmer", "Chelsea", 9]].map(([n, c, v], i) => ({ rank: i + 1, player: { name: n as string }, team: t(String(i), c as string, ""), value: v as number })), a),
    lineups: () => lineupsTemplate(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a),
    news: () => newsTemplate("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a),
  }[kind] ?? (() => "");
  return applyTheme(html(), theme);
}
