// Football data from API-Football (v3.football.api-sports.io).
// Watch the daily request quota: the live watcher makes 1 call per poll while matches are on,
// plus 1 events call only when a score changes.
import type { Env } from "../env";
import type { LeaderRow, Lineup, Match, MatchEvent, MatchStatus, StandingRow, Team } from "../types";
import { getState, setState } from "../state";
import { commonName } from "../names";

const BASE = "https://v3.football.api-sports.io";

async function get(env: Env, path: string, params: Record<string, string>): Promise<any[]> {
  if (!env.API_FOOTBALL_KEY) throw new Error("API_FOOTBALL_KEY is not set");
  const url = new URL((env.API_FOOTBALL_PROXY?.replace(/\/$/, "") || BASE) + path);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, v);
  if (await quotaUsedUp(env)) throw new QuotaError();
  const headers: Record<string, string> = { "x-apisports-key": env.API_FOOTBALL_KEY };
  if (env.PROXY_SECRET) headers["x-proxy-secret"] = env.PROXY_SECRET;
  const res = await fetch(url, { headers });
  const left = res.headers.get("x-ratelimit-requests-remaining");
  if (left !== null) await setState(env, "af_remaining", `${utcDay()}:${left}`);
  if (res.status === 429) throw new Error(`API-Football ${path}: too many requests per minute`);
  if (!res.ok) throw new Error(`API-Football ${path}: ${res.status}`);
  const body = ((await res.json()) as any);
  const errs = body.errors && (Array.isArray(body.errors) ? body.errors : Object.values(body.errors));
  if (errs?.length) {
    if (JSON.stringify(body.errors).toLowerCase().includes("request limit")) {
      await setState(env, "af_remaining", `${utcDay()}:0`);
      throw new QuotaError();
    }
    if (JSON.stringify(body.errors).toLowerCase().includes("suspended")) {
      // Stop calling a suspended account for the rest of the day (more calls only make it worse);
      // goals then come from the club accounts.
      await setState(env, "af_suspended", new Date().toISOString());
      throw new QuotaError();
    }
    throw new Error(`API-Football ${path}: ${JSON.stringify(body.errors)}`);
  }
  return body.response ?? [];
}

// ---- daily quota (resets at 00:00 UTC) ----
export class QuotaError extends Error { constructor() { super("API-Football daily limit reached"); } }
const utcDay = () => new Date().toISOString().slice(0, 10);

/** Requests left today, as last reported by API-Football (null = not known yet today). */
export async function requestsLeft(env: Env): Promise<number | null> {
  const v = await getState(env, "af_remaining");
  if (!v) return null;
  const [day, n] = v.split(":");
  return day === utcDay() ? Number(n) : null;
}

export async function quotaUsedUp(env: Env) {
  // A suspended account is tried again after 30 minutes (e.g. once a paid plan is active).
  const sus = await getState(env, "af_suspended");
  if (sus && Date.now() - Date.parse(sus) < 30 * 60e3) return true;
  const left = await requestsLeft(env);
  return left !== null && left <= 0;
}

export function leagues(env: Env): string[] {
  return env.LEAGUES.split(",").map((s) => s.trim()).filter(Boolean);
}

/** API-Football seasons are named by their starting year (2026 = 2026/27). */
export function currentSeason(now = new Date()): string {
  return String(now.getUTCMonth() >= 6 ? now.getUTCFullYear() : now.getUTCFullYear() - 1);
}

const inLeagues = (env: Env) => {
  const ls = leagues(env);
  return (m: Match) => ls.length === 0 || ls.includes(m.league);
};

export async function fixturesOn(env: Env, date: string): Promise<Match[]> {
  const rows = await get(env, "/fixtures", { date, timezone: "UTC" });
  return rows.map(mapMatch).filter(inLeagues(env));
}

/** Finds a league by name (one request); used when a league is added in the dashboard without its id. */
export async function findLeague(env: Env, name: string): Promise<{ id: string; name: string; country: string } | null> {
  const rows = await get(env, "/leagues", { search: name, current: "true" });
  const r = rows.find((x) => x.league?.type === "League") ?? rows[0];
  return r ? { id: String(r.league.id), name: r.league.name, country: r.country?.name ?? "" } : null;
}

/** Starting elevens (published about an hour before kick-off; empty until then). */
export async function lineups(env: Env, fixtureId: string): Promise<Lineup[]> {
  const rows = await get(env, "/fixtures/lineups", { fixture: fixtureId });
  const out: Lineup[] = rows.map((r) => ({
    team: team(r.team),
    formation: r.formation ?? undefined,
    coach: r.coach?.name ?? undefined,
    players: (r.startXI ?? []).map((x: any) => ({ name: x.player?.name ?? "", number: x.player?.number ?? undefined, pos: x.player?.pos ?? undefined, grid: x.player?.grid ?? undefined })),
  }));
  for (const l of out) for (const p of l.players) p.name = await commonName(env, p.name);
  return out;
}

export async function liveMatches(env: Env): Promise<Match[]> {
  const ls = leagues(env);
  const rows = await get(env, "/fixtures", { live: ls.length ? ls.join("-") : "all" });
  return rows.map(mapMatch).filter(inLeagues(env));
}

/** Matches that were live last time but are no longer in the live list (to catch full time). */
export async function matchById(env: Env, id: string): Promise<Match | null> {
  const rows = await get(env, "/fixtures", { id });
  return rows[0] ? mapMatch(rows[0]) : null;
}

export async function matchEvents(env: Env, m: Match): Promise<MatchEvent[]> {
  const rows = m.rawEvents ?? await get(env, "/fixtures/events", { fixture: m.id });
  const evs = rows.map((r) => mapEvent(m, r)).filter((e): e is MatchEvent => e !== null);
  // Names as fans know them ("Gavi", not "Pablo Martín Páez Gavira").
  for (const e of evs as any[]) {
    if (e.player?.name) e.player.name = await commonName(env, e.player.name);
    if (e.assist?.name) e.assist.name = await commonName(env, e.assist.name);
  }
  return evs;
}

export async function standings(env: Env, league: string): Promise<{ leagueName: string; rows: StandingRow[] }> {
  const rows = await get(env, "/standings", { league, season: currentSeason() });
  const lg = rows[0]?.league;
  const table: any[] = lg?.standings?.[0] ?? [];
  return {
    leagueName: lg?.name ?? "",
    rows: table.map((r) => ({ rank: r.rank, team: team(r.team), played: r.all?.played ?? 0, points: r.points, goalDiff: r.goalsDiff })),
  };
}

async function leaders(env: Env, league: string, path: string, pick: (s: any) => number) {
  const rows = await get(env, path, { league, season: currentSeason() });
  const leagueName = rows[0]?.statistics?.[0]?.league?.name ?? "";
  const out: LeaderRow[] = rows.map((r, i) => ({
    rank: i + 1,
    player: { id: String(r.player.id), name: r.player.name, photo: r.player.photo },
    team: team(r.statistics?.[0]?.team ?? {}),
    value: pick(r.statistics?.[0]) ?? 0,
    info: {
      nationality: r.player.nationality ?? undefined, age: r.player.age ?? undefined,
      position: r.statistics?.[0]?.games?.position ?? undefined, apps: r.statistics?.[0]?.games?.appearences ?? undefined,
      goals: r.statistics?.[0]?.goals?.total ?? undefined, assists: r.statistics?.[0]?.goals?.assists ?? undefined,
    },
  }));
  return { leagueName, rows: out };
}

export const topScorers = (env: Env, league: string) => leaders(env, league, "/players/topscorers", (s) => s?.goals?.total);
export const topAssists = (env: Env, league: string) => leaders(env, league, "/players/topassists", (s) => s?.goals?.assists);

export interface Prediction {
  percent: { home: number; draw: number; away: number };
  advice: string;
  form: { home: string; away: string }; // last 5, e.g. "WWDLW" (oldest first)
  h2h: { date: string; home: string; away: string; homeGoals: number; awayGoals: number }[];
  /** Real numbers of this season in the match's competition (from the same request). */
  season?: { home: SeasonStats; away: SeasonStats };
  /** API-Football's strength comparison of the two clubs, in % (home + away = 100). */
  /** API-Football league id of the fixture. */
  leagueId?: string;
  comparison?: { att: Side; def: Side; form: Side; h2h: Side; total: Side };
}
type Side = { home: number; away: number };
export interface SeasonStats { played: number; wins: number; draws: number; losses: number; scored: number; conceded: number; cleanSheets: number }

function seasonOf(l: any): SeasonStats | null {
  const n = (v: unknown) => Number(v ?? 0) || 0;
  const played = n(l?.fixtures?.played?.total);
  if (!played) return null;
  return { played, wins: n(l?.fixtures?.wins?.total), draws: n(l?.fixtures?.draws?.total), losses: n(l?.fixtures?.loses?.total),
    scored: n(l?.goals?.for?.total?.total), conceded: n(l?.goals?.against?.total?.total), cleanSheets: n(l?.clean_sheet?.total) };
}

/** API-Football's prediction for a fixture (1 request): win chances, recent form, and the last meetings. */
export async function prediction(env: Env, fixtureId: string): Promise<Prediction | null> {
  const [r] = await get(env, "/predictions", { fixture: fixtureId });
  if (!r) return null;
  const pc = (s: string | undefined) => Number(String(s ?? "0").replace("%", "")) || 0;
  const last5 = (f: string | undefined) => String(f ?? "").replace(/[^WDL]/g, "").slice(-5);
  return {
    percent: { home: pc(r.predictions?.percent?.home), draw: pc(r.predictions?.percent?.draw), away: pc(r.predictions?.percent?.away) },
    advice: String(r.predictions?.advice ?? ""),
    leagueId: r.league?.id ? String(r.league.id) : undefined,
    comparison: r.comparison?.total ? Object.fromEntries((["att", "def", "form", "h2h", "total"] as const).map((k) => [k, { home: pc(r.comparison?.[k]?.home), away: pc(r.comparison?.[k]?.away) }])) as Prediction["comparison"] : undefined,
    form: { home: last5(r.teams?.home?.league?.form), away: last5(r.teams?.away?.league?.form) },
    season: seasonOf(r.teams?.home?.league) && seasonOf(r.teams?.away?.league) ? { home: seasonOf(r.teams.home.league)!, away: seasonOf(r.teams.away.league)! } : undefined,
    h2h: (r.h2h ?? []).filter((x: any) => x.goals?.home !== null && x.goals?.home !== undefined)
      .sort((a: any, b: any) => Date.parse(b.fixture?.date) - Date.parse(a.fixture?.date)).slice(0, 5)
      .map((x: any) => ({ date: String(x.fixture?.date ?? "").slice(0, 10), home: x.teams?.home?.name ?? "", away: x.teams?.away?.name ?? "", homeGoals: Number(x.goals.home), awayGoals: Number(x.goals.away) })),
  };
}

export interface RatedPlayer {
  player: { id?: string; name: string; photo?: string }; team: Team; rating: number; minutes: number; position: string;
  goals: number; assists: number; shots: number; keyPasses: number; dribbles: number; tackles: number; saves: number;
}

/** Player ratings and stats of a finished fixture (1 request), best first. */
export async function matchPlayers(env: Env, fixtureId: string): Promise<RatedPlayer[]> {
  const out: RatedPlayer[] = [];
  for (const t of await get(env, "/fixtures/players", { fixture: fixtureId })) {
    for (const p of t.players ?? []) {
      const s = p.statistics?.[0] ?? {};
      const rating = Number(s.games?.rating);
      if (!rating) continue;
      out.push({
        player: { id: String(p.player?.id ?? ""), name: await commonName(env, p.player?.name ?? ""), photo: p.player?.photo }, team: team(t.team), rating,
        minutes: Number(s.games?.minutes ?? 0), position: String(s.games?.position ?? ""),
        goals: Number(s.goals?.total ?? 0), assists: Number(s.goals?.assists ?? 0), shots: Number(s.shots?.on ?? 0),
        keyPasses: Number(s.passes?.key ?? 0), dribbles: Number(s.dribbles?.success ?? 0), tackles: Number(s.tackles?.total ?? 0), saves: Number(s.goals?.saves ?? 0),
      });
    }
  }
  return out.sort((a, b) => b.rating - a.rating);
}

export interface MatchStats { possession: [number, number]; shots: [number, number]; onTarget: [number, number]; corners: [number, number]; xg?: [number, number] }

/** Team statistics of a finished fixture (1 request): possession, shots, shots on target, corners, xG. Null when missing. */
export async function matchStats(env: Env, fixtureId: string): Promise<MatchStats | null> {
  const rows = await get(env, "/fixtures/statistics", { fixture: fixtureId });
  if (rows.length < 2) return null;
  const val = (t: any, type: string) => {
    const v = (t.statistics ?? []).find((s: any) => String(s.type).toLowerCase() === type.toLowerCase())?.value;
    return v == null ? NaN : parseFloat(String(v));
  };
  const pair = (type: string): [number, number] => [val(rows[0], type), val(rows[1], type)];
  const out: MatchStats = { possession: pair("Ball Possession"), shots: pair("Total Shots"), onTarget: pair("Shots on Goal"), corners: pair("Corner Kicks") };
  const xg = pair("expected_goals");
  if (xg.every((x) => Number.isFinite(x))) out.xg = xg;
  if (!out.possession.every((x) => Number.isFinite(x)) || !out.shots.every((x) => Number.isFinite(x))) return null;
  out.onTarget = out.onTarget.map((x) => (Number.isFinite(x) ? x : 0)) as [number, number];
  out.corners = out.corners.map((x) => (Number.isFinite(x) ? x : 0)) as [number, number];
  return out;
}

// ---- mapping ----
function team(t: any): Team {
  const name: string = t?.name ?? "";
  return { id: String(t?.id ?? ""), name, short: shortName(name), logo: t?.logo };
}

function shortName(name: string) {
  const words = name.replace(/[^A-Za-z ]/g, "").split(" ").filter((w) => w.length > 2 && !/^(FC|CF|AFC|SC|AC|SSC)$/i.test(w));
  return (words[0] ?? name).slice(0, 3).toUpperCase();
}

const STATUS: Record<string, MatchStatus> = {
  TBD: "scheduled", NS: "scheduled",
  "1H": "live", "2H": "live", ET: "live", BT: "live", P: "live", LIVE: "live", INT: "live",
  HT: "halftime",
  FT: "finished", AET: "finished", PEN: "finished",
  PST: "postponed", CANC: "postponed", ABD: "postponed", SUSP: "postponed", AWD: "finished", WO: "finished",
};

function mapMatch(r: any): Match {
  return {
    id: String(r.fixture.id),
    league: String(r.league.id),
    leagueName: r.league.name,
    round: String(r.league.round ?? "").replace(/^Regular Season - (\d+)$/, "Matchday $1"),
    venue: r.fixture.venue?.name ?? undefined,
    kickoff: new Date(r.fixture.date).toISOString(),
    status: STATUS[r.fixture.status?.short] ?? "scheduled",
    minute: r.fixture.status?.elapsed ?? undefined,
    home: team(r.teams.home),
    away: team(r.teams.away),
    homeGoals: Number(r.goals.home ?? 0),
    awayGoals: Number(r.goals.away ?? 0),
    rawEvents: Array.isArray(r.events) ? r.events : undefined,
  };
}

function mapEvent(m: Match, r: any): MatchEvent | null {
  if (r.type !== "Goal" || r.detail === "Missed Penalty") return null;
  const type: MatchEvent["type"] = r.detail === "Own Goal" ? "own_goal" : r.detail === "Penalty" ? "penalty" : "goal";
  const minute = Number(r.time?.elapsed ?? 0) + Number(r.time?.extra ?? 0);
  return {
    id: `${m.id}:${r.time?.elapsed}:${r.time?.extra ?? 0}:${type}:${r.player?.id ?? r.player?.name}`,
    matchId: m.id,
    type,
    minute,
    team: String(r.team?.id) === m.home.id ? "home" : "away",
    player: { id: r.player?.id ? String(r.player.id) : undefined, name: r.player?.name ?? "" },
    assist: r.assist?.name ? { id: r.assist.id ? String(r.assist.id) : undefined, name: r.assist.name } : undefined,
  };
}

/** A player's numbers this season, all competitions added up (1 request). Null when API-Football has nothing. */
export interface PlayerSeason {
  player: { id?: string; name: string; photo?: string }; team: Team; leagueName: string;
  nationality?: string; age?: number; position?: string;
  apps: number; minutes: number; goals: number; assists: number; shots: number; shotsOn: number;
  keyPasses: number; dribbles: number; duelsWon: number; tackles: number; rating?: number;
}
export async function playerSeason(env: Env, id: string): Promise<PlayerSeason | null> {
  const rows = await get(env, "/players", { id, season: currentSeason() });
  const r = rows[0];
  if (!r?.statistics?.length) return null;
  const n = (v: unknown) => Number(v ?? 0) || 0;
  // Club football only: no national team (a summer World Cup is in the same "season"), no friendlies.
  const club = (r.statistics as any[]).filter((s) => !s.team?.national && !/friendl|nations|world cup|euro\b|copa am|qualif|africa cup|asian cup/i.test(`${s.league?.name ?? ""} ${s.league?.country ?? ""}`) && s.league?.country !== "World" || /champions league|europa|conference|club world/i.test(s.league?.name ?? ""));
  // The club (and league) where he played most minutes this season; only that club's competitions are added up.
  const main = [...club].sort((x, y) => n(y.games?.minutes) - n(x.games?.minutes))[0];
  if (!main) return null;
  const st = club.filter((s) => s.team?.id === main.team?.id);
  const sum = (f: (s: any) => unknown) => st.reduce((t, s) => t + n(f(s)), 0);
  const minutes = sum((s) => s.games?.minutes);
  const rated = st.filter((s) => n(s.games?.rating) > 0 && n(s.games?.minutes) > 0);
  const rm = rated.reduce((t, s) => t + n(s.games?.minutes), 0);
  const rating = rm ? rated.reduce((t, s) => t + n(s.games.rating) * n(s.games.minutes), 0) / rm : undefined;
  return {
    player: { id: String(r.player.id), name: r.player.name, photo: r.player.photo }, team: team(main.team ?? {}), leagueName: main.league?.name ?? "",
    nationality: r.player.nationality ?? undefined, age: r.player.age ?? undefined, position: main.games?.position ?? undefined,
    apps: sum((s) => s.games?.appearences), minutes, goals: sum((s) => s.goals?.total), assists: sum((s) => s.goals?.assists),
    shots: sum((s) => s.shots?.total), shotsOn: sum((s) => s.shots?.on), keyPasses: sum((s) => s.passes?.key),
    dribbles: sum((s) => s.dribbles?.success), duelsWon: sum((s) => s.duels?.won), tackles: sum((s) => s.tackles?.total),
    rating: rating ? Math.round(rating * 100) / 100 : undefined,
  };
}
