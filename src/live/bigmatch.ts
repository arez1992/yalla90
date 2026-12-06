// "Big match of the day": one long (~75 s) data video a day on the second TikTok account (FOOTVORA), for the day's
// biggest match (club ranking, a tier-1 club must play), BIGMATCH_BEFORE minutes before kick-off (default 240, so
// it goes out 3-5 hours before). 3 API-Football requests a day: prediction, league table, top scorers.
import type { Env } from "../env";
import type { Match } from "../types";
import { prediction, standings, topScorers } from "../sources/football";
import { matchRank } from "../clubs-rank";
import { enqueue } from "../queue";
import { getState, setState } from "../state";
import { takes } from "../plan";
import { apiFootballId } from "./lineups";
import type { BigMatchData } from "../graphics/bigmatch";

const plain = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const same = (a: string, b: string) => { const x = plain(a), y = plain(b); return x === y || x.includes(y) || y.includes(x); };

export async function bigMatchJob(env: Env) {
  // Yalla 90 accounts get it when it is chosen for them on the dashboard (Accounts); FOOTVORA only with BIGMATCH=on.
  const main = (["instagram", "facebook", "tiktok"] as const).some((a) => takes(env, a, "bigmatch"));
  const tt2 = env.BIGMATCH === "on" && !!env.TIKTOK2_CHANNEL && env.TIKTOK2_CHANNEL !== "off" && takes(env, "tiktok2", "bigmatch");
  if (!main && !tt2) return;
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE }).format(new Date());
  if ((await getState(env, "bigmatch_day")) === today) return;
  const now = Date.now(), before = Math.min(480, Math.max(120, Number(env.BIGMATCH_BEFORE) || 240)) * 60e3;
  const { results } = await env.DB.prepare(
    "SELECT m.id, m.json FROM matches m WHERE m.status = 'scheduled' AND m.kickoff > ? AND m.kickoff <= ?",
  ).bind(new Date(now + 2 * 3600e3).toISOString(), new Date(now + 18 * 3600e3).toISOString()).all<{ id: string; json: string }>();
  const ms = results.map((r) => ({ ...(JSON.parse(r.json) as Match), id: r.id })).filter((m) => matchRank(env, m) >= 20)
    .sort((a, b) => matchRank(env, b) - matchRank(env, a) || Date.parse(a.kickoff) - Date.parse(b.kickoff));
  // The biggest match of the coming hours; it goes out once its kick-off is close enough.
  const m = ms[0];
  if (!m || Date.parse(m.kickoff) - now > before) return;
  const fid = await apiFootballId(env, m);
  if (!fid) return;
  const p = await prediction(env, fid);
  if (!p) return;
  const d: BigMatchData = { match: m, prediction: p };
  if (p.leagueId) {
    try {
      const t = await standings(env, p.leagueId);
      const row = (name: string) => t.rows.find((r) => same(r.team.name, name));
      const h = row(m.home.name), a = row(m.away.name);
      if (h && a) d.table = { home: { rank: h.rank, points: h.points, played: h.played }, away: { rank: a.rank, points: a.points, played: a.played } };
    } catch (e) { console.warn("big match: table", String(e).slice(0, 120)); }
    try {
      const s = await topScorers(env, p.leagueId);
      const top = (name: string) => { const r = s.rows.find((x) => same(x.team.name, name)); return r ? { name: r.player.name, goals: r.value } : undefined; };
      d.scorers = { home: top(m.home.name), away: top(m.away.name) };
    } catch (e) { console.warn("big match: scorers", String(e).slice(0, 120)); }
  }
  await setState(env, "bigmatch_day", today);
  const context = `Big match of the day (long video): ${m.home.name} vs ${m.away.name} (${m.leagueName}), kick-off ${m.kickoff}.\n`
    + `Form: ${m.home.name} ${p.form.home || "?"}, ${m.away.name} ${p.form.away || "?"}.\n`
    + (d.table ? `Table: ${m.home.name} rank ${d.table.home!.rank}, ${d.table.home!.points} pts, ${m.away.name} rank ${d.table.away!.rank}, ${d.table.away!.points} pts.\n` : "")
    + `Data model (API-Football) win chances: ${m.home.name} ${p.percent.home}%, draw ${p.percent.draw}%, ${m.away.name} ${p.percent.away}%.\n`
    + `Write a caption that builds excitement and asks fans to comment their score. Say the chances come from a data model, not a guarantee.\n(Image check: the image is only the cover of a long video: it shows this season's numbers; the rest is in the video. Do not reject it for things that are not on it.)`;
  if (main) await enqueue(env, "bigmatch", `bigmatch:${m.id}`, d, context);
  if (tt2) await enqueue(env, "bigmatch", `tt2:bigmatch:${m.id}`, d, context + "\n(Second TikTok account: write a fresh caption.)");
}
