import { writeFile, readFile } from "node:fs/promises";
import { recordVideo, goalVideoHtml } from "./src/graphics/video";
import { fixturesVideo, newsVideo, standingsVideo } from "./src/graphics/videos";
const logo = "data:image/png;base64," + (await readFile("src/graphics/logo.png")).toString("base64");
const ph = "data:image/jpeg;base64," + (await readFile(process.argv[2])).toString("base64");
const T = (id: string, name: string, short: string) => ({ id, name, short });
const MU = T("1", "Manchester United", "MUN"), LIV = T("2", "Liverpool", "LIV"), RM = T("3", "Real Madrid", "RMA"), BAR = T("4", "Barcelona", "BAR"), ARS = T("7", "Arsenal", "ARS"), MCI = T("8", "Man City", "MCI");
const at = (h: number) => new Date(Date.UTC(2026, 11, 5, h - 3, 0)).toISOString();
const m = (ln: string, h: any, aw: any, hr: number, hg = 0, ag = 0): any => ({ id: "1", league: "39", leagueName: ln, round: "Matchday 15", kickoff: at(hr), status: "live", home: h, away: aw, homeGoals: hg, awayGoals: ag });
const e: any = { id: "e", matchId: "1", type: "goal", minute: 67, team: "home", player: { name: "Bruno Fernandes" }, assist: { name: "Amad Diallo" } };
const bd = { src: ph, credit: "Jane Doe / CC BY-SA 4.0" };
const pages: [string, string, number][] = [
  ["goal", goalVideoHtml(m("Premier League", MU, LIV, 19, 2, 1), e, { logo, crests: {}, variant: 1, backdrop: bd, word: "Manchester United" }), 6],
  ["fixtures", fixturesVideo("Saturday 5 December", [m("Premier League", MU, LIV, 15), m("Premier League", ARS, MCI, 17), m("La Liga", RM, BAR, 22)], "Asia/Baghdad", { logo, crests: {}, variant: 3, word: "MATCHDAY" }).html, 6],
  ["news", newsVideo("Barcelona agree new long-term deal with Lamine Yamal", "FC Barcelona", { logo, crests: {}, variant: 2, backdrop: bd, word: "Barcelona" }).html, 6],
];
for (const [k, html, sec] of pages) { if (process.argv[3] && k !== process.argv[3]) continue; const t = Date.now(); await writeFile(`/tmp/g-${k}.mp4`, await recordVideo(html, sec)); console.log(k, (Date.now() - t) / 1000); }
