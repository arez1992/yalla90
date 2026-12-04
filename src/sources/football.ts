// Adapter for your football data API (on Cloudflare).
// The paths and field names below are PLACEHOLDERS until we see your API's real responses.
// Only the map* functions and PATHS should need to change; the rest of the system uses src/types.ts.
import type { Env } from "../env";
import type { LeaderRow, Match, MatchEvent, StandingRow } from "../types";

const PATHS = {
  fixtures: (date: string) => `/fixtures?date=${date}`,
  live: () => `/live`,
  events: (matchId: string) => `/matches/${encodeURIComponent(matchId)}/events`,
  standings: (league: string) => `/standings?league=${encodeURIComponent(league)}`,
  scorers: (league: string) => `/scorers?league=${encodeURIComponent(league)}`,
  assists: (league: string) => `/assists?league=${encodeURIComponent(league)}`,
};

async function get<T>(env: Env, path: string): Promise<T> {
  if (!env.FOOTBALL_API_URL) throw new Error("FOOTBALL_API_URL is not set");
  const res = await fetch(env.FOOTBALL_API_URL.replace(/\/$/, "") + path, {
    headers: env.FOOTBALL_API_KEY ? { Authorization: `Bearer ${env.FOOTBALL_API_KEY}` } : {},
  });
  if (!res.ok) throw new Error(`football API ${path}: ${res.status}`);
  return res.json<T>();
}

export function leagues(env: Env): string[] {
  return env.LEAGUES.split(",").map((s) => s.trim()).filter(Boolean);
}

const inLeagues = (env: Env) => {
  const ls = leagues(env);
  return (m: Match) => ls.length === 0 || ls.includes(m.league);
};

export async function fixturesOn(env: Env, date: string): Promise<Match[]> {
  const raw = await get<unknown[]>(env, PATHS.fixtures(date));
  return raw.map(mapMatch).filter(inLeagues(env));
}

export async function liveMatches(env: Env): Promise<Match[]> {
  const raw = await get<unknown[]>(env, PATHS.live());
  return raw.map(mapMatch).filter(inLeagues(env));
}

export async function matchEvents(env: Env, matchId: string): Promise<MatchEvent[]> {
  const raw = await get<unknown[]>(env, PATHS.events(matchId));
  return raw.map((e) => mapEvent(matchId, e));
}

export async function standings(env: Env, league: string): Promise<StandingRow[]> {
  return (await get<unknown[]>(env, PATHS.standings(league))).map(mapStanding);
}

export async function topScorers(env: Env, league: string): Promise<LeaderRow[]> {
  return (await get<unknown[]>(env, PATHS.scorers(league))).map(mapLeader);
}

export async function topAssists(env: Env, league: string): Promise<LeaderRow[]> {
  return (await get<unknown[]>(env, PATHS.assists(league))).map(mapLeader);
}

// ---- mapping: TODO adjust to your API's real JSON ----
/* eslint-disable @typescript-eslint/no-explicit-any */
function mapMatch(r: any): Match {
  return {
    id: String(r.id),
    league: String(r.league?.id ?? r.league),
    leagueName: r.league?.name ?? "",
    round: r.round,
    venue: r.venue?.name ?? r.venue,
    kickoff: r.kickoff ?? r.date,
    status: r.status,
    minute: r.minute,
    home: { id: String(r.home.id), name: r.home.name, short: r.home.short ?? r.home.name.slice(0, 3).toUpperCase(), logo: r.home.logo },
    away: { id: String(r.away.id), name: r.away.name, short: r.away.short ?? r.away.name.slice(0, 3).toUpperCase(), logo: r.away.logo },
    homeGoals: Number(r.homeGoals ?? r.score?.home ?? 0),
    awayGoals: Number(r.awayGoals ?? r.score?.away ?? 0),
  };
}

function mapEvent(matchId: string, r: any): MatchEvent {
  const type = r.type as MatchEvent["type"];
  return {
    id: `${matchId}:${r.minute}:${type}:${r.player?.name}`,
    matchId,
    type,
    minute: Number(r.minute),
    team: r.team,
    player: { id: r.player?.id, name: r.player?.name, photo: r.player?.photo },
    assist: r.assist?.name ? { id: r.assist.id, name: r.assist.name } : undefined,
  };
}

function mapStanding(r: any): StandingRow {
  return { rank: r.rank, team: { id: String(r.team.id), name: r.team.name, short: r.team.short ?? "", logo: r.team.logo }, played: r.played, points: r.points, goalDiff: r.goalDiff };
}

function mapLeader(r: any): LeaderRow {
  return { rank: r.rank, player: { name: r.player.name, photo: r.player.photo }, team: { id: String(r.team.id), name: r.team.name, short: r.team.short ?? "", logo: r.team.logo }, value: Number(r.value) };
}
