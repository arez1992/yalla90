// SportAPI on RapidAPI (SofaScore-style data): today's matches and league tables.
// The key may belong to one of several RapidAPI products with the same data; the first host
// that accepts the key is used (or SPORTAPI_HOST when set).
import type { Env } from "../env";
import type { Match, MatchStatus, StandingRow, Team } from "../types";

interface Host { host: string; prefix: string; tournament: string }
const HOSTS: Host[] = [
  { host: "sportapi7.p.rapidapi.com", prefix: "/api/v1", tournament: "unique-tournament" },
  { host: "footapi7.p.rapidapi.com", prefix: "/api", tournament: "tournament" },
  { host: "allsportsapi2.p.rapidapi.com", prefix: "/api", tournament: "tournament" },
];

let chosen: Host | null = null;

async function call(env: Env, h: Host, path: string) {
  return fetch(`https://${h.host}${h.prefix}${path}`, {
    headers: { "X-RapidAPI-Key": env.SPORTAPI_KEY, "X-RapidAPI-Host": h.host },
  });
}

async function get(env: Env, path: (h: Host) => string): Promise<any | null> {
  if (!env.SPORTAPI_KEY) throw new Error("SPORTAPI_KEY is not set");
  const candidates = chosen ? [chosen]
    : env.SPORTAPI_HOST ? HOSTS.filter((h) => h.host === env.SPORTAPI_HOST).concat([{ host: env.SPORTAPI_HOST, prefix: "/api/v1", tournament: "unique-tournament" }]).slice(0, 1)
    : HOSTS;
  let last = "";
  for (const h of candidates) {
    const res = await call(env, h, path(h));
    if (res.status === 401 || res.status === 403) { last = `${h.host}: ${res.status}`; continue; } // key not for this product
    chosen = h;
    if (res.status === 204 || res.status === 404) return null;
    if (!res.ok) throw new Error(`SportAPI ${h.host}: ${res.status}`);
    return res.json();
  }
  throw new Error(`SportAPI: the key was not accepted (${last})`);
}

/** SportAPI competition ids: 17 Premier League, 8 La Liga, 35 Bundesliga, 23 Serie A, 34 Ligue 1. */
export function sportLeagues(env: Env): string[] {
  return env.SPORTAPI_LEAGUES.split(",").map((s) => s.trim()).filter(Boolean);
}

/** Matches of the chosen leagues on a local date (YYYY-MM-DD in env.TIMEZONE). */
export async function sportFixturesOn(env: Env, date: string): Promise<Match[]> {
  const out = new Map<string, Match>();
  // One request per league (the route's day is UTC; these leagues do not kick off between 21:00 and 24:00 UTC).
  const days = [date];
  for (const league of sportLeagues(env)) {
    for (const day of days) {
      const body = await get(env, (h) => `/${h.tournament}/${league}/scheduled-events/${day}`);
      for (const e of body?.events ?? []) {
        const m = mapEvent(e);
        if (localDate(m.kickoff, env.TIMEZONE) === date) out.set(m.id, m);
      }
    }
  }
  return [...out.values()];
}

export async function sportStandings(env: Env, league: string): Promise<{ leagueName: string; rows: StandingRow[] }> {
  const seasons = await get(env, (h) => `/${h.tournament}/${league}/seasons`);
  const season = seasons?.seasons?.[0]?.id;
  if (!season) return { leagueName: "", rows: [] };
  const body = await get(env, (h) => `/${h.tournament}/${league}/season/${season}/standings/total`);
  const table = body?.standings?.[0];
  return {
    leagueName: table?.tournament?.uniqueTournament?.name ?? table?.tournament?.name ?? table?.name ?? "",
    rows: (table?.rows ?? []).map((r: any) => ({
      rank: r.position,
      team: team(r.team),
      played: r.matches ?? 0,
      points: r.points ?? 0,
      goalDiff: (r.scoresFor ?? 0) - (r.scoresAgainst ?? 0),
    })),
  };
}

/** Team logo bytes (the image route needs the key, so it is fetched here and stored). */
export async function sportTeamImage(env: Env, teamId: string): Promise<Response | null> {
  const id = teamId.replace(/^s/, "");
  if (!chosen) await get(env, (h) => `/${h.tournament}/${sportLeagues(env)[0] ?? "17"}/seasons`); // finds the host
  const res = await call(env, chosen!, `/team/${id}/image`);
  return res.ok ? res : null;
}

// ---- mapping ----
const localDate = (iso: string, tz: string) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date(iso));

function team(t: any): Team {
  const name: string = t?.name ?? "";
  // "s" prefix keeps SportAPI ids apart from API-Football ids.
  return { id: `s${t?.id ?? ""}`, name, short: (t?.nameCode ?? name.slice(0, 3)).toUpperCase(), logo: t?.id ? `sportapi:${t.id}` : undefined };
}

const STATUS: Record<string, MatchStatus> = {
  notstarted: "scheduled", inprogress: "live", finished: "finished", postponed: "postponed", canceled: "postponed", interrupted: "live", suspended: "postponed",
};

function mapEvent(e: any): Match {
  const ut = e.tournament?.uniqueTournament ?? {};
  return {
    id: `s:${e.id}`,
    league: `s${ut.id ?? ""}`,
    leagueName: ut.name ?? e.tournament?.name ?? "",
    round: e.roundInfo?.round ? `Matchday ${e.roundInfo.round}` : undefined,
    venue: e.venue?.name ?? e.venue?.stadium?.name ?? undefined,
    kickoff: new Date((e.startTimestamp ?? 0) * 1000).toISOString(),
    status: e.status?.description === "Halftime" ? "halftime" : STATUS[e.status?.type] ?? "scheduled",
    home: team(e.homeTeam),
    away: team(e.awayTeam),
    homeGoals: Number(e.homeScore?.current ?? 0),
    awayGoals: Number(e.awayScore?.current ?? 0),
  };
}
